import io
import struct
import textwrap
import zlib
from typing import Any, Optional


def _sanitize_pdf_text(text: Any) -> str:
    s = "" if text is None else str(text)
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2192": "->",
        "\u2265": ">=",
        "\u2264": "<=",
        "\r": "",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    s = "".join(ch if 32 <= ord(ch) <= 126 else (" " if ch == "\t" else "?") for ch in s)
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _parse_jpeg_dimensions(data: bytes) -> Optional[tuple[int, int, int]]:
    """Return (width, height, components) from a JPEG byte stream."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 4 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if i + 2 > len(data):
            break
        seg_len = struct.unpack(">H", data[i : i + 2])[0]
        if marker in (0xC0, 0xC1, 0xC2):  # SOF0, SOF1, SOF2
            if i + 7 <= len(data):
                h, w, comps = struct.unpack(">HHB", data[i + 3 : i + 8])
                return w, h, comps
        i += seg_len
    return None


def _decode_png_to_rgb_zlib(data: bytes) -> Optional[tuple[int, int, bytes]]:
    """Decode standard 8-bit RGB/RGBA non-interlaced PNG into zlib-compressed RGB bytes for PDF /FlateDecode."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    w = h = bit_depth = color_type = interlace = 0
    idat_parts: list[bytes] = []
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        tag = data[pos + 4 : pos + 8]
        chunk_data = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR" and len(chunk_data) >= 13:
            w, h, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk_data[:13])
        elif tag == b"IDAT":
            idat_parts.append(chunk_data)
        elif tag == b"IEND":
            break

    if bit_depth != 8 or interlace != 0 or color_type not in (2, 6) or w <= 0 or h <= 0:
        return None

    bpp = 3 if color_type == 2 else 4
    try:
        raw = zlib.decompress(b"".join(idat_parts))
    except Exception:
        return None

    stride = w * bpp
    if len(raw) < h * (stride + 1):
        return None

    def paeth(a: int, b: int, c: int) -> int:
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        return b if pb <= pc else c

    rgb_out = bytearray()
    prev_row = bytes(stride)
    idx = 0
    for _ in range(h):
        ftype = raw[idx]
        idx += 1
        row = bytearray(raw[idx : idx + stride])
        idx += stride
        if ftype == 1:
            for x in range(bpp, stride):
                row[x] = (row[x] + row[x - bpp]) & 0xFF
        elif ftype == 2:
            for x in range(stride):
                row[x] = (row[x] + prev_row[x]) & 0xFF
        elif ftype == 3:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + ((left + prev_row[x]) >> 1)) & 0xFF
        elif ftype == 4:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                up = prev_row[x]
                up_left = prev_row[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + paeth(left, up, up_left)) & 0xFF
        prev_row = bytes(row)
        if bpp == 3:
            rgb_out.extend(row)
        else:
            for x in range(0, stride, 4):
                rgb_out.extend(row[x : x + 3])

    return w, h, zlib.compress(bytes(rgb_out), 6)


class SimplePDFBuilder:
    """Pure-Python PDF 1.4 writer with wrapped tables and JPEG/PNG image XObjects."""

    PAGE_W = 595.28  # A4 width in pt
    PAGE_H = 841.89  # A4 height in pt
    MARGIN_X = 40.0
    TOP_Y = 795.0
    BOTTOM_Y = 48.0

    def __init__(self, title: str, subtitle: str = "", meta_lines: list[str] | None = None):
        self.title = title
        self.subtitle = subtitle
        self.meta_lines = meta_lines or []
        self.pages: list[list[str]] = []
        self.images: list[dict[str, Any]] = []  # {"name": "Im1", "w": w, "h": h, "filter": ..., "cs": ..., "data": ...}
        self.y = self.TOP_Y
        self._start_page(first=True)

    def _start_page(self, first: bool = False) -> None:
        cmds: list[str] = []
        self.pages.append(cmds)
        if first:
            cmds.append("0.059 0.090 0.165 rg")
            cmds.append(f"0 {self.PAGE_H - 76:.2f} {self.PAGE_W:.2f} 76 re f")
            cmds.append("0.008 0.518 0.780 rg")
            cmds.append(f"0 {self.PAGE_H - 80:.2f} {self.PAGE_W:.2f} 4 re f")
            cmds.append("1 1 1 rg")
            cmds.append(f"BT /F2 15 Tf {self.MARGIN_X:.2f} {self.PAGE_H - 34:.2f} Td ({_sanitize_pdf_text('SparkL - ' + self.title)}) Tj ET")
            if self.subtitle:
                cmds.append("0.82 0.88 0.96 rg")
                cmds.append(f"BT /F1 9.5 Tf {self.MARGIN_X:.2f} {self.PAGE_H - 54:.2f} Td ({_sanitize_pdf_text(self.subtitle)}) Tj ET")
            self.y = self.PAGE_H - 100.0
            if self.meta_lines:
                cmds.append("0.20 0.25 0.33 rg")
                for line in self.meta_lines:
                    self._ensure_space(14)
                    self.pages[-1].append(
                        f"BT /F1 8.5 Tf {self.MARGIN_X:.2f} {self.y:.2f} Td ({_sanitize_pdf_text(line)}) Tj ET"
                    )
                    self.y -= 13
                self.y -= 6
        else:
            cmds.append("0.45 0.50 0.58 rg")
            cmds.append(f"BT /F2 8.5 Tf {self.MARGIN_X:.2f} {self.PAGE_H - 32:.2f} Td ({_sanitize_pdf_text('SparkL Report - ' + self.title)}) Tj ET")
            cmds.append("0.85 0.88 0.92 RG 0.5 w")
            cmds.append(f"{self.MARGIN_X:.2f} {self.PAGE_H - 38:.2f} m {self.PAGE_W - self.MARGIN_X:.2f} {self.PAGE_H - 38:.2f} l S")
            self.y = self.PAGE_H - 56.0

    def _ensure_space(self, needed_h: float) -> None:
        if self.y - needed_h < self.BOTTOM_Y:
            self._start_page(first=False)

    def add_section_heading(self, heading: str) -> None:
        self._ensure_space(28)
        self.y -= 6
        cmds = self.pages[-1]
        cmds.append("0.945 0.961 0.976 rg")
        cmds.append(f"{self.MARGIN_X:.2f} {self.y - 4:.2f} {self.PAGE_W - 2 * self.MARGIN_X:.2f} 18 re f")
        cmds.append("0.059 0.090 0.165 rg")
        cmds.append(f"BT /F2 10.5 Tf {self.MARGIN_X + 6:.2f} {self.y + 1:.2f} Td ({_sanitize_pdf_text(heading)}) Tj ET")
        self.y -= 24

    def add_key_value_grid(self, items: list[tuple[str, Any]], cols: int = 2) -> None:
        usable_w = self.PAGE_W - 2 * self.MARGIN_X
        col_w = usable_w / max(cols, 1)
        row_items = [items[i : i + cols] for i in range(0, len(items), cols)]
        for row in row_items:
            self._ensure_space(16)
            cmds = self.pages[-1]
            for c_idx, (k, v) in enumerate(row):
                x = self.MARGIN_X + c_idx * col_w
                label = _sanitize_pdf_text(f"{k}: ")
                val = _sanitize_pdf_text(str(v))
                if len(label) + len(val) > 52:
                    val = val[: max(10, 52 - len(label))] + "..."
                cmds.append("0.35 0.42 0.51 rg")
                cmds.append(f"BT /F2 8.5 Tf {x:.2f} {self.y:.2f} Td ({label}) Tj ET")
                label_offset = min(len(label) * 4.7 + 4, col_w * 0.48)
                cmds.append("0.08 0.11 0.17 rg")
                cmds.append(f"BT /F1 8.5 Tf {x + label_offset:.2f} {self.y:.2f} Td ({val}) Tj ET")
            self.y -= 15
        self.y -= 4

    def add_paragraph(self, text: str, font_size: float = 9.0, bold: bool = False) -> None:
        lines = []
        for raw_line in (text or "").splitlines() or [""]:
            wrapped = textwrap.wrap(raw_line, width=96) or [""]
            lines.extend(wrapped)
        font_key = "/F2" if bold else "/F1"
        for line in lines:
            self._ensure_space(13)
            cmds = self.pages[-1]
            cmds.append("0.15 0.20 0.28 rg")
            cmds.append(f"BT {font_key} {font_size:.1f} Tf {self.MARGIN_X:.2f} {self.y:.2f} Td ({_sanitize_pdf_text(line)}) Tj ET")
            self.y -= 13
        self.y -= 3

    def add_image_gallery(self, items: list[tuple[bytes, str, str]]) -> None:
        """Embed pairs of (image_bytes, mime_type, caption) in a 2-column thumbnail grid."""
        prepared = []
        for raw_bytes, mime, caption in items:
            if mime == "image/jpeg":
                dims = _parse_jpeg_dimensions(raw_bytes)
                if dims and dims[2] in (1, 3):
                    name = f"Im{len(self.images) + 1}"
                    self.images.append({
                        "name": name,
                        "w": dims[0],
                        "h": dims[1],
                        "filter": "/DCTDecode",
                        "cs": "/DeviceGray" if dims[2] == 1 else "/DeviceRGB",
                        "data": raw_bytes,
                    })
                    prepared.append((name, dims[0], dims[1], caption))
            elif mime == "image/png":
                dec = _decode_png_to_rgb_zlib(raw_bytes)
                if dec:
                    w, h, zbytes = dec
                    name = f"Im{len(self.images) + 1}"
                    self.images.append({
                        "name": name,
                        "w": w,
                        "h": h,
                        "filter": "/FlateDecode",
                        "cs": "/DeviceRGB",
                        "data": zbytes,
                    })
                    prepared.append((name, w, h, caption))

        if not prepared:
            return

        usable_w = self.PAGE_W - 2 * self.MARGIN_X
        box_w = (usable_w - 14) / 2.0
        box_h = 128.0
        for i in range(0, len(prepared), 2):
            row_imgs = prepared[i : i + 2]
            self._ensure_space(box_h + 36)
            cmds = self.pages[-1]
            for c_idx, (im_name, iw, ih, cap) in enumerate(row_imgs):
                x = self.MARGIN_X + c_idx * (box_w + 14)
                scale = min(box_w / max(iw, 1), box_h / max(ih, 1))
                dw = iw * scale
                dh = ih * scale
                ix = x + (box_w - dw) / 2.0
                iy = self.y - dh
                cmds.append("0.88 0.91 0.94 RG 0.6 w")
                cmds.append(f"{x:.2f} {self.y - box_h:.2f} {box_w:.2f} {box_h:.2f} re S")
                cmds.append(f"q {dw:.2f} 0 0 {dh:.2f} {ix:.2f} {iy:.2f} cm /{im_name} Do Q")
                cap_lines = textwrap.wrap(cap or "", width=42)[:2]
                cy = self.y - box_h - 11
                cmds.append("0.20 0.25 0.33 rg")
                for cl in cap_lines:
                    cmds.append(f"BT /F1 7.5 Tf {x:.2f} {cy:.2f} Td ({_sanitize_pdf_text(cl)}) Tj ET")
                    cy -= 10
            self.y -= box_h + 34

    def add_table(self, headers: list[str], rows: list[list[Any]], col_widths: list[float] | None = None) -> None:
        usable_w = self.PAGE_W - 2 * self.MARGIN_X
        num_cols = max(len(headers), 1)
        if not col_widths or len(col_widths) != num_cols:
            col_widths = [usable_w / num_cols] * num_cols
        else:
            total = sum(col_widths)
            col_widths = [w * usable_w / total for w in col_widths]

        def draw_header() -> None:
            self._ensure_space(20)
            cmds = self.pages[-1]
            cmds.append("0.118 0.161 0.231 rg")
            cmds.append(f"{self.MARGIN_X:.2f} {self.y - 4:.2f} {usable_w:.2f} 17 re f")
            x = self.MARGIN_X + 4
            cmds.append("1 1 1 rg")
            for idx, h in enumerate(headers):
                max_chars = max(6, int(col_widths[idx] / 4.6) - 1)
                txt = _sanitize_pdf_text(str(h)[:max_chars])
                cmds.append(f"BT /F2 8 Tf {x:.2f} {self.y + 1:.2f} Td ({txt}) Tj ET")
                x += col_widths[idx]
            self.y -= 18

        draw_header()
        if not rows:
            self.add_paragraph("No matching records found for selected filters.", font_size=8.5)
            return

        for r_idx, row in enumerate(rows):
            wrapped_cells: list[list[str]] = []
            max_lines = 1
            for c_idx in range(num_cols):
                val = "" if c_idx >= len(row) or row[c_idx] is None else str(row[c_idx])
                max_chars = max(8, int(col_widths[c_idx] / 4.3) - 1)
                cell_lines = textwrap.wrap(val, width=max_chars) or [""]
                if len(cell_lines) > 4:
                    cell_lines = cell_lines[:3] + [cell_lines[3][: max(3, max_chars - 3)] + "..."]
                wrapped_cells.append(cell_lines)
                max_lines = max(max_lines, len(cell_lines))

            row_h = max_lines * 11 + 6
            if self.y - row_h < self.BOTTOM_Y:
                self._start_page(first=False)
                draw_header()

            cmds = self.pages[-1]
            if r_idx % 2 == 1:
                cmds.append("0.973 0.980 0.988 rg")
                cmds.append(f"{self.MARGIN_X:.2f} {self.y - row_h + 11:.2f} {usable_w:.2f} {row_h:.2f} re f")

            x = self.MARGIN_X + 4
            cmds.append("0.12 0.16 0.24 rg")
            for c_idx, cell_lines in enumerate(wrapped_cells):
                cy = self.y
                for line in cell_lines:
                    cmds.append(f"BT /F1 7.8 Tf {x:.2f} {cy:.2f} Td ({_sanitize_pdf_text(line)}) Tj ET")
                    cy -= 11
                x += col_widths[c_idx]

            cmds.append("0.88 0.91 0.94 RG 0.4 w")
            line_y = self.y - row_h + 11
            cmds.append(f"{self.MARGIN_X:.2f} {line_y:.2f} m {self.MARGIN_X + usable_w:.2f} {line_y:.2f} l S")
            self.y -= row_h

        self.y -= 6

    def build(self) -> bytes:
        total_pages = len(self.pages)
        for p_idx, cmds in enumerate(self.pages, start=1):
            cmds.append("0.45 0.50 0.58 rg")
            footer_left = _sanitize_pdf_text("SparkL - Learn. Practise. Prove. | Generated from saved training records")
            footer_right = _sanitize_pdf_text(f"Page {p_idx} of {total_pages}")
            cmds.append(f"BT /F1 7.5 Tf {self.MARGIN_X:.2f} 24 Td ({footer_left}) Tj ET")
            cmds.append(f"BT /F1 7.5 Tf {self.PAGE_W - 95:.2f} 24 Td ({footer_right}) Tj ET")

        objects: list[bytes] = []

        def add_obj(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        f1_id = 3
        f2_id = 4
        objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
        objects.append(b"")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

        xobj_entries: list[str] = []
        for im in self.images:
            im_bytes = im["data"]
            im_obj = (
                f"<< /Type /XObject /Subtype /Image /Width {im['w']} /Height {im['h']} "
                f"/ColorSpace {im['cs']} /BitsPerComponent 8 /Filter {im['filter']} "
                f"/Length {len(im_bytes)} >>\nstream\n".encode("ascii")
                + im_bytes
                + b"\nendstream"
            )
            im_id = add_obj(im_obj)
            xobj_entries.append(f"/{im['name']} {im_id} 0 R")

        xobj_dict = f" /XObject << {' '.join(xobj_entries)} >>" if xobj_entries else ""

        page_ids: list[int] = []
        for cmds in self.pages:
            stream_bytes = ("\n".join(cmds)).encode("latin-1", errors="replace")
            content_obj = (
                f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
                + stream_bytes
                + b"\nendstream"
            )
            cid = add_obj(content_obj)
            pid = add_obj(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.PAGE_W:.2f} {self.PAGE_H:.2f}] "
                f"/Resources << /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R >>{xobj_dict} >> /Contents {cid} 0 R >>".encode("ascii")
            )
            page_ids.append(pid)

        kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[1] = f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>".encode("ascii")

        buf = io.BytesIO()
        buf.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(buf.tell())
            buf.write(f"{idx} 0 obj\n".encode("ascii"))
            buf.write(obj)
            buf.write(b"\nendobj\n")

        xref_pos = buf.tell()
        buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        buf.write(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
        buf.write(
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )
        return buf.getvalue()
