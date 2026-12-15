(function (S) {
  const pages = (S.pages = S.pages || {});

  // =========================================================================
  // 8. PRACTICAL ASSESSMENT SYSTEM & TRAINER FEEDBACK
  // =========================================================================
  S.startAssessmentForAttempt = function (attemptId) {
    S.state.presetAttemptId = attemptId;
    S.navigate("assessments");
  };

  S.openAssessmentModal = async function (presetAttemptId = null, existingAssessment = null) {
    const [{ batches }, { trainees }, { tasks }, { attempts }, { trainers }] = await Promise.all([
      S.api("/api/batches"),
      S.api("/api/trainees"),
      S.api("/api/tasks"),
      S.api("/api/attempts"),
      S.api("/api/trainers"),
    ]);

    const activeTrainers = trainers.filter((t) => t.status === "Active");
    const ea = existingAssessment;
    const initialAttempt = ea
      ? attempts.find((a) => a.id === ea.attempt_pk)
      : attempts.find((a) => a.id === Number(presetAttemptId)) || attempts[0];

    S.openModal(
      ea ? `Edit Assessment: ${ea.assessment_id}` : "Conduct Competency-Based Practical Assessment",
      `
      <div class="alert alert-warning">
        <strong>Competency Rules:</strong> A task can ONLY be marked <strong>Competent</strong> when ALL mandatory criteria and ALL safety-critical criteria Pass, with trainer and date recorded. A safety-critical failure prevents Competent status. Quiz scores never affect practical competency.
      </div>
      <form id="assess-form" class="stack-md">
        <div class="form-grid">
          <div class="field">
            <label>1. Batch Filter</label>
            <select id="as-batch" ${ea ? "disabled" : ""}>
              <option value="">All Batches</option>
              ${batches.map((b) => `<option value="${b.id}" ${initialAttempt?.batch_pk === b.id ? "selected" : ""}>${S.esc(b.batch_name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>2. Trainee</label>
            <select id="as-trainee" ${ea ? "disabled" : ""}>
              <option value="">All Trainees</option>
              ${trainees.map((t) => `<option value="${t.id}" ${initialAttempt?.trainee_pk === t.id ? "selected" : ""}>${S.esc(t.trainee_id)} · ${S.esc(t.full_name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>3. Practical Task</label>
            <select id="as-task" ${ea ? "disabled" : ""}>
              <option value="">All Tasks</option>
              ${tasks.map((tk) => `<option value="${tk.id}" ${initialAttempt?.task_pk === tk.id ? "selected" : ""}>${S.esc(tk.task_id)} · ${S.esc(tk.title)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>4. Practice Attempt *</label>
            <select id="as-attempt" name="attempt_pk" required ${ea ? "disabled" : ""}></select>
          </div>
          <div class="field">
            <label>5. Evaluating Trainer *</label>
            <select id="as-trainer" name="trainer_pk" required>
              <option value="">-- Select Trainer --</option>
              ${activeTrainers.map((tn) => `<option value="${tn.id}" ${(ea?.trainer_pk || initialAttempt?.trainer_pk) === tn.id ? "selected" : ""}>${S.esc(tn.full_name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Assessment Date *</label>
            <input name="assessment_date" type="date" required value="${S.esc(ea?.assessment_date || S.todayISO())}" />
          </div>
        </div>

        <div>
          <h4 style="font-size:0.98rem;margin-bottom:8px;">6. Task-Specific Assessment Checklist</h4>
          <div id="as-criteria-list" class="stack-sm"></div>
        </div>

        <div id="as-rule-status" class="alert alert-info"></div>

        <div class="form-grid">
          <div class="field">
            <label>Overall Competency Result *</label>
            <select id="as-overall" name="overall_result" required>
              ${["Competent", "Needs practice", "Reassessment required", "Not assessed"]
                .map((r) => `<option value="${r}" ${(ea?.overall_result || "Competent") === r ? "selected" : ""}>${r}</option>`)
                .join("")}
            </select>
          </div>
          <div class="field">
            <label>Recommended Next Action</label>
            <input name="recommended_next_action" type="text" value="${S.esc(ea?.recommended_next_action || "")}" placeholder="e.g. Proceed to next task / Repeat with supervision" />
          </div>
        </div>

        <div style="border:1px solid var(--border);border-radius:8px;padding:14px;background:var(--bg-muted);" class="stack-sm">
          <h4 style="font-size:0.96rem;">Trainer Feedback (Required)</h4>
          <div class="form-grid">
            <div class="field"><label>What the trainee did well *</label><textarea name="what_went_well" required>${S.esc(ea?.feedback?.what_went_well || "")}</textarea></div>
            <div class="field"><label>What needs improvement *</label><textarea name="needs_improvement" required>${S.esc(ea?.feedback?.needs_improvement || "")}</textarea></div>
            <div class="field"><label>Safety observations</label><textarea name="safety_observations">${S.esc(ea?.feedback?.safety_observations || "")}</textarea></div>
            <div class="field"><label>Mistakes or difficulties</label><textarea name="mistakes_difficulties">${S.esc(ea?.feedback?.mistakes_difficulties || "")}</textarea></div>
            <div class="field"><label>Recommended additional practice</label><input name="recommended_practice" type="text" value="${S.esc(ea?.feedback?.recommended_practice || "")}" /></div>
            <div class="field"><label>Next assessment recommendation</label><input name="next_assessment_recommendation" type="text" value="${S.esc(ea?.feedback?.next_assessment_recommendation || "")}" /></div>
          </div>
        </div>

        ${
          ea
            ? `<div class="field"><label>Audit Change Note (Why is this assessment being edited?)</label><input name="change_note" type="text" required placeholder="Reason for reassessment/correction" /></div>`
            : `<div class="field"><label>Attach Evidence Photo (Optional JPG/PNG)</label><input id="as-photo-file" type="file" accept="image/jpeg,image/png" /><input id="as-photo-caption" type="text" placeholder="Photo caption (avoid customer personal data)" style="margin-top:6px;" /></div>`
        }

        <div id="as-err" class="alert alert-danger hidden"></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${ea ? "Update Assessment" : "Save Competency Assessment"}</button>
        </div>
      </form>`,
      (body) => {
        const batchSel = body.querySelector("#as-batch");
        const traineeSel = body.querySelector("#as-trainee");
        const taskSel = body.querySelector("#as-task");
        const attemptSel = body.querySelector("#as-attempt");
        const critBox = body.querySelector("#as-criteria-list");
        const overallSel = body.querySelector("#as-overall");
        const ruleBox = body.querySelector("#as-rule-status");

        let currentCriteria = [];

        function evaluateRules() {
          const safetyFail = currentCriteria.some((c) => c.is_safety_critical && c.result !== "Pass");
          const mandatoryFail = currentCriteria.some((c) => (c.is_mandatory || c.is_safety_critical) && c.result !== "Pass");
          const compOpt = overallSel.querySelector('option[value="Competent"]');
          if (safetyFail) {
            compOpt.disabled = true;
            if (overallSel.value === "Competent") overallSel.value = "Reassessment required";
            ruleBox.className = "alert alert-danger";
            ruleBox.textContent = "Safety-Critical Failure: Trainee CANNOT be marked Competent. Reassessment required.";
          } else if (mandatoryFail) {
            compOpt.disabled = true;
            if (overallSel.value === "Competent") overallSel.value = "Needs practice";
            ruleBox.className = "alert alert-warning";
            ruleBox.textContent = "Mandatory criterion needs practice: Trainee CANNOT be marked Competent yet.";
          } else {
            compOpt.disabled = false;
            ruleBox.className = "alert alert-success";
            ruleBox.textContent = "All mandatory and safety-critical criteria Pass. Eligible for Competent status once trainer & feedback are saved.";
          }
        }

        function renderChecklist() {
          const attId = Number(attemptSel.value);
          const att = attempts.find((a) => a.id === attId);
          if (ea) {
            currentCriteria = ea.criteria_results.map((c) => ({
              criterion_pk: c.criterion_pk,
              criterion_text: c.criterion_text,
              is_safety_critical: Boolean(c.is_safety_critical),
              is_mandatory: Boolean(c.is_mandatory),
              result: c.result,
              notes: c.notes || "",
            }));
          } else if (att) {
            const tk = tasks.find((t) => t.id === att.task_pk);
            currentCriteria = (tk?.criteria || []).map((c) => ({
              criterion_pk: c.id,
              criterion_text: c.criterion_text,
              is_safety_critical: Boolean(c.is_safety_critical),
              is_mandatory: Boolean(c.is_mandatory),
              result: "Pass",
              notes: "",
            }));
          } else {
            currentCriteria = [];
          }

          if (!currentCriteria.length) {
            critBox.innerHTML = '<p style="color:var(--text-muted)">Select a practice attempt to load its task checklist.</p>';
            evaluateRules();
            return;
          }

          critBox.innerHTML = currentCriteria
            .map((c, idx) => {
              const optionalAllowed = !c.is_safety_critical && !c.is_mandatory;
              return `
              <div class="criterion-row ${c.is_safety_critical ? "safety-crit" : ""}" data-crit-idx="${idx}">
                <div class="row-wrap" style="justify-content:space-between;">
                  <div>
                    <strong>${S.esc(c.criterion_text)}</strong>
                    <div style="margin-top:3px;">
                      ${c.is_safety_critical ? '<span class="badge badge-danger">Safety-Critical</span>' : c.is_mandatory ? '<span class="badge badge-info">Mandatory</span>' : '<span class="badge badge-neutral">Optional</span>'}
                    </div>
                  </div>
                  <div class="seg-group">
                    <button type="button" class="seg-btn ${c.result === "Pass" ? "active-pass" : ""}" data-val="Pass">Pass</button>
                    <button type="button" class="seg-btn ${c.result === "Needs practice" ? "active-practice" : ""}" data-val="Needs practice">Needs practice</button>
                    ${optionalAllowed ? `<button type="button" class="seg-btn ${c.result === "Not applicable" ? "active-na" : ""}" data-val="Not applicable">N/A</button>` : ""}
                  </div>
                </div>
              </div>`;
            })
            .join("");

          critBox.querySelectorAll(".criterion-row").forEach((row) => {
            const idx = Number(row.dataset.critIdx);
            row.querySelectorAll(".seg-btn").forEach((btn) => {
              btn.addEventListener("click", () => {
                currentCriteria[idx].result = btn.dataset.val;
                row.querySelectorAll(".seg-btn").forEach((b) => {
                  b.classList.remove("active-pass", "active-practice", "active-na");
                });
                if (btn.dataset.val === "Pass") btn.classList.add("active-pass");
                else if (btn.dataset.val === "Needs practice") btn.classList.add("active-practice");
                else btn.classList.add("active-na");
                evaluateRules();
              });
            });
          });
          evaluateRules();
        }

        function refreshAttempts() {
          const bId = Number(batchSel.value || 0);
          const trId = Number(traineeSel.value || 0);
          const tkId = Number(taskSel.value || 0);
          const filtered = attempts.filter((a) => {
            if (bId && a.batch_pk !== bId) return false;
            if (trId && a.trainee_pk !== trId) return false;
            if (tkId && a.task_pk !== tkId) return false;
            return true;
          });
          attemptSel.innerHTML = filtered.length
            ? filtered
                .map(
                  (a) => `<option value="${a.id}" ${initialAttempt?.id === a.id ? "selected" : ""}>${S.esc(a.attempt_id)} · ${S.esc(a.trainee_name)} · ${S.esc(a.task_title)} (#${a.attempt_number}) [${S.esc(a.assessment_status)}]</option>`
                )
                .join("")
            : '<option value="">-- No matching practice attempts --</option>';
          renderChecklist();
        }

        batchSel.addEventListener("change", refreshAttempts);
        traineeSel.addEventListener("change", refreshAttempts);
        taskSel.addEventListener("change", refreshAttempts);
        attemptSel.addEventListener("change", renderChecklist);
        refreshAttempts();

        body.querySelector("#assess-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = body.querySelector("#as-err");
          errEl.classList.add("hidden");
          const fd = new FormData(e.target);
          const attId = ea ? ea.attempt_pk : Number(attemptSel.value);
          const payload = {
            attempt_pk: attId,
            trainer_pk: Number(fd.get("trainer_pk")),
            assessment_date: fd.get("assessment_date"),
            overall_result: fd.get("overall_result"),
            recommended_next_action: fd.get("recommended_next_action"),
            change_note: fd.get("change_note") || "",
            criteria_results: currentCriteria,
            feedback: {
              what_went_well: fd.get("what_went_well"),
              needs_improvement: fd.get("needs_improvement"),
              safety_observations: fd.get("safety_observations"),
              mistakes_difficulties: fd.get("mistakes_difficulties"),
              recommended_practice: fd.get("recommended_practice"),
              next_assessment_recommendation: fd.get("next_assessment_recommendation"),
            },
          };
          try {
            const res = ea
              ? await S.api(`/api/assessments/${ea.id}`, { method: "PUT", body: payload })
              : await S.api("/api/assessments", { method: "POST", body: payload });

            const photoInput = body.querySelector("#as-photo-file");
            if (!ea && photoInput && photoInput.files[0]) {
              const pfd = new FormData();
              pfd.append("photo", photoInput.files[0]);
              pfd.append("trainee_pk", String(res.assessment.trainee_pk));
              pfd.append("attempt_pk", String(res.assessment.attempt_pk));
              pfd.append("assessment_pk", String(res.assessment.id));
              pfd.append("task_pk", String(res.assessment.task_pk));
              pfd.append("caption", body.querySelector("#as-photo-caption").value || "Assessment evidence");
              pfd.append("upload_date", fd.get("assessment_date"));
              await S.api("/api/photos", { method: "POST", body: pfd });
            }

            S.toast(ea ? "Assessment updated with audit log." : "Assessment & trainer feedback saved.", "success");
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      },
      true
    );
  };

  pages.assessments = async function (root) {
    root.innerHTML = S.renderLoading("Loading practical assessments...");
    let resFilter = S.state.assessFilter || "";
    const [{ assessments }, { attempts }] = await Promise.all([
      S.api(`/api/assessments${resFilter ? `?result=${encodeURIComponent(resFilter)}` : ""}`),
      S.api("/api/attempts"),
    ]);
    const pending = attempts.filter((a) => a.assessment_status === "Not assessed" || a.assessment_status === "Reassessment required");

    root.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="filters-row">
            <div class="field">
              <label>Filter by Competency Status</label>
              <select id="as-filter-res">
                <option value="">All Outcomes</option>
                ${["Competent", "Needs practice", "Reassessment required", "Not assessed"]
                  .map((r) => `<option value="${r}" ${resFilter === r ? "selected" : ""}>${r}</option>`)
                  .join("")}
              </select>
            </div>
          </div>
          <button id="new-assessment-btn" class="btn btn-primary">+ Conduct Assessment</button>
        </div>
      </div>

      ${
        pending.length
          ? `<div class="card">
              <div class="card-header"><h3 class="card-title">Practice Attempts Ready for Assessment (${pending.length})</h3></div>
              <div class="table-wrap">
                <table>
                  <thead><tr><th>Attempt</th><th>Trainee</th><th>Task</th><th>Date</th><th>Current Status</th><th>Action</th></tr></thead>
                  <tbody>
                    ${pending
                      .map(
                        (p) => `
                      <tr>
                        <td><strong>${S.esc(p.attempt_id)}</strong> (#${p.attempt_number})</td>
                        <td>${S.esc(p.trainee_name)} ${S.demoBadge(p.is_demo)}</td>
                        <td>${S.esc(p.task_id)} ${S.esc(p.task_title)}</td>
                        <td>${S.esc(p.attempt_date)}</td>
                        <td>${S.statusBadge(p.assessment_status)}</td>
                        <td><button class="btn btn-primary btn-sm" onclick="SparkL.openAssessmentModal(${p.id})">Assess Now</button></td>
                      </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </div>`
          : ""
      }

      <div class="card">
        <div class="card-header"><h3 class="card-title">Completed Assessment Records (${assessments.length})</h3></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Assessment ID</th><th>Date</th><th>Trainee</th><th>Task</th><th>Trainer</th><th>Safety</th><th>Result</th><th>Actions</th></tr></thead>
            <tbody>
              ${
                assessments.length
                  ? assessments
                      .map(
                        (a) => `
                      <tr>
                        <td><strong>${S.esc(a.assessment_id)}</strong> ${S.demoBadge(a.is_demo)}<br><small>Attempt #${a.attempt_number}</small></td>
                        <td>${S.esc(a.assessment_date)}</td>
                        <td><a href="#" onclick="SparkL.openTraineeProfile(${a.trainee_pk}, 'assessments');return false;">${S.esc(a.trainee_name)}</a></td>
                        <td>${S.esc(a.task_id)} ${S.esc(a.task_title)}</td>
                        <td>${S.esc(a.trainer_name)}</td>
                        <td><span class="badge ${a.safety_passed ? "badge-success" : "badge-danger"}">${a.safety_passed ? "Pass" : "Fail"}</span></td>
                        <td>${S.statusBadge(a.overall_result)}</td>
                        <td><button class="btn btn-secondary btn-sm" data-edit-assess="${a.id}">Review / Edit</button></td>
                      </tr>`
                      )
                      .join("")
                  : '<tr><td colspan="8" style="color:var(--text-muted)">No assessments found.</td></tr>'
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    root.querySelector("#as-filter-res").addEventListener("change", (e) => {
      S.state.assessFilter = e.target.value;
      S.renderCurrentPage();
    });
    root.querySelector("#new-assessment-btn").addEventListener("click", () => S.openAssessmentModal(S.state.presetAttemptId || null));
    root.querySelectorAll("[data-edit-assess]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const a = assessments.find((x) => x.id === Number(btn.dataset.editAssess));
        S.openAssessmentModal(a.attempt_pk, a);
      });
    });

    if (S.state.presetAttemptId) {
      const pid = S.state.presetAttemptId;
      S.state.presetAttemptId = null;
      S.openAssessmentModal(pid);
    }
  };

  // =========================================================================
  // 9. EVIDENCE GALLERY & CAMERA PHOTO CAPTURE
  // =========================================================================
  S.openPhotoUploadModal = async function (presetTraineeId = null, presetAttemptId = null, presetTaskId = null) {
    const [{ trainees }, { attempts }] = await Promise.all([
      S.api("/api/trainees"),
      S.api("/api/attempts"),
    ]);

    S.openModal(
      "Upload or Capture Photo Evidence",
      `
      <div class="alert alert-info">
        <strong>Privacy &amp; File Rules:</strong> Upload JPG, JPEG, or PNG images (max 5 MB). Avoid capturing unnecessary personal data or identifiable customer details (such as number plates or personal documents).
      </div>
      <form id="photo-upload-form" class="stack-md">
        <div class="form-grid">
          <div class="field">
            <label>Trainee *</label>
            <select id="pu-trainee" name="trainee_pk" required>
              <option value="">-- Select Trainee --</option>
              ${trainees.map((t) => `<option value="${t.id}" ${Number(presetTraineeId) === t.id ? "selected" : ""}>${S.esc(t.trainee_id)} · ${S.esc(t.full_name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Practical Task Attempt (Optional)</label>
            <select id="pu-attempt" name="attempt_pk">
              <option value="">-- General / No specific attempt --</option>
              ${attempts.map((a) => `<option value="${a.id}" data-trainee="${a.trainee_pk}" data-task="${a.task_pk}" ${Number(presetAttemptId) === a.id ? "selected" : ""}>${S.esc(a.attempt_id)} · ${S.esc(a.trainee_name)} · ${S.esc(a.task_title)} (#${a.attempt_number})</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Upload Date *</label>
            <input name="upload_date" type="date" required value="${S.todayISO()}" />
          </div>
          <div class="field">
            <label>Caption / Description *</label>
            <input name="caption" type="text" required placeholder="e.g. Verified tyre pressure gauge reading" />
          </div>
        </div>

        <div class="grid grid-2">
          <div class="field">
            <label>Choose Image File (or Mobile Camera)</label>
            <input id="pu-file" type="file" accept="image/jpeg,image/png" capture="environment" />
          </div>
          <div class="field">
            <label>Live Camera Capture (if supported)</label>
            <div class="row-wrap">
              <button type="button" id="start-cam-btn" class="btn btn-secondary btn-sm">Open Camera</button>
              <button type="button" id="snap-cam-btn" class="btn btn-primary btn-sm hidden">Capture Frame</button>
              <button type="button" id="stop-cam-btn" class="btn btn-secondary btn-sm hidden">Stop Camera</button>
            </div>
          </div>
        </div>

        <video id="cam-video" autoplay playsinline class="hidden" style="width:100%;max-height:260px;border-radius:8px;background:#000;"></video>
        <canvas id="cam-canvas" class="hidden"></canvas>
        <div id="pu-preview-wrap" class="hidden">
          <strong>Preview before saving:</strong>
          <img id="pu-preview" alt="Photo preview" style="max-height:240px;max-width:100%;border-radius:8px;border:1px solid var(--border);display:block;margin-top:6px;" />
        </div>

        <div id="pu-err" class="alert alert-danger hidden"></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Photo Evidence</button>
        </div>
      </form>`,
      (body) => {
        let capturedBlob = null;
        let mediaStream = null;
        const fileInp = body.querySelector("#pu-file");
        const previewWrap = body.querySelector("#pu-preview-wrap");
        const previewImg = body.querySelector("#pu-preview");
        const videoEl = body.querySelector("#cam-video");
        const canvasEl = body.querySelector("#cam-canvas");
        const startCam = body.querySelector("#start-cam-btn");
        const snapCam = body.querySelector("#snap-cam-btn");
        const stopCam = body.querySelector("#stop-cam-btn");
        const errEl = body.querySelector("#pu-err");

        function stopCameraStream() {
          if (mediaStream) {
            mediaStream.getTracks().forEach((t) => t.stop());
            mediaStream = null;
          }
          videoEl.classList.add("hidden");
          snapCam.classList.add("hidden");
          stopCam.classList.add("hidden");
        }

        const origClose = S.closeModal;
        document.getElementById("modal-close").addEventListener("click", stopCameraStream, { once: true });

        fileInp.addEventListener("change", () => {
          errEl.classList.add("hidden");
          capturedBlob = null;
          const file = fileInp.files[0];
          if (!file) {
            previewWrap.classList.add("hidden");
            return;
          }
          if (!["image/jpeg", "image/png"].includes(file.type)) {
            errEl.textContent = "Only JPG, JPEG, and PNG images are allowed.";
            errEl.classList.remove("hidden");
            fileInp.value = "";
            return;
          }
          if (file.size > 5 * 1024 * 1024) {
            errEl.textContent = "File size must be 5 MB or less.";
            errEl.classList.remove("hidden");
            fileInp.value = "";
            return;
          }
          const reader = new FileReader();
          reader.onload = () => {
            previewImg.src = reader.result;
            previewWrap.classList.remove("hidden");
          };
          reader.readAsDataURL(file);
        });

        startCam.addEventListener("click", async () => {
          errEl.classList.add("hidden");
          if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            errEl.textContent = "Live camera API is not available in this browser. Use the file picker instead.";
            errEl.classList.remove("hidden");
            return;
          }
          try {
            mediaStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
            videoEl.srcObject = mediaStream;
            videoEl.classList.remove("hidden");
            snapCam.classList.remove("hidden");
            stopCam.classList.remove("hidden");
          } catch (err) {
            errEl.textContent = "Camera access denied or unavailable: " + err.message;
            errEl.classList.remove("hidden");
          }
        });

        snapCam.addEventListener("click", () => {
          canvasEl.width = videoEl.videoWidth || 640;
          canvasEl.height = videoEl.videoHeight || 480;
          canvasEl.getContext("2d").drawImage(videoEl, 0, 0, canvasEl.width, canvasEl.height);
          canvasEl.toBlob(
            (blob) => {
              capturedBlob = blob;
              previewImg.src = canvasEl.toDataURL("image/jpeg", 0.9);
              previewWrap.classList.remove("hidden");
              stopCameraStream();
            },
            "image/jpeg",
            0.9
          );
        });

        stopCam.addEventListener("click", stopCameraStream);

        body.querySelector("#photo-upload-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          errEl.classList.add("hidden");
          const fd = new FormData(e.target);
          const file = fileInp.files[0];
          if (!file && !capturedBlob) {
            errEl.textContent = "Please select an image file or capture a photo first.";
            errEl.classList.remove("hidden");
            return;
          }
          const uploadFd = new FormData();
          uploadFd.append("trainee_pk", fd.get("trainee_pk"));
          if (fd.get("attempt_pk")) uploadFd.append("attempt_pk", fd.get("attempt_pk"));
          if (presetTaskId) uploadFd.append("task_pk", String(presetTaskId));
          uploadFd.append("upload_date", fd.get("upload_date"));
          uploadFd.append("caption", fd.get("caption"));
          if (capturedBlob) {
            uploadFd.append("photo", capturedBlob, "camera_capture.jpg");
          } else {
            uploadFd.append("photo", file);
          }
          try {
            await S.api("/api/photos", { method: "POST", body: uploadFd });
            stopCameraStream();
            S.toast("Photo evidence saved persistently.", "success");
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      },
      true
    );
  };

  S.openPhotoViewer = async function (photoId) {
    const { photos } = await S.api("/api/photos");
    const p = photos.find((x) => x.id === photoId);
    if (!p) return;

    S.openModal(
      `Photo Evidence: ${p.photo_id}`,
      `
      <div class="stack-md">
        <div style="text-align:center;background:#0f172a;border-radius:8px;padding:10px;">
          <img src="/api/photos/${p.id}/file" alt="${S.esc(p.caption)}" style="max-width:100%;max-height:440px;border-radius:6px;" />
        </div>
        <div class="grid grid-2" style="font-size:0.9rem;">
          <div><strong>Trainee:</strong> <a href="#" onclick="SparkL.closeModal();SparkL.openTraineeProfile(${p.trainee_pk});return false;">${S.esc(p.trainee_name)} (${S.esc(p.trainee_id)})</a></div>
          <div><strong>Batch:</strong> ${S.esc(p.batch_name)}</div>
          <div><strong>Practical Task:</strong> ${S.esc(p.task_title || "General")}</div>
          <div><strong>Attempt #:</strong> ${p.attempt_number ? `#${p.attempt_number} (${S.esc(p.attempt_id)})` : "-"}</div>
          <div><strong>Assessment Status:</strong> ${p.assessment_status ? S.statusBadge(p.assessment_status) : "Not linked"}</div>
          <div><strong>Upload Date:</strong> ${S.esc(p.upload_date)} ${S.demoBadge(p.is_demo)}</div>
        </div>
        <div class="field">
          <label>Caption / Description</label>
          <div class="row-wrap">
            <input id="pv-caption" type="text" value="${S.esc(p.caption || "")}" style="flex:1;" />
            <button id="pv-save-cap" class="btn btn-primary btn-sm" type="button">Update Caption</button>
            <button id="pv-del" class="btn btn-danger btn-sm" type="button">Delete Photo</button>
          </div>
        </div>
      </div>`,
      (body) => {
        body.querySelector("#pv-save-cap").addEventListener("click", async () => {
          await S.api(`/api/photos/${p.id}`, {
            method: "PUT",
            body: { caption: body.querySelector("#pv-caption").value },
          });
          S.toast("Caption updated.", "success");
          S.renderCurrentPage();
        });
        body.querySelector("#pv-del").addEventListener("click", async () => {
          if (!confirm("Delete this evidence photo permanently?")) return;
          await S.api(`/api/photos/${p.id}`, { method: "DELETE" });
          S.toast("Photo deleted.", "success");
          S.closeModal();
          S.renderCurrentPage();
        });
      },
      true
    );
  };

  pages.gallery = async function (root) {
    root.innerHTML = S.renderLoading("Loading evidence gallery...");
    const [{ batches }, { trainees }, { tasks }, initPhotos] = await Promise.all([
      S.api("/api/batches"),
      S.api("/api/trainees"),
      S.api("/api/tasks"),
      S.api("/api/photos"),
    ]);

    let filters = { batch_pk: "", trainee_pk: "", task_pk: "", date_from: "", search: "" };

    function renderGrid(photos) {
      const box = root.querySelector("#gallery-grid-box");
      if (!photos.length) {
        box.innerHTML = '<div class="empty-state">No evidence photographs match your filters.</div>';
        return;
      }
      box.innerHTML = `<div class="photo-grid">
        ${photos
          .map(
            (p) => `
          <div class="photo-card" onclick="SparkL.openPhotoViewer(${p.id})">
            <img class="photo-thumb" src="/api/photos/${p.id}/file" alt="${S.esc(p.caption || p.original_filename)}" />
            <div class="photo-body">
              <div class="row-wrap" style="justify-content:space-between;">
                <strong>${S.esc(p.trainee_name)}</strong>
                ${S.demoBadge(p.is_demo)}
              </div>
              <div style="font-size:0.82rem;color:var(--text-muted);">${S.esc(p.batch_name)}</div>
              <div style="font-size:0.84rem;font-weight:600;">${S.esc(p.task_title || "General Evidence")} ${p.attempt_number ? `(#${p.attempt_number})` : ""}</div>
              <div style="font-size:0.82rem;color:var(--text-secondary);">${S.esc(p.caption || p.original_filename)}</div>
              <div class="row-wrap" style="justify-content:space-between;margin-top:4px;">
                <small style="color:var(--text-muted);">${S.esc(p.upload_date)}</small>
                ${p.assessment_status ? S.statusBadge(p.assessment_status) : ""}
              </div>
            </div>
          </div>`
          )
          .join("")}
      </div>`;
    }

    async function reload() {
      const qs = new URLSearchParams(Object.fromEntries(Object.entries(filters).filter(([, v]) => v))).toString();
      const res = await S.api(`/api/photos${qs ? `?${qs}` : ""}`);
      renderGrid(res.photos);
    }

    root.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="filters-row">
            <div class="field"><label>Search Caption / Trainee</label><input id="gal-search" type="text" placeholder="Search..." /></div>
            <div class="field">
              <label>Batch</label>
              <select id="gal-batch"><option value="">All Batches</option>${batches.map((b) => `<option value="${b.id}">${S.esc(b.batch_name)}</option>`).join("")}</select>
            </div>
            <div class="field">
              <label>Trainee</label>
              <select id="gal-trainee"><option value="">All Trainees</option>${trainees.map((t) => `<option value="${t.id}">${S.esc(t.full_name)}</option>`).join("")}</select>
            </div>
            <div class="field">
              <label>Practical Task</label>
              <select id="gal-task"><option value="">All Tasks</option>${tasks.map((tk) => `<option value="${tk.id}">${S.esc(tk.title)}</option>`).join("")}</select>
            </div>
            <div class="field"><label>From Date</label><input id="gal-date" type="date" /></div>
          </div>
          <button id="gal-upload-btn" class="btn btn-primary">+ Upload / Capture Photo</button>
        </div>
      </div>
      <div id="gallery-grid-box"></div>
    `;

    renderGrid(initPhotos.photos);
    root.querySelector("#gal-upload-btn").addEventListener("click", () => S.openPhotoUploadModal());
    root.querySelector("#gal-search").addEventListener("input", (e) => { filters.search = e.target.value; reload(); });
    root.querySelector("#gal-batch").addEventListener("change", (e) => { filters.batch_pk = e.target.value; reload(); });
    root.querySelector("#gal-trainee").addEventListener("change", (e) => { filters.trainee_pk = e.target.value; reload(); });
    root.querySelector("#gal-task").addEventListener("change", (e) => { filters.task_pk = e.target.value; reload(); });
    root.querySelector("#gal-date").addEventListener("change", (e) => { filters.date_from = e.target.value; reload(); });
  };

  // =========================================================================
  // 10. REPORTS (ALL 10 REPORTS + PDF & CSV)
  // =========================================================================
  pages.reports = async function (root) {
    root.innerHTML = S.renderLoading("Loading reports center...");
    const [{ batches }, { trainees }, { modules }] = await Promise.all([
      S.api("/api/batches"),
      S.api("/api/trainees"),
      S.api("/api/modules"),
    ]);

    const reportTypes = [
      ["individual_trainee", "1. Individual Trainee Progress Report"],
      ["daily_attendance", "2. Daily Attendance Register"],
      ["batch_attendance", "3. Batch Attendance Summary"],
      ["training_hours", "4. Training-Hours Report"],
      ["learning_completion", "5. Learning Completion Report"],
      ["quiz_performance", "6. Quiz Performance Report"],
      ["practical_tasks", "7. Practical Task Completion Report"],
      ["competency_assessment", "8. Competency Assessment Report"],
      ["trainer_feedback", "9. Trainer Feedback Report"],
      ["batch_summary", "10. Batch Summary Report"],
    ];

    root.innerHTML = `
      <div class="card stack-md">
        <div class="form-grid">
          <div class="field" style="grid-column: span 2;">
            <label>Select Report Type</label>
            <select id="rep-type">
              ${reportTypes.map(([k, lbl]) => `<option value="${k}">${lbl}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Batch Filter</label>
            <select id="rep-batch"><option value="">All Batches</option>${batches.map((b) => `<option value="${b.id}">${S.esc(b.batch_name)}</option>`).join("")}</select>
          </div>
          <div class="field">
            <label>Trainee Filter</label>
            <select id="rep-trainee"><option value="">All / Auto-first</option>${trainees.map((t) => `<option value="${t.id}">${S.esc(t.trainee_id)} · ${S.esc(t.full_name)}</option>`).join("")}</select>
          </div>
          <div class="field">
            <label>Module Filter</label>
            <select id="rep-module"><option value="">All Modules</option>${modules.map((m) => `<option value="${m.id}">${S.esc(m.module_code)} · ${S.esc(m.title)}</option>`).join("")}</select>
          </div>
          <div class="field"><label>Date From</label><input id="rep-from" type="date" /></div>
          <div class="field"><label>Date To</label><input id="rep-to" type="date" /></div>
        </div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button id="rep-preview-btn" class="btn btn-primary">Generate Preview</button>
          <a id="rep-csv-btn" class="btn btn-secondary" href="#" target="_blank">Download CSV (Excel)</a>
          <a id="rep-pdf-btn" class="btn btn-success" href="#" target="_blank">Download PDF</a>
        </div>
      </div>

      <div id="rep-output" class="card"></div>
    `;

    function buildQuery(format) {
      const qs = new URLSearchParams({
        type: root.querySelector("#rep-type").value,
        batch_pk: root.querySelector("#rep-batch").value,
        trainee_pk: root.querySelector("#rep-trainee").value,
        module_pk: root.querySelector("#rep-module").value,
        date_from: root.querySelector("#rep-from").value,
        date_to: root.querySelector("#rep-to").value,
        format,
      });
      return `/api/reports?${qs.toString()}`;
    }

    async function runPreview() {
      root.querySelector("#rep-csv-btn").href = buildQuery("csv");
      root.querySelector("#rep-pdf-btn").href = buildQuery("pdf");
      const out = root.querySelector("#rep-output");
      out.innerHTML = "<p style='color:var(--text-muted)'>Generating report...</p>";
      try {
        const rep = await S.api(buildQuery("json"));
        out.innerHTML = `
          <div class="card-header">
            <div>
              <h3 class="card-title">${S.esc(rep.title)}</h3>
              <p style="font-size:0.84rem;color:var(--text-muted);">${S.esc(rep.subtitle)} · ${rep.rows.length} row(s)</p>
            </div>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr>${rep.headers.map((h) => `<th>${S.esc(h)}</th>`).join("")}</tr></thead>
              <tbody>
                ${
                  rep.rows.length
                    ? rep.rows.map((r) => `<tr>${r.map((c) => `<td>${S.esc(c)}</td>`).join("")}</tr>`).join("")
                    : `<tr><td colspan="${rep.headers.length}" style="color:var(--text-muted)">No matching records for selected filters.</td></tr>`
                }
              </tbody>
            </table>
          </div>
        `;
      } catch (err) {
        out.innerHTML = `<div class="alert alert-danger">${S.esc(err.message)}</div>`;
      }
    }

    root.querySelector("#rep-preview-btn").addEventListener("click", runPreview);
    ["#rep-type", "#rep-batch", "#rep-trainee", "#rep-module", "#rep-from", "#rep-to"].forEach((sel) => {
      root.querySelector(sel).addEventListener("change", runPreview);
    });
    await runPreview();
  };

  // =========================================================================
  // 11. SETTINGS & DEMO DATA CONTROLS
  // =========================================================================
  pages.settings = async function (root) {
    root.innerHTML = S.renderLoading("Loading settings...");
    const data = await S.api("/api/settings");
    S.setDemoPill(data.has_demo_data);
    const rc = data.record_counts;

    root.innerHTML = `
      <div class="grid grid-2">
        <div class="card stack-md">
          <h3 class="card-title">Workshop &amp; Platform Settings</h3>
          <form id="settings-general-form" class="stack-md">
            <div class="field">
              <label>Training Centre Name</label>
              <input name="centre_name" type="text" value="${S.esc(data.settings.centre_name || "")}" />
            </div>
            <div class="field">
              <label>Default Daily Session Hours</label>
              <input name="default_daily_hours" type="number" step="0.5" min="1" max="12" value="${S.esc(data.settings.default_daily_hours || "6.0")}" />
            </div>
            <button type="submit" class="btn btn-primary">Save Settings</button>
          </form>
        </div>

        <div class="card stack-md">
          <h3 class="card-title">Administrator Security</h3>
          <p style="font-size:0.86rem;color:var(--text-secondary);">Signed in as <strong>${S.esc(data.admin.full_name)}</strong> (${S.esc(data.admin.email)})</p>
          <form id="settings-pw-form" class="stack-sm">
            <div class="field"><label>Administrator Display Name</label><input name="full_name" type="text" value="${S.esc(data.admin.full_name)}" /></div>
            <div class="field"><label>Current Password *</label><input name="current_password" type="password" required /></div>
            <div class="field"><label>New Password * (min 8 chars)</label><input name="new_password" type="password" minlength="8" required /></div>
            <div id="pw-err" class="alert alert-danger hidden"></div>
            <button type="submit" class="btn btn-secondary">Update Password</button>
          </form>
        </div>
      </div>

      <div class="card stack-md">
        <div class="card-header">
          <div>
            <h3 class="card-title">Demonstration Data Management</h3>
            <p style="font-size:0.85rem;color:var(--text-secondary);">Fictional Demo Data is strictly separated (<code>is_demo = 1</code>) from your real workshop records (<code>is_demo = 0</code>).</p>
          </div>
          ${data.has_demo_data ? '<span class="badge badge-demo">Demo Data Present</span>' : '<span class="badge badge-success">Demo Data Cleared</span>'}
        </div>
        <div class="grid grid-3">
          <div class="stat-card"><div class="stat-label">Trainees</div><div class="stat-value">${rc.real_trainees} Real</div><div class="stat-sub">${rc.demo_trainees} Demo Data</div></div>
          <div class="stat-card"><div class="stat-label">Batches</div><div class="stat-value">${rc.real_batches} Real</div><div class="stat-sub">${rc.demo_batches} Demo Data</div></div>
          <div class="stat-card"><div class="stat-label">Assessments</div><div class="stat-value">${rc.real_assessments} Real</div><div class="stat-sub">${rc.demo_assessments} Demo Data</div></div>
        </div>
        <div class="row-wrap">
          <button id="clear-demo-btn" class="btn btn-danger">Clear Demo Data (Keep Real Records)</button>
          <button id="reset-demo-btn" class="btn btn-secondary">Reset / Restore Demo Data</button>
          <a class="btn btn-primary" href="/api/settings/backup" target="_blank">Download JSON Backup</a>
        </div>
      </div>

      <div class="card stack-sm">
        <h3 class="card-title">Programme Scope &amp; Safety Principles</h3>
        <ul style="margin:0;padding-left:20px;font-size:0.9rem;color:var(--text-secondary);display:flex;flex-direction:column;gap:6px;">
          <li>SparkL supports workshop-based training for ITI and Polytechnic trainees; it never replaces physical tools, vehicles, trainers, or supervised practical work.</li>
          <li>The 60-hour curriculum is a proposed starting framework and does not independently certify mechanics or imply manufacturer approval.</li>
          <li>High-voltage EV inspection and electrical servicing require trainer supervision, insulated PPE, and specialist authorisation.</li>
          <li>Attendance hours and quiz scores are tracked separately and never automatically award practical task competency.</li>
        </ul>
      </div>
    `;

    root.querySelector("#settings-general-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const payload = Object.fromEntries(new FormData(e.target).entries());
        await S.api("/api/settings", { method: "PUT", body: payload });
        S.toast("Workshop settings saved.", "success");
      } catch (err) {
        S.toast(err.message, "error");
      }
    });

    root.querySelector("#settings-pw-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = root.querySelector("#pw-err");
      errEl.classList.add("hidden");
      const payload = Object.fromEntries(new FormData(e.target).entries());
      try {
        await S.api("/api/settings/password", { method: "POST", body: payload });
        S.toast("Administrator credentials updated.", "success");
        e.target.reset();
      } catch (err) {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    });

    root.querySelector("#clear-demo-btn").addEventListener("click", async () => {
      if (!confirm("Remove all fictional Demo Data? Your real records will NOT be deleted.")) return;
      await S.api("/api/settings/demo/clear", { method: "POST" });
      S.toast("Demo data cleared; real records preserved.", "success");
      S.renderCurrentPage();
    });

    root.querySelector("#reset-demo-btn").addEventListener("click", async () => {
      if (!confirm("Reset fictional Demo Data to initial sample records? Your real records will remain untouched.")) return;
      await S.api("/api/settings/demo/reset", { method: "POST" });
      S.toast("Demo data reset cleanly.", "success");
      S.renderCurrentPage();
    });
  };
})(window.SparkL);
