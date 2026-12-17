import json
import struct
import uuid
import zlib
from datetime import datetime, timedelta

from config import UPLOADS_DIR, ensure_directories
from db import db_transaction, get_connection, local_today_iso, utc_now_iso


def _generate_demo_diagram_png(filename: str, bg_rgb: tuple[int, int, int], accent_rgb: tuple[int, int, int]) -> bytes:
    """Create a clean geometric PNG image using only Python stdlib (zlib + struct)."""
    width, height = 640, 400
    rows = []
    for y in range(height):
        row = bytearray([0])  # filter type 0
        for x in range(width):
            # Border frame
            if x < 12 or x >= width - 12 or y < 12 or y >= height - 12:
                r, g, b = accent_rgb
            # Top banner bar
            elif y < 72:
                r, g, b = accent_rgb
            # Center workshop bench / gauge graphic
            elif 120 <= y <= 290 and 120 <= x <= 520:
                if (x - 320) ** 2 + (y - 205) ** 2 <= 62 ** 2:
                    if (x - 320) ** 2 + (y - 205) ** 2 >= 48 ** 2:
                        r, g, b = accent_rgb
                    elif abs((x - 320) - (y - 205)) < 4 and x >= 320:
                        r, g, b = (220, 38, 38)
                    else:
                        r, g, b = (255, 255, 255)
                elif 140 <= x <= 210 and 150 <= y <= 260:
                    r, g, b = (30, 41, 59)
                elif 430 <= x <= 500 and 150 <= y <= 260:
                    r, g, b = (15, 118, 110)
                else:
                    r, g, b = (241, 245, 249)
            else:
                r, g, b = bg_rgb
            row.extend((r, g, b))
        rows.append(bytes(row))

    raw_data = b"".join(rows)
    compressed = zlib.compress(raw_data, 9)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


def has_any_demo_data() -> bool:
    conn = get_connection()
    try:
        for table in ("batches", "trainees", "trainers", "modules", "practical_tasks"):
            row = conn.execute(f"SELECT 1 FROM {table} WHERE is_demo = 1 LIMIT 1").fetchone()
            if row:
                return True
        return False
    finally:
        conn.close()


def has_any_core_data() -> bool:
    conn = get_connection()
    try:
        for table in ("batches", "trainees", "trainers", "modules", "practical_tasks"):
            row = conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
            if row:
                return True
        return False
    finally:
        conn.close()


def clear_demo_data() -> dict[str, int]:
    """Remove only is_demo = 1 records, leaving real records (is_demo = 0) untouched."""
    ensure_directories()
    deleted_counts: dict[str, int] = {}
    photo_files_to_remove: list[str] = []

    with db_transaction() as conn:
        rows = conn.execute("SELECT filename FROM evidence_photos WHERE is_demo = 1").fetchall()
        photo_files_to_remove.extend(r["filename"] for r in rows if r["filename"])

        # Delete child/dependent demo records safely in FK order
        tables_in_order = [
            "trainer_feedback",
            "evidence_photos",
            "assessments",
            "practice_attempts",
            "quiz_attempts",
            "lesson_completions",
            "attendance_records",
            "trainees",
            "batches",
            "trainers",
            "practical_tasks",
            "modules",
        ]
        for table in tables_in_order:
            cur = conn.execute(f"DELETE FROM {table} WHERE is_demo = 1")
            deleted_counts[table] = cur.rowcount

    for fname in photo_files_to_remove:
        p = UPLOADS_DIR / fname
        if p.exists() and p.is_file():
            try:
                p.unlink()
            except OSError:
                pass

    return deleted_counts


def seed_demo_data(force: bool = False) -> bool:
    """Populate initial clearly labeled Demo Data if database has no core data (or force=True)."""
    if not force and has_any_core_data():
        return False

    if force:
        clear_demo_data()

    ensure_directories()
    now = utc_now_iso()
    today_dt = datetime.strptime(local_today_iso(), "%Y-%m-%d")
    d = lambda offset_days: (today_dt + timedelta(days=offset_days)).strftime("%Y-%m-%d")

    with db_transaction() as conn:
        # App settings defaults
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
            ("centre_name", "SparkL Demonstration Training Workshop (Demo Centre)", now),
        )
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
            ("default_daily_hours", "6.0", now),
        )

        # 1. Demo Trainers (fictional)
        trainers_data = [
            (
                "TNR-DEMO-01",
                "Raghavendra Nair (Demo Data)",
                "+91-98000-00101",
                "demo.trainer1@sparkl.example",
                "Petrol Two-Wheeler Servicing & Mechanical Systems",
                "9 years fictional workshop instruction experience (Demo Data)",
                "Active",
                "Fictional demonstration trainer record. Do not treat as an appointed trainer.",
            ),
            (
                "TNR-DEMO-02",
                "Meenakshi Deshmukh (Demo Data)",
                "+91-98000-00102",
                "demo.trainer2@sparkl.example",
                "Two-Wheeler Electrical & EV Low/High-Voltage Safety",
                "7 years fictional EV diagnostics & safety supervision experience (Demo Data)",
                "Active",
                "Fictional demonstration trainer record. Do not treat as an appointed trainer.",
            ),
        ]
        trainer_pks = []
        for t in trainers_data:
            cur = conn.execute(
                """
                INSERT INTO trainers (
                    trainer_id, full_name, phone, email, specialisation,
                    experience, status, notes, is_archived, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?)
                """,
                (*t, now, now),
            )
            trainer_pks.append(cur.lastrowid)

        # 2. Demo Batch (Capacity 20)
        cur = conn.execute(
            """
            INSERT INTO batches (
                batch_id, batch_name, start_date, end_date, max_capacity,
                status, notes, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (
                "BAT-2026-DEMO",
                "Demo Batch 01 – Petrol & EV Foundations (Demo Data)",
                d(-14),
                d(46),
                20,
                "Active",
                "Fictional demonstration batch illustrating a 60-hour ITI/Polytechnic workshop cohort.",
                now,
                now,
            ),
        )
        batch_pk = cur.lastrowid

        for tpk in trainer_pks:
            conn.execute(
                "INSERT INTO batch_trainers (batch_pk, trainer_pk, assigned_at) VALUES (?, ?, ?)",
                (batch_pk, tpk, now),
            )

        # 3. Demo Trainees (9 fictional ITI/Polytechnic trainees aged 18-25)
        trainees_data = [
            ("TRN-DEMO-001", "Aarav Kulkarni (Demo Data)", 20, "Male", "+91-90000-10001", "aarav.demo@example.invalid", "ITI (NCVT)", "Demo Govt ITI Pune", "Mechanic Motor Vehicle", "Demo Locality A", d(-14), "Active"),
            ("TRN-DEMO-002", "Priya Sharma (Demo Data)", 21, "Female", "+91-90000-10002", "priya.demo@example.invalid", "Polytechnic Diploma", "Demo Polytechnic Nashik", "Electrical Engineering", "Demo Locality B", d(-14), "Active"),
            ("TRN-DEMO-003", "Karthik Venkatesh (Demo Data)", 19, "Male", "+91-90000-10003", "", "ITI (SCVT)", "Demo ITI Coimbatore", "Electrician", "Demo Locality C", d(-14), "Active"),
            ("TRN-DEMO-004", "Sneha Patel (Demo Data)", 22, "Female", "+91-90000-10004", "sneha.demo@example.invalid", "Polytechnic Diploma", "Demo Polytechnic Vadodara", "Mechanical Engineering", "Demo Locality D", d(-13), "Active"),
            ("TRN-DEMO-005", "Imran Shaikh (Demo Data)", 20, "Male", "+91-90000-10005", "", "ITI (NCVT)", "Demo ITI Nagpur", "Mechanic Two & Three Wheeler", "Demo Locality E", d(-13), "Active"),
            ("TRN-DEMO-006", "Divya Menon (Demo Data)", 23, "Female", "+91-90000-10006", "divya.demo@example.invalid", "Polytechnic Diploma", "Demo Govt Polytechnic Kochi", "Automobile Engineering", "Demo Locality F", d(-12), "Active"),
            ("TRN-DEMO-007", "Rohit Verma (Demo Data)", 19, "Male", "+91-90000-10007", "", "ITI (NCVT)", "Demo ITI Lucknow", "Fitter", "Demo Locality G", d(-12), "Active"),
            ("TRN-DEMO-008", "Ananya Das (Demo Data)", 21, "Female", "+91-90000-10008", "", "ITI (NCVT)", "Demo ITI Bhubaneswar", "Electronics Mechanic", "Demo Locality H", d(-10), "Active"),
            ("TRN-DEMO-009", "Suresh Yadav (Demo Data)", 24, "Male", "+91-90000-10009", "", "ITI (SCVT)", "Demo ITI Jaipur", "Mechanic Motor Vehicle", "Demo Locality I", d(-14), "Withdrawn"),
        ]
        trainee_pks = []
        for tr in trainees_data:
            cur = conn.execute(
                """
                INSERT INTO trainees (
                    trainee_id, full_name, age, gender, phone, email,
                    education_qualification, institution, specialisation, address,
                    joining_date, batch_pk, emergency_contact, profile_photo_path,
                    status, is_archived, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, 0, 1, ?, ?)
                """,
                (*tr[:11], batch_pk, "+91-90000-99999 (Demo)", tr[11], now, now),
            )
            trainee_pks.append(cur.lastrowid)

        # 4. Demo Attendance Records (last 5 workshop days)
        attendance_days = [-5, -4, -3, -2, -1]
        status_matrix = [
            ["Present", "Present", "Present", "Present", "Present"],
            ["Present", "Present", "Late", "Present", "Present"],
            ["Present", "Half-day", "Present", "Present", "Present"],
            ["Present", "Present", "Present", "Excused", "Present"],
            ["Present", "Absent", "Present", "Late", "Present"],
            ["Present", "Present", "Present", "Present", "Half-day"],
            ["Late", "Present", "Absent", "Present", "Present"],
            ["Present", "Present", "Present", "Present", "Present"],
        ]
        hours_map = {"Present": 6.0, "Late": 5.5, "Half-day": 3.0, "Absent": 0.0, "Excused": 0.0}
        for t_idx, tpk in enumerate(trainee_pks[:8]):
            for day_idx, offset in enumerate(attendance_days):
                st = status_matrix[t_idx][day_idx]
                hrs = hours_map[st]
                att_date = d(offset)
                remark = "Demo attendance record" if st != "Present" else ""
                cur = conn.execute(
                    """
                    INSERT INTO attendance_records (
                        trainee_pk, batch_pk, attendance_date, status, hours_attended,
                        remarks, is_demo, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (tpk, batch_pk, att_date, st, hrs, remark, now, now),
                )
                conn.execute(
                    """
                    INSERT INTO attendance_audit_log (
                        attendance_pk, trainee_pk, batch_pk, attendance_date, action,
                        previous_status, new_status, previous_hours, new_hours,
                        previous_remarks, new_remarks, changed_by, changed_at
                    ) VALUES (?, ?, ?, ?, 'CREATE', '', ?, 0, ?, '', ?, 'Demo Seeder', ?)
                    """,
                    (cur.lastrowid, tpk, batch_pk, att_date, st, hrs, remark, now),
                )

        # 5. Proposed 60-Hour Curriculum (6 Modules + Lessons + Quizzes)
        modules_spec = [
            {
                "code": "MOD-01",
                "title": "Workshop foundations, tools and safety",
                "description": "Proposed foundation module introducing workshop conduct, PPE, hand tool identification, safe tool handling, and general workshop hazard control.",
                "objectives": "Demonstrate safe workshop behaviour, wear appropriate PPE, identify common two-wheeler hand tools, and keep work bays clean and hazard-free.",
                "hours": 8,
                "topics": ["Workshop conduct", "Personal protective equipment (PPE)", "Tool identification", "Tool handling & care", "General workshop safety & housekeeping"],
                "safety_notes": "Closed-toe safety footwear and eye protection are mandatory in active service bays. Report spills, damaged cords, and unstable stands immediately to the supervising trainer.",
                "lessons": [
                    ("Workshop conduct & bay discipline", 45, "Covers reporting on time, tool-shadow-board discipline, keeping walkways clear, and working only under trainer authorisation.", "Never operate lifts, air tools, or grinders without trainer briefing."),
                    ("Personal protective equipment (PPE)", 45, "Covers safety glasses, closed safety shoes, nitrile/work gloves, and insulated gloves for electrical tasks.", "Remove loose jewellery, watches, and loose sleeves near rotating parts."),
                    ("Tool identification & handling", 60, "Spanners, socket sets, torque wrenches, screwdrivers, feeler gauges, tyre pressure gauges, and multimeter overview.", "Use the correct size wrench/socket; never use a pipe extension on standard ratchets."),
                    ("General workshop safety & fire readiness", 45, "Oil spill containment, battery acid/electrolyte precautions, fire extinguisher classes, and emergency shut-off locations.", "Maintain clear access to fire exits and eyewash stations."),
                ],
                "quiz_title": "Module 1 Knowledge Check: Workshop Foundations & Safety",
                "questions": [
                    ("mcq", "Which type of footwear is required inside an active two-wheeler workshop bay?", ["Open sandals", "Closed-toe safety shoes", "Running slippers", "Any casual shoe"], "Closed-toe safety shoes", "Closed-toe safety shoes protect feet from dropped tools, hot parts, and vehicle stands."),
                    ("tf", "You may use an adjustable wrench instead of a properly sized socket on tight engine fasteners.", ["True", "False"], "False", "Using ill-fitting tools rounds fastener heads and can cause hand injuries."),
                    ("tf", "Passing this safety quiz automatically qualifies a trainee to work independently on workshop lifts.", ["True", "False"], "False", "Quizzes check theoretical recall only; practical competency requires supervised workshop assessment."),
                ],
            },
            {
                "code": "MOD-02",
                "title": "Petrol two-wheeler servicing",
                "description": "Proposed module covering four-stroke engine fundamentals, engine oil checks and changes, tyre and brake inspection, and routine periodic servicing.",
                "objectives": "Understand basic petrol two-wheeler subsystems and assist with supervised routine inspection, oil changing, brake checks, and tyre servicing.",
                "hours": 14,
                "topics": ["Engine fundamentals", "Engine oil", "Tyre inspection", "Brake inspection", "Routine servicing", "Basic maintenance"],
                "safety_notes": "Allow hot exhausts and engine oil to cool to a safe handling temperature before draining. Support the vehicle securely on a centre stand or workshop paddock stand.",
                "lessons": [
                    ("Four-stroke engine fundamentals", 60, "Overview of intake, compression, power, and exhaust strokes, air filtration, spark ignition, and cooling fins/liquid cooling.", "Keep ignition OFF and key removed before inspecting moving drivetrain parts."),
                    ("Engine oil grades & oil change workflow", 60, "Checking dipstick/sight-glass levels, viscosity concepts, drain plug washer inspection, and responsible used-oil collection.", "Hot engine oil can scald; wear nitrile gloves and eye protection."),
                    ("Tyre & wheel inspection", 60, "Tread wear indicators, sidewall cracks, valve stem check, and cold tyre pressure measurement.", "Never exceed sidewall maximum pressure rating."),
                    ("Brake inspection & routine servicing checklist", 75, "Inspecting drum brake play, disc pad thickness, brake fluid sight glass, cable lubrication, and chain slack.", "Always test brake lever feel at low speed in an approved test lane only after trainer sign-off."),
                ],
                "quiz_title": "Module 2 Knowledge Check: Petrol Two-Wheeler Servicing",
                "questions": [
                    ("mcq", "When should tyre pressure ideally be measured for an accurate reading?", ["Immediately after a 30 km highway ride", "When the tyres are cold", "Only after washing with hot water", "While the rider is seated"], "When the tyres are cold", "Heat increases air pressure inside the tyre; cold checks match standard specification."),
                    ("tf", "Used engine oil can be poured into regular storm drains if diluted with water.", ["True", "False"], "False", "Used oil is hazardous waste and must be collected in sealed waste oil drums."),
                    ("mcq", "Which component should be inspected alongside brake pad thickness on a hydraulic disc brake?", ["Headlight bulb", "Brake fluid level & hose condition", "Horn relay", "Seat hinge"], "Brake fluid level & hose condition", "Fluid level, leaks, and hose integrity directly affect braking safety."),
                ],
            },
            {
                "code": "MOD-03",
                "title": "Electrical fundamentals",
                "description": "Proposed module introducing 12V battery basics, wiring harnesses, fuses, continuity/voltage measurement, and safe low-voltage electrical checks.",
                "objectives": "Read basic wiring diagrams, check fuse integrity, measure 12V battery state safely, and avoid short circuits.",
                "hours": 8,
                "topics": ["Battery basics", "Wiring", "Fuses", "Electrical inspection", "Safe electrical checks"],
                "safety_notes": "Disconnect the negative terminal first when removing a 12V auxiliary battery. Verify multimeter dial setting and probe jacks before touching any circuit.",
                "lessons": [
                    ("12V Battery basics & safe handling", 45, "Voltage vs current, open-circuit resting voltage checks, terminal corrosion inspection, and safe charging area ventilation.", "Avoid sparks near batteries; wear eye protection."),
                    ("Wiring harnesses, connectors & fuses", 50, "Wire colour conventions, weatherproof couplers, blade/glass fuse ratings, and why never to bypass a blown fuse.", "Never replace a blown fuse with foil, wire, or a higher-ampere fuse."),
                    ("Safe multimeter & electrical inspection", 60, "Selecting DC Volts vs Ohms/Continuity, inspecting insulation chafing, and checking ground continuity.", "Never measure resistance (Ohms) on a live powered circuit."),
                ],
                "quiz_title": "Module 3 Knowledge Check: Electrical Fundamentals",
                "questions": [
                    ("mcq", "If a 10A blade fuse keeps blowing, what is the safe workshop action?", ["Install a 25A fuse instead", "Bridge the holder with copper wire", "Inspect the circuit for a short or overload", "Remove the fuse permanently"], "Inspect the circuit for a short or overload", "A blown fuse indicates a fault; increasing the rating risks harness fire."),
                    ("tf", "You should measure resistance (Ohms) while the circuit is switched ON and powered.", ["True", "False"], "False", "Resistance checks must only be done on de-energised circuits to avoid meter damage and inaccurate readings."),
                ],
            },
            {
                "code": "MOD-04",
                "title": "EV systems and safety",
                "description": "Proposed module covering electric two-wheeler architecture, battery packs, BMS concepts, hub/mid-drive motors, controllers, charging, and strict high-voltage safety boundaries.",
                "objectives": "Identify major EV two-wheeler subsystems, understand BMS and charging roles, and follow strict supervision and isolation protocols.",
                "hours": 12,
                "topics": ["EV architecture", "Battery systems", "Battery Management System (BMS)", "Motor fundamentals", "Motor controllers", "Power electronics", "Charging systems", "High-voltage safety", "Basic diagnostics"],
                "safety_notes": "CRITICAL: Beginners must NEVER open sealed traction battery packs or work on energised high-voltage circuits unsupervised. Specialist authorisation, insulated PPE, and trainer supervision are mandatory.",
                "lessons": [
                    ("EV architecture & subsystem identification", 60, "Distinguishing traction battery pack, BMS, DC-DC converter, motor controller, hub/BLDC/PMSM motor, and charging port.", "High-voltage orange cables indicate elevated voltage circuits; do not probe blindly."),
                    ("Battery packs, BMS & charging systems", 60, "Role of the BMS in cell balancing, thermal protection, over-current cutoff, and safe charger inspection.", "Inspect charger cords and connectors before plugging in; never use damaged chargers."),
                    ("Motors, controllers & power electronics", 60, "How throttle/hall sensors signal the controller to modulate phase power to the motor, plus regenerative braking overview.", "Ensure drive wheel is safely elevated and immobilised before any trainer-supervised spin test."),
                    ("High-voltage safety & boundary awareness", 75, "Lockout/tagout concepts, insulated tools, Class 0/00 glove inspection, and tasks strictly requiring specialist authorisation.", "Do not attempt internal battery pack repair; escalate HV faults to authorised specialists."),
                ],
                "quiz_title": "Module 4 Knowledge Check: EV Systems & Safety",
                "questions": [
                    ("tf", "An ITI/Polytechnic trainee in initial training may open a sealed EV traction battery pack independently without trainer authorisation.", ["True", "False"], "False", "Opening traction battery packs carries severe electrical/thermal hazards and requires specialist authorisation and supervision."),
                    ("mcq", "What is the primary purpose of a Battery Management System (BMS)?", ["Inflating tyres automatically", "Monitoring cell voltages, temperature, and protecting the battery pack", "Lubricating the drive chain", "Amplifying horn volume"], "Monitoring cell voltages, temperature, and protecting the battery pack", "The BMS safeguards pack health by monitoring voltage, current, and temperature limits."),
                    ("mcq", "What do bright orange cables on an electric two-wheeler typically indicate?", ["Low-pressure fuel lines", "High-voltage / traction power cabling", "Brake fluid hoses", "Speedometer mechanical cable"], "High-voltage / traction power cabling", "Orange sheathing is a standard safety identifier for elevated-voltage circuits."),
                ],
            },
            {
                "code": "MOD-05",
                "title": "Supervised practical tasks and basic diagnostics",
                "description": "Proposed practical module bridging classroom concepts to supervised bay tasks including inspections, routine servicing, and structured fault identification.",
                "objectives": "Execute foundational servicing checklists safely under trainer supervision and log observations accurately on job cards.",
                "hours": 12,
                "topics": ["Routine inspection", "Tyre pressure checking", "Oil changing", "Brake inspection", "Wheel removal and refitting", "Battery checks within approved safe procedures", "Basic fault identification"],
                "safety_notes": "Every practical bay task requires trainer presence, pre-task safety check, and final torque/safety verification before vehicle release.",
                "lessons": [
                    ("Structured 12-point routine inspection", 60, "Systematic walk-around covering controls, lights, tyres, brakes, fluids, fasteners, and leaks.", "Confirm vehicle stability on stand before beginning inspection."),
                    ("Wheel removal, inspection & refitting principles", 75, "Axle alignment, spacer orientation, brake calliper clearance, and verified torque tightening.", "Trainer must verify axle nut torque and brake engagement after refitting."),
                    ("Basic symptom-to-check fault identification", 75, "Distinguishing symptom vs root cause for no-start, weak lighting, uneven braking, and EV charger indicator faults.", "Follow approved diagnostic flowcharts; never guess by swapping live HV components."),
                ],
                "quiz_title": "Module 5 Knowledge Check: Supervised Practical Diagnostics",
                "questions": [
                    ("tf", "After refitting a wheel, a trainee must have the trainer verify axle torque and pump the brake lever before moving the vehicle.", ["True", "False"], "True", "Axle security and brake engagement are safety-critical verification steps."),
                    ("mcq", "When diagnosing a two-wheeler that will not turn on, what is the best first step?", ["Replace the motor immediately", "Check main switch, kill switch, fuse, and battery connection safely", "Cut wiring harness tape", "Bypass the side-stand sensor"], "Check main switch, kill switch, fuse, and battery connection safely", "Start with non-invasive, basic power and interlock checks."),
                ],
            },
            {
                "code": "MOD-06",
                "title": "Workplace readiness and final assessment",
                "description": "Proposed readiness module preparing trainees for service-centre communication, job cards, digital records, and final supervised competency evaluation.",
                "objectives": "Complete workshop job cards clearly, communicate respectfully with customers and supervisors, and maintain accurate digital service notes.",
                "hours": 6,
                "topics": ["Communication", "Customer interaction", "Understanding job cards", "Basic spreadsheet use", "Basic email communication", "Workplace behaviour"],
                "safety_notes": "Never record sensitive customer personal data in training photos or unapproved notes.",
                "lessons": [
                    ("Understanding job cards & service documentation", 45, "Recording vehicle symptoms, parts checked, safety observations, and work completed accurately.", "Avoid abbreviations that could confuse the next technician."),
                    ("Customer interaction & workplace communication", 45, "Listening to rider concerns, explaining findings simply without jargon, and professional workshop etiquette.", "Do not make unverified warranty or safety promises to customers."),
                    ("Basic spreadsheets & email communication", 45, "Entering daily parts/hours tables in spreadsheets and writing clear, polite service status emails.", "Double-check vehicle IDs and numbers before sending updates."),
                ],
                "quiz_title": "Module 6 Knowledge Check: Workplace Readiness",
                "questions": [
                    ("mcq", "What should be excluded when taking workshop training evidence photographs?", ["The tool being used", "Identifiable customer personal details and number plates where unnecessary", "Clean workbench area", "Tyre gauge dial"], "Identifiable customer personal details and number plates where unnecessary", "Protect customer privacy by keeping identifiable personal data out of training photos."),
                    ("tf", "Completing all 60 proposed training hours makes a trainee a fully certified master mechanic.", ["True", "False"], "False", "A 60-hour foundation programme builds supervised entry-level skills; ongoing workshop experience is essential."),
                ],
            },
        ]

        module_pks = []
        lesson_pks = []
        quiz_info = []
        for idx, m in enumerate(modules_spec, start=1):
            cur = conn.execute(
                """
                INSERT INTO modules (
                    module_code, title, description, learning_objectives, planned_hours,
                    topics_json, safety_notes, sort_order, is_proposed_curriculum,
                    is_archived, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 1, ?, ?)
                """,
                (
                    m["code"], m["title"], m["description"], m["objectives"], m["hours"],
                    json.dumps(m["topics"]), m["safety_notes"], idx, now, now,
                ),
            )
            mpk = cur.lastrowid
            module_pks.append(mpk)

            for l_idx, (l_title, l_mins, l_content, l_safety) in enumerate(m["lessons"], start=1):
                lcur = conn.execute(
                    """
                    INSERT INTO lessons (
                        module_pk, title, content, duration_minutes, diagram_url,
                        video_url, safety_notes, sort_order, is_demo, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, '', '', ?, ?, 1, ?, ?)
                    """,
                    (mpk, l_title, l_content, l_mins, l_safety, l_idx, now, now),
                )
                lesson_pks.append((mpk, lcur.lastrowid))

            qcur = conn.execute(
                """
                INSERT INTO quizzes (
                    module_pk, title, description, passing_score, is_active,
                    is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, 70, 1, 1, ?, ?)
                """,
                (
                    mpk,
                    m["quiz_title"],
                    "Knowledge check only — passing a quiz never automatically grants practical task competency.",
                    now,
                    now,
                ),
            )
            qpk = qcur.lastrowid
            q_questions = []
            for q_idx, (q_type, q_text, opts, corr, expl) in enumerate(m["questions"], start=1):
                qqcur = conn.execute(
                    """
                    INSERT INTO quiz_questions (
                        quiz_pk, question_type, question_text, options_json,
                        correct_answer, explanation, sort_order, is_demo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                    """,
                    (qpk, q_type, q_text, json.dumps(opts), corr, expl, q_idx),
                )
                q_questions.append((qqcur.lastrowid, corr))
            quiz_info.append((mpk, qpk, q_questions))

        # Demo lesson completions
        for tpk in trainee_pks[:6]:
            for mpk, lpk in lesson_pks[:7]:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO lesson_completions (
                        trainee_pk, lesson_pk, completed_at, recorded_by, notes, is_demo
                    ) VALUES (?, ?, ?, 'Demo Seeder', 'Completed during demo orientation', 1)
                    """,
                    (tpk, lpk, now),
                )

        # Demo quiz attempts
        for idx, tpk in enumerate(trainee_pks[:5]):
            mpk, qpk, q_questions = quiz_info[idx % 3]
            answers = {}
            correct_cnt = 0
            for q_idx, (qid, corr) in enumerate(q_questions):
                if idx == 3 and q_idx == 0:
                    answers[str(qid)] = "Wrong Demo Option"
                else:
                    answers[str(qid)] = corr
                    correct_cnt += 1
            total_q = len(q_questions)
            score = round((correct_cnt / total_q) * 100, 1) if total_q else 0
            passed = 1 if score >= 70 else 0
            conn.execute(
                """
                INSERT INTO quiz_attempts (
                    attempt_code, trainee_pk, quiz_pk, module_pk, attempt_date,
                    answers_json, score, correct_count, total_questions, passed,
                    attempt_number, recorded_by, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'Demo Seeder', 1, ?)
                """,
                (
                    f"QZ-DEMO-{idx+1:03d}", tpk, qpk, mpk, d(-2),
                    json.dumps(answers), score, correct_cnt, total_q, passed, now,
                ),
            )

        # 6. Practical Task Library (all 12 initial tasks)
        tasks_spec = [
            ("TSK-001", "Tyre pressure checking", "Wheels & Tyres", "General", "Beginner",
             "Inspect tyre condition and measure cold tyre pressure accurately using a calibrated gauge.",
             "Verify tread depth, inspect sidewalls, measure cold PSI, and adjust air pressure under supervision.",
             "Calibrated tyre pressure gauge, workshop air inflator with gauge, valve cap tray, tread depth gauge",
             "Wear safety glasses while inflating tyres. Never exceed maximum pressure marked on tyre sidewall.",
             "Module 1 Workshop Safety; Module 2 Tyre Inspection",
             ["Place vehicle securely on centre stand.", "Check tyre is cool and inspect tread/sidewalls for cuts or nails.", "Remove valve dust cap safely.", "Press gauge squarely onto valve stem and record reading.", "Top up or bleed air to specified cold pressure under trainer check.", "Refit valve cap securely."],
             "Accurate front and rear pressures recorded and tyres free of visible hazards.", 25,
             "Trainer supervision required during initial checks and air inflation"),
            ("TSK-002", "Engine oil changing", "Engine & Lubrication", "Petrol", "Beginner",
             "Safely drain used engine oil, inspect drain plug washer, refill approved grade oil, and check level.",
             "Demonstrate spill-free draining, proper torque awareness on drain plug, and accurate oil level verification.",
             "Socket/ring spanner set, drain pan, funnel, clean lint-free rags, nitrile gloves, safety glasses, torque wrench",
             "Confirm engine oil is warm—not scalding hot—before draining. Never over-torque drain plug. Dispose used oil in sealed drum.",
             "Module 1 PPE & Tools; Module 2 Engine Oil Basics",
             ["Support vehicle on level ground on centre stand.", "Place drain pan beneath drain plug and wear nitrile gloves/eye protection.", "Loosen drain plug with correct size socket and allow complete drain.", "Inspect drain plug threads and sealing washer; refit and torque under trainer verification.", "Refill recommended oil quantity via clean funnel and check dipstick/sight-glass level."],
             "Clean oil level within dipstick marks, zero leaks, used oil properly contained.", 45,
             "Trainer supervision and torque verification required"),
            ("TSK-003", "Brake inspection", "Braking System", "General", "Beginner",
             "Inspect front and rear brake levers/pedals, pad wear or drum indicator, cables, and fluid level.",
             "Identify worn brake linings, free-play adjustment limits, and hydraulic leak signs.",
             "Flashlight, vernier caliper / pad gauge, spanners, inspection mirror, safety glasses",
             "Do not inhale brake dust; never use compressed air to blow brake assemblies. Test braking only in designated check area.",
             "Module 2 Brake Inspection",
             ["Secure vehicle on stand.", "Check brake lever/pedal free play.", "Inspect disc pad thickness and rotor scoring (or drum wear indicator).", "Check hydraulic brake fluid sight glass and hose condition.", "Document findings on inspection sheet."],
             "Clear written assessment of pad/shoe wear, free play, and fluid condition.", 35,
             "Trainer supervision required before any brake adjustment or road check"),
            ("TSK-004", "Wheel removal and refitting", "Wheels & Tyres", "General", "Intermediate",
             "Remove a two-wheeler wheel safely, inspect axle/spacers/bearings, and refit with verified torque.",
             "Maintain spacer order, align wheel/chain/brake components, and confirm safe refitting.",
             "Centre/paddock stand, wheel axle wrenches, torque wrench, rubber mallet, clean rag, safety glasses",
             "Ensure vehicle cannot tip when wheel is removed. Trainer MUST verify axle nut torque and brake operation before moving vehicle.",
             "Module 1 Tool Handling; Tasks TSK-001 & TSK-003",
             ["Stabilise vehicle securely on stand with chocks.", "Loosen axle nut and note spacer positions carefully.", "Support wheel while sliding axle out cleanly.", "Inspect axle, spacers, bearings, and brake drum/disc.", "Refit wheel, spacers, and axle; tighten to spec with trainer torque check.", "Pump brake lever/pedal to verify full engagement."],
             "Wheel spins freely without bind, axle properly torqued, brake responsive.", 60,
             "Mandatory trainer supervision & final axle torque sign-off required"),
            ("TSK-005", "Battery condition checking", "Electrical Systems", "General", "Beginner",
             "Perform visual and multimeter resting-voltage checks on a 12V auxiliary battery within safe procedures.",
             "Check terminal cleanliness, casing integrity, and resting DC voltage without creating short circuits.",
             "Digital multimeter, insulated gloves, safety glasses, terminal brush, dielectric grease",
             "Keep metal tools away from bridging battery terminals. Wear eye protection. Do not test EV traction packs in this task.",
             "Module 3 Battery Basics & Multimeter Safety",
             ["Verify ignition is OFF and wear safety glasses + gloves.", "Inspect battery casing for bulges, cracks, or acid leaks.", "Inspect terminal clamps for corrosion or looseness.", "Set multimeter to DC Volts (20V range) and measure across terminals.", "Record resting voltage and report findings to trainer."],
             "Accurate resting voltage recorded and terminal condition documented safely.", 30,
             "Trainer supervision required; 12V auxiliary batteries only"),
            ("TSK-006", "Basic vehicle cleaning and inspection", "Pre-Delivery & Intake", "General", "Beginner",
             "Perform safe intake cleaning and structured 12-point visual pre-service inspection.",
             "Clean vehicle without forcing water into electrical connectors/EV ports and record pre-existing faults.",
             "Microfibre cloths, mild wash bucket, soft brush, inspection checklist, flashlight",
             "Never spray high-pressure water directly at EV battery enclosures, motor controllers, wiring couplers, or instrument clusters.",
             "Module 1 Conduct & Safety",
             ["Confirm charging port and ignition switches are closed/OFF.", "Perform dry visual check before washing.", "Clean bodywork avoiding direct spray onto electrical connectors.", "Dry contact areas and complete 12-point inspection checklist."],
             "Clean vehicle with documented intake inspection sheet.", 40,
             "Trainer supervision required around electrical/EV compartments"),
            ("TSK-007", "Routine servicing", "Periodic Maintenance", "Petrol", "Intermediate",
             "Execute a guided periodic servicing checklist including air filter check, chain check, oil check, and fastener inspection.",
             "Combine foundational servicing checks in logical sequence without missing safety steps.",
             "Standard mechanic tool kit, feeler/chain gauge, torque wrench, oil drain kit, PPE",
             "Follow workshop sequence; never bypass safety checks or rush fastener tightening.",
             "Tasks TSK-001, TSK-002, TSK-003",
             ["Complete intake safety walk-around.", "Inspect air filter element condition.", "Check engine oil level/change if scheduled.", "Inspect drive chain slack and lubrication.", "Check brakes, tyres, lights, and horn.", "Complete job card summary for trainer review."],
             "Completed periodic service job card signed off by supervising trainer.", 75,
             "Supervised workshop activity; trainer sign-off required"),
            ("TSK-008", "Basic fault identification", "Diagnostics", "General", "Intermediate",
             "Use structured non-invasive observation to identify probable causes of common starting, lighting, or braking symptoms.",
             "Separate observed symptoms from assumptions using logical elimination.",
             "Inspection checklist, digital multimeter, flashlight, PPE",
             "Do not dismantle sealed assemblies or bypass safety interlocks during fault identification.",
             "Modules 2, 3 & 5",
             ["Record reported symptom clearly.", "Verify basic safety/power interlocks (kill switch, side-stand switch, fuse).", "Inspect visible connectors, cables, and fluid/mechanical state.", "List probable causes and proposed next safe checks for trainer approval."],
             "Accurate written fault-tree summary approved by trainer.", 45,
             "Trainer supervision required before any disassembly"),
            ("TSK-009", "Wiring and fuse inspection", "Electrical Systems", "General", "Intermediate",
             "Inspect accessible low-voltage wiring runs, couplers, and fuse boxes for chafing, loose pins, or blown fuses.",
             "Test fuse continuity safely on de-energised circuits and inspect harness routing.",
             "Digital multimeter, fuse puller, flashlight, insulated gloves, safety glasses",
             "Disconnect 12V negative terminal before continuity checks. Never install an oversized fuse.",
             "Module 3 Wiring, Fuses & Safe Electrical Checks",
             ["Switch ignition OFF and isolate 12V negative terminal if testing continuity.", "Inspect fuse box cover diagram and remove suspect fuse using fuse puller.", "Test fuse continuity with multimeter.", "Inspect harness routing near steering head and frame edges for abrasion.", "Report findings and obtain trainer approval before re-energising."],
             "Fuse condition verified and harness inspection logged safely.", 40,
             "Trainer supervision required"),
            ("TSK-010", "EV component identification", "EV Systems", "EV", "Beginner",
             "Visually identify major electric two-wheeler components on a de-energised training unit without touching live terminals.",
             "Locate traction battery enclosure, BMS indicator, controller, motor, DC-DC converter, and orange HV routing.",
             "Pointer stick (non-conductive), safety glasses, EV layout chart",
             "VISUAL IDENTIFICATION ONLY. Do not open covers or disconnect orange HV connectors.",
             "Module 4 EV Architecture",
             ["Confirm training EV is switched OFF and charger unplugged.", "Point out traction battery location and safety labels.", "Identify motor controller, drive motor, DC-DC converter, and charging port.", "Trace orange HV cable paths visually without pulling cables.", "Explain the role of each component to the trainer."],
             "All major EV subsystems identified accurately with zero unsafe contact.", 30,
             "Trainer supervision required; visual non-invasive check only"),
            ("TSK-011", "Safe EV system inspection", "EV Systems", "EV", "Supervised Advanced",
             "Conduct external visual safety inspection of EV charging port, external cabling, warning decals, and isolation readiness.",
             "Recognise external EV damage hazards (swollen pack housing, nicked orange insulation, burnt charger pins) and escalate properly.",
             "Insulated PPE (as specified by trainer), flashlight, inspection mirror, safety barricade/cone",
             "HIGH-VOLTAGE SAFETY CRITICAL: Specialist authorisation and direct trainer supervision required. Never open traction packs or probe HV circuits.",
             "Module 4 EV Systems & High-Voltage Safety; Task TSK-010",
             ["Place safety boundary/cone around EV bay and confirm charger disconnected.", "Inspect PPE condition before approaching vehicle.", "Inspect charging socket and charger plug for scorching or bent pins.", "Visually inspect external HV cable sheathing and battery enclosure underside for impact damage.", "Confirm readiness/escalation status on EV safety log."],
             "Safe external EV inspection completed with proper hazard escalation.", 45,
             "Direct trainer supervision & specialist authorisation required"),
            ("TSK-012", "Basic diagnostic procedure", "Diagnostics", "General", "Supervised Advanced",
             "Perform a structured end-to-end basic diagnostic check and document findings on a workshop job card.",
             "Follow approved diagnostic sequence safely across mechanical and low-voltage checks and present clear findings.",
             "Digital multimeter, service checklist, job card form, basic hand tools, PPE",
             "Follow approved workshop procedures only. Escalate EV HV or complex internal engine faults to senior trainer.",
             "Modules 1–6 and prior practical tasks",
             ["Review rider/trainee symptom report on job card.", "Confirm safe bay setup and PPE.", "Perform baseline visual, mechanical, and safe low-voltage checks.", "Record measurements alongside expected normal ranges.", "Present recommended next action to supervising trainer."],
             "Structured diagnostic sheet completed with accurate measurements and safe recommendations.", 50,
             "Trainer supervision required throughout diagnostic workflow"),
        ]

        standard_criteria = [
            ("Maintains workshop safety & wears required PPE", 1, 1),
            ("Correctly identifies components", 0, 1),
            ("Selects suitable tools", 0, 1),
            ("Uses tools correctly without damage", 0, 1),
            ("Follows the correct step-by-step procedure", 0, 1),
            ("Completes the task accurately", 0, 1),
            ("Explains findings clearly (optional verbal check)", 0, 0),
        ]

        task_pks = []
        task_criteria_map = {}
        for t in tasks_spec:
            cur = conn.execute(
                """
                INSERT INTO practical_tasks (
                    task_id, title, category, vehicle_type, difficulty_level,
                    description, learning_objectives, tools_equipment, safety_precautions,
                    required_prior_knowledge, steps_json, expected_outcome,
                    estimated_duration_minutes, supervision_requirement, status,
                    is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active', 1, ?, ?)
                """,
                (*t[:10], json.dumps(t[10]), t[11], t[12], t[13], now, now),
            )
            tpk = cur.lastrowid
            task_pks.append(tpk)
            c_rows = []
            for c_idx, (c_text, is_sc, is_mand) in enumerate(standard_criteria, start=1):
                # For EV tasks, make isolation/authorisation explicitly safety-critical too
                if t[3] == "EV" and "procedure" in c_text.lower():
                    is_sc = 1
                ccur = conn.execute(
                    """
                    INSERT INTO task_criteria (
                        task_pk, criterion_text, is_safety_critical, is_mandatory,
                        sort_order, is_demo
                    ) VALUES (?, ?, ?, ?, ?, 1)
                    """,
                    (tpk, c_text, is_sc, is_mand, c_idx),
                )
                c_rows.append((ccur.lastrowid, c_text, is_sc, is_mand))
            task_criteria_map[tpk] = c_rows

        # 7. Demo Practice Attempts, Assessments (mixed outcomes), Feedback & Sample Photo Evidence
        demo_attempts = [
            # (trainee_idx, task_idx, trainer_idx, attempt_num, day_offset, dur, work, tools, obs, status)
            (0, 0, 0, 1, -4, 25, "Checked front & rear cold tyre pressures on commuter petrol scooter.", "Tyre gauge, air inflator", "Steady gauge placement, zero air leak.", "Competent"),
            (0, 1, 0, 1, -2, 45, "Inspected engine oil level via dipstick per model manual and checked filler seal.", "Manufacturer manual, clean lint-free rag, nitrile gloves, safety glasses", "Clean bay, verified dipstick level.", "Competent"),
            (1, 4, 1, 1, -3, 30, "Measured 12V auxiliary battery resting voltage and inspected terminals.", "Multimeter, insulated gloves, safety glasses", "Good multimeter setup and safe probe handling.", "Competent"),
            (1, 9, 1, 1, -1, 30, "Identified traction battery, BMS label, controller, hub motor & orange HV cables.", "Non-conductive pointer, safety glasses", "Accurate identification without touching HV connectors.", "Competent"),
            (2, 0, 0, 1, -3, 25, "Attempted tyre pressure measurement; forgot to confirm cold tyre status initially.", "Tyre pressure gauge", "Needed prompt to wear safety glasses before using air line.", "Reassessment required"),
            (2, 0, 0, 2, -1, 25, "Second attempt: wore PPE immediately and accurately measured & adjusted both tyres.", "Tyre pressure gauge, safety glasses", "Corrected earlier safety omission; accurate readings.", "Competent"),
            (3, 2, 0, 1, -2, 35, "Inspected front disc pads and rear drum play; missed measuring rear free play accurately.", "Flashlight, ruler, spanners", "Safe stand setup, needs more practice measuring drum free play.", "Needs practice"),
            (4, 3, 0, 1, -1, 55, "Removed and refitted rear wheel under direct trainer supervision.", "Axle spanner, paddock stand, torque wrench", "Awaiting formal trainer checklist sign-off.", "Not assessed"),
        ]

        attempt_pks = []
        assessment_pks = []
        for idx, da in enumerate(demo_attempts, start=1):
            t_idx, task_idx, tnr_idx, att_num, day_off, dur, work, tools, obs, st = da
            tr_pk = trainee_pks[t_idx]
            tk_pk = task_pks[task_idx]
            tnr_pk = trainer_pks[tnr_idx]
            att_cur = conn.execute(
                """
                INSERT INTO practice_attempts (
                    attempt_id, trainee_pk, task_pk, batch_pk, trainer_pk,
                    attempt_number, attempt_date, duration_minutes, work_performed,
                    tools_used, observations, assessment_status, is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    f"ATT-DEMO-{idx:04d}", tr_pk, tk_pk, batch_pk, tnr_pk,
                    att_num, d(day_off), dur, work, tools, obs, st, now, now,
                ),
            )
            att_pk = att_cur.lastrowid
            attempt_pks.append((att_pk, tr_pk, tk_pk, tnr_pk, st, d(day_off)))

            if st != "Not assessed":
                safety_passed = 0 if st == "Reassessment required" else 1
                mandatory_passed = 1 if st == "Competent" else 0
                as_cur = conn.execute(
                    """
                    INSERT INTO assessments (
                        assessment_id, trainee_pk, task_pk, attempt_pk, batch_pk,
                        trainer_pk, assessment_date, overall_result, safety_passed,
                        mandatory_passed, recommended_next_action, evaluated_by_admin,
                        is_demo, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Demo Seeder', 1, ?, ?)
                    """,
                    (
                        f"ASM-DEMO-{idx:04d}", tr_pk, tk_pk, att_pk, batch_pk,
                        tnr_pk, d(day_off), st, safety_passed, mandatory_passed,
                        "Proceed to next task" if st == "Competent" else "Complete supervised practice before reassessment",
                        now, now,
                    ),
                )
                as_pk = as_cur.lastrowid
                assessment_pks.append(as_pk)

                for crit_pk, crit_text, is_sc, is_mand in task_criteria_map[tk_pk]:
                    res = "Pass"
                    if st == "Reassessment required" and is_sc:
                        res = "Needs practice"
                    elif st == "Needs practice" and "procedure" in crit_text.lower():
                        res = "Needs practice"
                    elif not is_mand and idx % 2 == 0:
                        res = "Not applicable"
                    conn.execute(
                        """
                        INSERT INTO assessment_criterion_results (
                            assessment_pk, criterion_pk, criterion_text,
                            is_safety_critical, is_mandatory, result, notes
                        ) VALUES (?, ?, ?, ?, ?, ?, '')
                        """,
                        (as_pk, crit_pk, crit_text, is_sc, is_mand, res),
                    )

                conn.execute(
                    """
                    INSERT INTO assessment_audit_log (
                        assessment_pk, action, previous_result, new_result,
                        changed_by, change_note, changed_at
                    ) VALUES (?, 'CREATE', '', ?, 'Demo Seeder', 'Initial demo assessment record', ?)
                    """,
                    (as_pk, st, now),
                )

                feedback_texts = {
                    "Competent": (
                        "Followed sequence methodically and kept workspace tidy.",
                        "Continue building speed without compromising tool accuracy.",
                        "All PPE and workshop safety steps followed properly.",
                        "Minor hesitation initially when reading gauge/torque setting.",
                        "Ready for next supervised task in curriculum.",
                        "Approved to progress.",
                    ),
                    "Reassessment required": (
                        "Demonstrated willingness to follow steps and handle gauge carefully.",
                        "Must wear eye protection before connecting compressed air lines.",
                        "SAFETY OBSERVATION: Attempted air inflation before putting on safety glasses.",
                        "Forgot PPE step under time pressure.",
                        "15-minute safety briefing + 1 supervised practice attempt.",
                        "Reassessment required after safety check.",
                    ),
                    "Needs practice": (
                        "Good stand placement and clear visual pad inspection.",
                        "Needs practice measuring rear drum lever free play accurately.",
                        "Safety protocols maintained throughout.",
                        "Confused free-play measurement points on brake pedal.",
                        "Repeat brake free-play measurement on two training vehicles.",
                        "Schedule second attempt after guided practice.",
                    ),
                }
                fb = feedback_texts[st]
                conn.execute(
                    """
                    INSERT INTO trainer_feedback (
                        assessment_pk, trainee_pk, trainer_pk,
                        what_went_well, needs_improvement, safety_observations,
                        mistakes_difficulties, recommended_practice,
                        next_assessment_recommendation, is_demo, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (as_pk, tr_pk, tnr_pk, *fb, now, now),
                )

        # 8. Sample Demonstration Illustrations (2 clean synthetic PNGs labeled Demo Data)
        demo_images = [
            (
                "demo_tyre_gauge.png",
                (236, 244, 255),
                (15, 23, 42),
                attempt_pks[0][0],
                attempt_pks[0][1],
                attempt_pks[0][2],
                assessment_pks[0],
                "DEMO ILLUSTRATION (Demo Data): Tyre pressure gauge calibration & cold check setup",
            ),
            (
                "demo_ev_safety_bay.png",
                (236, 253, 245),
                (15, 118, 110),
                attempt_pks[3][0],
                attempt_pks[3][1],
                attempt_pks[3][2],
                assessment_pks[3],
                "DEMO ILLUSTRATION (Demo Data): EV non-invasive subsystem identification bay",
            ),
        ]
        for idx, (orig_name, bg, acc, att_pk, tr_pk, tk_pk, as_pk, caption) in enumerate(demo_images, start=1):
            png_bytes = _generate_demo_diagram_png(orig_name, bg, acc)
            stored_name = f"demo_{uuid.uuid4().hex[:12]}.png"
            (UPLOADS_DIR / stored_name).write_bytes(png_bytes)
            conn.execute(
                """
                INSERT INTO evidence_photos (
                    photo_id, trainee_pk, attempt_pk, assessment_pk, batch_pk, task_pk,
                    filename, original_filename, mime_type, file_size, caption,
                    upload_date, uploaded_by, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'image/png', ?, ?, ?, 'Demo Seeder', 1, ?)
                """,
                (
                    f"PHO-DEMO-{idx:04d}", tr_pk, att_pk, as_pk, batch_pk, tk_pk,
                    stored_name, orig_name, len(png_bytes), caption, d(-1), now,
                ),
            )

    from curriculum_data import sync_proposed_curriculum
    sync_proposed_curriculum(force=True)
    return True
