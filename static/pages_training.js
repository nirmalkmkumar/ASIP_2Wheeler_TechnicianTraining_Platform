(function (S) {
  const pages = (S.pages = S.pages || {});

  // =========================================================================
  // 5. ATTENDANCE
  // =========================================================================
  pages.attendance = async function (root) {
    root.innerHTML = S.renderLoading("Loading attendance register...");
    const { batches } = await S.api("/api/batches");
    const defaultBatch = batches.find((b) => b.status === "Active")?.id || batches[0]?.id || "";
    let selectedBatch = S.state.attBatch || defaultBatch;
    let selectedDate = S.state.attDate || S.todayISO();

    const defaultHoursForStatus = {
      Present: 6.0,
      Late: 5.5,
      "Half-day": 3.0,
      Absent: 0.0,
      Excused: 0.0,
    };

    async function loadSheet() {
      if (!selectedBatch) {
        root.innerHTML = `<div class="empty-state">Create a training batch first to record daily attendance.</div>`;
        return;
      }
      S.state.attBatch = selectedBatch;
      S.state.attDate = selectedDate;
      const sheet = await S.api(`/api/attendance?batch_pk=${selectedBatch}&date=${encodeURIComponent(selectedDate)}`);
      const sum = sheet.batch_summary || {};

      root.innerHTML = `
        <div class="card">
          <div class="toolbar">
            <div class="filters-row">
              <div class="field" style="min-width:240px;">
                <label>Select Batch</label>
                <select id="att-batch">
                  ${batches.map((b) => `<option value="${b.id}" ${Number(selectedBatch) === b.id ? "selected" : ""}>${S.esc(b.batch_name)}</option>`).join("")}
                </select>
              </div>
              <div class="field">
                <label>Select Date</label>
                <div class="row-wrap" style="gap:6px;">
                  <button id="att-prev-day" class="btn btn-secondary btn-sm" type="button" title="Previous Day">←</button>
                  <input id="att-date" type="date" value="${S.esc(selectedDate)}" style="width:auto;" />
                  <button id="att-next-day" class="btn btn-secondary btn-sm" type="button" title="Next Day">→</button>
                  <button id="att-today" class="btn btn-secondary btn-sm" type="button">Today</button>
                </div>
              </div>
            </div>
            <div class="row-wrap">
              <a class="btn btn-secondary btn-sm" href="/api/reports?type=daily_attendance&batch_pk=${selectedBatch}&date_from=${encodeURIComponent(selectedDate)}&date_to=${encodeURIComponent(selectedDate)}&format=csv" target="_blank">Export CSV</a>
              <button id="mark-all-present" class="btn btn-secondary btn-sm" type="button">Mark All Present (6h)</button>
              <button id="save-att-btn" class="btn btn-primary" type="button">Save Attendance</button>
            </div>
          </div>
        </div>

        <div class="grid grid-4">
          <div class="stat-card success"><div class="stat-label">Batch Attendance %</div><div class="stat-value">${sum.attendance_percentage || 0}%</div><div class="stat-sub">${sum.total_days || 0} trainee-days logged</div></div>
          <div class="stat-card teal"><div class="stat-label">Total Training Hours</div><div class="stat-value">${sum.total_hours || 0}h</div><div class="stat-sub">Across all recorded dates</div></div>
          <div class="stat-card accent"><div class="stat-label">Present / Late</div><div class="stat-value">${(sum.present_days || 0) + (sum.late_days || 0)}</div><div class="stat-sub">${sum.half_days || 0} half-days</div></div>
          <div class="stat-card warning"><div class="stat-label">Absent / Excused</div><div class="stat-value">${(sum.absent_days || 0) + (sum.excused_days || 0)}</div><div class="stat-sub">Unique per trainee &amp; date</div></div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Daily Register — ${S.esc(sheet.batch?.batch_name || "")} (${S.esc(selectedDate)})</h3>
            <span style="font-size:0.83rem;color:var(--text-muted);">Double-counting is prevented; edits retain an audit trail.</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Trainee</th>
                  <th>Status</th>
                  <th style="width:120px;">Hours Attended</th>
                  <th>Remarks</th>
                  <th>Record Status</th>
                </tr>
              </thead>
              <tbody>
                ${
                  sheet.rows.length
                    ? sheet.rows
                        .map(
                          (r) => `
                        <tr data-att-trainee="${r.trainee_pk}">
                          <td><strong>${S.esc(r.full_name)}</strong> ${S.demoBadge(r.is_demo)}<br><small style="color:var(--text-muted)">${S.esc(r.trainee_id)} · ${S.esc(r.trainee_status)}</small></td>
                          <td>
                            <select class="att-status-sel">
                              ${["Present", "Absent", "Late", "Half-day", "Excused"]
                                .map((st) => `<option value="${st}" ${r.status === st ? "selected" : ""}>${st}</option>`)
                                .join("")}
                            </select>
                          </td>
                          <td><input class="att-hours-inp" type="number" step="0.5" min="0" max="24" value="${r.hours_attended}" /></td>
                          <td><input class="att-remarks-inp" type="text" value="${S.esc(r.remarks || "")}" placeholder="Optional remarks" /></td>
                          <td>${r.already_recorded ? '<span class="badge badge-info">Saved</span>' : '<span class="badge badge-neutral">New</span>'}</td>
                        </tr>`
                        )
                        .join("")
                    : '<tr><td colspan="5" style="color:var(--text-muted)">No trainees assigned to this batch yet.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Audit History for ${S.esc(selectedDate)}</h3>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Timestamp</th><th>Trainee</th><th>Action</th><th>Change</th><th>Changed By</th></tr></thead>
              <tbody>
                ${
                  sheet.audit_logs.length
                    ? sheet.audit_logs
                        .map(
                          (l) => `
                        <tr>
                          <td><small>${S.esc(l.changed_at)}</small></td>
                          <td>${S.esc(l.trainee_name)} (${S.esc(l.trainee_id)})</td>
                          <td><span class="badge badge-neutral">${S.esc(l.action)}</span></td>
                          <td>${l.previous_status ? `${S.esc(l.previous_status)} (${l.previous_hours}h) → ` : ""}${S.esc(l.new_status)} (${l.new_hours}h)</td>
                          <td>${S.esc(l.changed_by)}</td>
                        </tr>`
                        )
                        .join("")
                    : '<tr><td colspan="5" style="color:var(--text-muted)">No audit entries for this date yet.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>
      `;

      root.querySelector("#att-batch").addEventListener("change", (e) => {
        selectedBatch = e.target.value;
        loadSheet();
      });
      root.querySelector("#att-date").addEventListener("change", (e) => {
        selectedDate = e.target.value;
        loadSheet();
      });
      const shiftDate = (days) => {
        const dt = new Date(selectedDate + "T00:00:00");
        dt.setDate(dt.getDate() + days);
        selectedDate = dt.toISOString().slice(0, 10);
        loadSheet();
      };
      root.querySelector("#att-prev-day").addEventListener("click", () => shiftDate(-1));
      root.querySelector("#att-next-day").addEventListener("click", () => shiftDate(1));
      root.querySelector("#att-today").addEventListener("click", () => {
        selectedDate = S.todayISO();
        loadSheet();
      });
      root.querySelectorAll(".att-status-sel").forEach((sel) => {
        sel.addEventListener("change", (e) => {
          const tr = e.target.closest("tr");
          const hrsInp = tr.querySelector(".att-hours-inp");
          hrsInp.value = defaultHoursForStatus[e.target.value] ?? 0;
        });
      });
      root.querySelector("#mark-all-present").addEventListener("click", () => {
        root.querySelectorAll("tr[data-att-trainee]").forEach((tr) => {
          tr.querySelector(".att-status-sel").value = "Present";
          tr.querySelector(".att-hours-inp").value = "6";
        });
      });
      root.querySelector("#save-att-btn").addEventListener("click", async () => {
        const entries = [];
        root.querySelectorAll("tr[data-att-trainee]").forEach((tr) => {
          entries.push({
            trainee_pk: Number(tr.dataset.attTrainee),
            status: tr.querySelector(".att-status-sel").value,
            hours_attended: Number(tr.querySelector(".att-hours-inp").value || 0),
            remarks: tr.querySelector(".att-remarks-inp").value,
          });
        });
        try {
          await S.api("/api/attendance", {
            method: "POST",
            body: { batch_pk: Number(selectedBatch), attendance_date: selectedDate, entries },
          });
          S.toast("Attendance saved cleanly.", "success");
          loadSheet();
        } catch (err) {
          S.toast(err.message, "error");
        }
      });
    }

    await loadSheet();
  };

  // =========================================================================
  // 6. LEARNING MODULES & ONLINE QUIZ SYSTEM
  // =========================================================================
  S.openModuleModal = function (mod = null) {
    const m = mod || {};
    S.openModal(
      mod ? `Edit Module: ${mod.title}` : "Create Learning Module",
      `
      <form id="mod-form" class="form-grid">
        <div class="field">
          <label>Module Title *</label>
          <input name="title" type="text" required value="${S.esc(m.title || "")}" />
        </div>
        <div class="field">
          <label>Total Planned Hours *</label>
          <input name="planned_hours" type="number" step="0.5" min="0" required value="${S.esc(m.planned_hours ?? 6)}" />
        </div>
        <div class="field">
          <label>Learn Hours</label>
          <input name="learn_hours" type="number" step="0.5" min="0" value="${S.esc(m.learn_hours ?? 2)}" />
        </div>
        <div class="field">
          <label>Practise Hours</label>
          <input name="practise_hours" type="number" step="0.5" min="0" value="${S.esc(m.practise_hours ?? 3)}" />
        </div>
        <div class="field">
          <label>Prove Hours</label>
          <input name="prove_hours" type="number" step="0.5" min="0" value="${S.esc(m.prove_hours ?? 1)}" />
        </div>
        <div class="field full">
          <label>Description</label>
          <textarea name="description">${S.esc(m.description || "")}</textarea>
        </div>
        <div class="field full">
          <label>Learning Objectives</label>
          <textarea name="learning_objectives">${S.esc(m.learning_objectives || "")}</textarea>
        </div>
        <div class="field full">
          <label>Topics (comma-separated)</label>
          <input name="topics" type="text" value="${S.esc((m.topics || []).join(", "))}" placeholder="Topic 1, Topic 2..." />
        </div>
        <div class="field full">
          <label>Safety Notes</label>
          <textarea name="safety_notes">${S.esc(m.safety_notes || "")}</textarea>
        </div>
        <div class="field full">
          <label>Safety Restrictions / Boundaries</label>
          <textarea name="safety_restrictions">${S.esc(m.safety_restrictions || "")}</textarea>
        </div>
        <div id="mod-err" class="alert alert-danger full hidden"></div>
        <div class="full row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${mod ? "Save Module" : "Create Module"}</button>
        </div>
      </form>`,
      (body) => {
        body.querySelector("#mod-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const payload = Object.fromEntries(new FormData(e.target).entries());
          payload.planned_hours = Number(payload.planned_hours);
          payload.learn_hours = Number(payload.learn_hours || 0);
          payload.practise_hours = Number(payload.practise_hours || 0);
          payload.prove_hours = Number(payload.prove_hours || 0);
          try {
            if (mod) await S.api(`/api/modules/${mod.id}`, { method: "PUT", body: payload });
            else await S.api("/api/modules", { method: "POST", body: payload });
            S.toast("Module saved.", "success");
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            const errEl = body.querySelector("#mod-err");
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      },
      true
    );
  };

  S.openLessonModal = function (modulePk, lesson = null) {
    const l = lesson || {};
    S.openModal(
      lesson ? `Edit Lesson: ${lesson.title}` : "Add Lesson",
      `
      <form id="lesson-form" class="form-grid">
        <div class="field">
          <label>Lesson Title *</label>
          <input name="title" type="text" required value="${S.esc(l.title || "")}" />
        </div>
        <div class="field">
          <label>Duration (Minutes) *</label>
          <input name="duration_minutes" type="number" min="5" required value="${S.esc(l.duration_minutes || 45)}" />
        </div>
        <div class="field full">
          <label>Learning Outcomes</label>
          <textarea name="learning_outcomes">${S.esc(l.learning_outcomes || "")}</textarea>
        </div>
        <div class="field full">
          <label>Detailed Explanation *</label>
          <textarea name="content" style="min-height:110px;">${S.esc(l.content || "")}</textarea>
        </div>
        <div class="field full">
          <label>Numbered Procedure Steps (one step per line)</label>
          <textarea name="procedures" style="min-height:90px;">${S.esc((l.procedures || []).join("\n"))}</textarea>
        </div>
        <div class="field">
          <label>Workshop Examples</label>
          <textarea name="examples">${S.esc(l.examples || "")}</textarea>
        </div>
        <div class="field">
          <label>Common Mistakes</label>
          <textarea name="common_mistakes">${S.esc(l.common_mistakes || "")}</textarea>
        </div>
        <div class="field full">
          <label>Lesson Summary</label>
          <textarea name="summary">${S.esc(l.summary || "")}</textarea>
        </div>
        <div class="field">
          <label>Diagram / Image URL (or upload below)</label>
          <input id="lesson-diag-url" name="diagram_url" type="text" value="${S.esc(l.diagram_url || "")}" placeholder="/static/diagrams/... or /api/lessons/diagram/..." />
        </div>
        <div class="field">
          <label>Reference Video URL (Optional)</label>
          <input name="video_url" type="url" value="${S.esc(l.video_url || "")}" placeholder="https://..." />
        </div>
        <div class="field full">
          <label>Upload Diagram Image (Optional JPG/PNG)</label>
          <input id="lesson-diag-file" type="file" accept="image/jpeg,image/png" />
        </div>
        <div class="field full">
          <label>Safety Notes</label>
          <textarea name="safety_notes">${S.esc(l.safety_notes || "")}</textarea>
        </div>
        <div class="full row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Lesson</button>
        </div>
      </form>`,
      (body) => {
        body.querySelector("#lesson-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const payload = Object.fromEntries(new FormData(e.target).entries());
          payload.duration_minutes = Number(payload.duration_minutes);
          try {
            const diagFile = body.querySelector("#lesson-diag-file").files[0];
            if (diagFile) {
              const dfd = new FormData();
              dfd.append("diagram", diagFile);
              const up = await S.api("/api/lessons/diagram", { method: "POST", body: dfd });
              payload.diagram_url = up.diagram_url;
            }
            if (lesson) await S.api(`/api/lessons/${lesson.id}`, { method: "PUT", body: payload });
            else await S.api(`/api/modules/${modulePk}/lessons`, { method: "POST", body: payload });
            S.toast("Lesson saved.", "success");
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            S.toast(err.message, "error");
          }
        });
      },
      true
    );
  };

  S.openQuizRunnerModal = async function (quiz, moduleTitle) {
    const { trainees } = await S.api("/api/trainees");
    const activeTrainees = trainees.filter((t) => t.status === "Active");
    const historyData = await S.api(`/api/quiz-attempts?module_pk=${quiz.module_pk}`);
    const quizHistory = historyData.attempts.filter((a) => a.quiz_pk === quiz.id);

    S.openModal(
      `Quiz: ${quiz.title}`,
      `
      <div class="alert alert-warning">
        <strong>Knowledge Assessment Only:</strong> Passing this quiz (Passing Score: ${quiz.passing_score}%) verifies theoretical recall only and NEVER automatically marks a trainee competent in a workshop task.
      </div>
      <form id="quiz-run-form" class="stack-md">
        <div class="form-grid">
          <div class="field">
            <label>Select Trainee *</label>
            <select name="trainee_pk" required>
              <option value="">-- Choose Trainee --</option>
              ${activeTrainees.map((t) => `<option value="${t.id}">${S.esc(t.trainee_id)} · ${S.esc(t.full_name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label>Attempt Date *</label>
            <input name="attempt_date" type="date" required value="${S.todayISO()}" />
          </div>
        </div>
        ${
          quiz.questions.length
            ? quiz.questions
                .map(
                  (q, idx) => `
                <div style="border:1px solid var(--border);border-radius:8px;padding:12px;background:var(--bg-muted);">
                  <div class="row-wrap" style="justify-content:space-between;margin-bottom:8px;">
                    <div style="font-weight:600;">Q${idx + 1}. ${S.esc(q.question_text)}</div>
                    <div class="row-wrap" style="gap:6px;">
                      <button type="button" class="btn btn-secondary btn-sm" data-edit-qq="${q.id}">Edit</button>
                      <button type="button" class="btn btn-danger btn-sm" data-del-qq="${q.id}">Delete</button>
                    </div>
                  </div>
                  <div class="stack-sm">
                    ${q.options
                      .map(
                        (opt) => `
                      <label class="row-wrap" style="cursor:pointer;font-size:0.9rem;">
                        <input type="radio" name="q_${q.id}" value="${S.esc(opt)}" required />
                        <span>${S.esc(opt)}</span>
                      </label>`
                      )
                      .join("")}
                  </div>
                </div>`
                )
                .join("")
            : '<p style="color:var(--text-muted)">No questions added to this quiz yet.</p>'
        }
        <div id="quiz-result-box" class="hidden"></div>
        <div class="row-wrap" style="justify-content:space-between;">
          <button type="button" class="btn btn-secondary btn-sm" id="add-question-btn">+ Add Question</button>
          <div class="row-wrap">
            <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Close</button>
            ${quiz.questions.length ? '<button type="submit" class="btn btn-primary">Submit &amp; Score Quiz</button>' : ""}
          </div>
        </div>
      </form>
      <hr style="border:none;border-top:1px solid var(--border);" />
      <div>
        <h4 style="font-size:0.95rem;margin-bottom:8px;">Retake &amp; Attempt History (${quizHistory.length})</h4>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Date</th><th>Trainee</th><th>Attempt #</th><th>Score</th><th>Status</th></tr></thead>
            <tbody>
              ${
                quizHistory.length
                  ? quizHistory
                      .map(
                        (h) => `<tr><td>${S.esc(h.attempt_date)}</td><td>${S.esc(h.trainee_name)}</td><td>#${h.attempt_number}</td><td>${h.score}% (${h.correct_count}/${h.total_questions})</td><td>${S.statusBadge(h.passed ? "Passed" : "Not Passed")}</td></tr>`
                      )
                      .join("")
                  : '<tr><td colspan="5" style="color:var(--text-muted)">No attempts recorded yet.</td></tr>'
              }
            </tbody>
          </table>
        </div>
      </div>
      `,
      (body) => {
        body.querySelector("#add-question-btn").addEventListener("click", () => {
          S.openAddQuestionModal(quiz);
        });
        body.querySelectorAll("[data-edit-qq]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const q = quiz.questions.find((x) => x.id === Number(btn.dataset.editQq));
            S.openAddQuestionModal(quiz, q);
          });
        });
        body.querySelectorAll("[data-del-qq]").forEach((btn) => {
          btn.addEventListener("click", async () => {
            if (!confirm("Delete this quiz question?")) return;
            try {
              await S.api(`/api/questions/${btn.dataset.delQq}`, { method: "DELETE" });
              S.toast("Question deleted.", "success");
              S.closeModal();
              S.renderCurrentPage();
            } catch (err) {
              S.toast(err.message, "error");
            }
          });
        });
        body.querySelector("#quiz-run-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const fd = new FormData(e.target);
          const trainee_pk = Number(fd.get("trainee_pk"));
          const attempt_date = fd.get("attempt_date");
          const answers = {};
          quiz.questions.forEach((q) => {
            answers[String(q.id)] = fd.get(`q_${q.id}`) || "";
          });
          try {
            const res = await S.api(`/api/quizzes/${quiz.id}/attempts`, {
              method: "POST",
              body: { trainee_pk, attempt_date, answers },
            });
            const box = body.querySelector("#quiz-result-box");
            box.className = `alert ${res.passed ? "alert-success" : "alert-warning"} stack-sm`;
            box.innerHTML = `
              <div><strong>Result: ${res.score}% (${res.correct_count}/${res.total_questions}) — ${res.passed ? "PASSED" : "NOT PASSED"}</strong> (Attempt #${res.attempt_number})</div>
              <div style="font-size:0.83rem;">${S.esc(res.notice)}</div>
              ${res.breakdown
                .map(
                  (b, i) => `
                <div style="font-size:0.84rem;border-top:1px solid rgba(0,0,0,0.08);padding-top:6px;">
                  <strong>Q${i + 1}:</strong> ${b.is_correct ? "✓ Correct" : `✗ Selected "${S.esc(b.given_answer)}" (Expected: "${S.esc(b.correct_answer)}")`}
                  ${b.explanation ? `<div style="color:var(--text-secondary)">${S.esc(b.explanation)}</div>` : ""}
                </div>`
                )
                .join("")}
            `;
            box.classList.remove("hidden");
            S.toast("Quiz attempt scored and saved.", "success");
          } catch (err) {
            S.toast(err.message, "error");
          }
        });
      },
      true
    );
  };

  S.openAddQuestionModal = function (quiz, existingQ = null) {
    const q = existingQ || {};
    S.openModal(
      existingQ ? `Edit Question in ${quiz.title}` : `Add Question to ${quiz.title}`,
      `
      <form id="q-add-form" class="stack-md">
        <div class="field">
          <label>Question Type</label>
          <select name="question_type" id="qtype-sel">
            <option value="mcq" ${(q.question_type || "mcq") === "mcq" ? "selected" : ""}>Multiple Choice (MCQ)</option>
            <option value="tf" ${q.question_type === "tf" ? "selected" : ""}>True / False</option>
          </select>
        </div>
        <div class="field">
          <label>Question Text *</label>
          <textarea name="question_text" required>${S.esc(q.question_text || "")}</textarea>
        </div>
        <div id="mcq-opts-box" class="field ${q.question_type === "tf" ? "hidden" : ""}">
          <label>Options (one per line, 2–4 options)</label>
          <textarea name="options_text" placeholder="Option A\nOption B\nOption C\nOption D">${S.esc((q.options || []).join("\n"))}</textarea>
        </div>
        <div class="field">
          <label>Correct Answer * (Must match an option exactly, or True / False)</label>
          <input name="correct_answer" type="text" required value="${S.esc(q.correct_answer || "")}" placeholder="Exact matching option or True/False" />
        </div>
        <div class="field">
          <label>Explanation</label>
          <textarea name="explanation" placeholder="Why this answer is correct...">${S.esc(q.explanation || "")}</textarea>
        </div>
        <div id="q-add-err" class="alert alert-danger hidden"></div>
        <div class="row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${existingQ ? "Update Question" : "Save Question"}</button>
        </div>
      </form>`,
      (body) => {
        const qtypeSel = body.querySelector("#qtype-sel");
        const mcqBox = body.querySelector("#mcq-opts-box");
        qtypeSel.addEventListener("change", () => {
          mcqBox.classList.toggle("hidden", qtypeSel.value === "tf");
        });
        body.querySelector("#q-add-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const fd = new FormData(e.target);
          const qtype = fd.get("question_type");
          const options =
            qtype === "tf"
              ? ["True", "False"]
              : String(fd.get("options_text") || "")
                  .split("\n")
                  .map((x) => x.trim())
                  .filter(Boolean);
          const payload = {
            question_type: qtype,
            question_text: fd.get("question_text"),
            options,
            correct_answer: fd.get("correct_answer"),
            explanation: fd.get("explanation"),
          };
          try {
            if (existingQ) {
              await S.api(`/api/questions/${existingQ.id}`, { method: "PUT", body: payload });
            } else {
              await S.api(`/api/quizzes/${quiz.id}/questions`, { method: "POST", body: payload });
            }
            S.toast(existingQ ? "Question updated." : "Question added.", "success");
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            const errEl = body.querySelector("#q-add-err");
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  };

  pages.modules = async function (root) {
    root.innerHTML = S.renderLoading("Loading learning modules...");
    const [{ modules }, { trainees }] = await Promise.all([
      S.api("/api/modules"),
      S.api("/api/trainees"),
    ]);
    const totalHours = modules.reduce((acc, m) => acc + Number(m.planned_hours || 0), 0);
    const learnHours = modules.reduce((acc, m) => acc + Number(m.learn_hours || 0), 0);
    const practiseHours = modules.reduce((acc, m) => acc + Number(m.practise_hours || 0), 0);
    const proveHours = modules.reduce((acc, m) => acc + Number(m.prove_hours || 0), 0);
    const activeModId = S.state.selectedModuleId || modules[0]?.id;
    const mod = modules.find((m) => m.id === activeModId) || modules[0];

    root.innerHTML = `
      <div class="alert alert-info">
        <strong>Proposed ${totalHours}-Hour Starting Curriculum (Learn: ${learnHours}h · Practise: ${practiseHours}h · Prove: ${proveHours}h):</strong>
        Adapted from ASDC and DGT/Bharat Skills technical references as an introductory programme. Digital lessons support—never replace—supervised workshop training, and all content remains proposed until reviewed by SparkL and Atria faculty.
      </div>

      <div class="card">
        <div class="toolbar">
          <div>
            <h3 class="card-title">Curriculum Modules (${modules.length})</h3>
          </div>
          <button id="add-module-btn" class="btn btn-primary btn-sm">+ Add Module</button>
        </div>
        <div class="tabs" style="margin-top:12px;">
          ${modules
            .map(
              (m) => `
            <button class="tab-btn ${mod && m.id === mod.id ? "active" : ""}" onclick="SparkL.state.selectedModuleId=${m.id};SparkL.renderCurrentPage()">
              ${S.esc(m.module_code)} (${m.planned_hours}h)
            </button>`
            )
            .join("")}
        </div>
      </div>

      ${
        mod
          ? `
        <div class="card stack-md">
          <div class="row-wrap" style="justify-content:space-between;">
            <div>
              <div class="row-wrap">
                <h2 style="font-size:1.2rem;">${S.esc(mod.module_code)}: ${S.esc(mod.title)}</h2>
                <span class="badge badge-info">${mod.planned_hours} Hours Total</span>
                <span class="badge badge-neutral">Learn ${mod.learn_hours || 0}h · Practise ${mod.practise_hours || 0}h · Prove ${mod.prove_hours || 0}h</span>
                ${S.demoBadge(mod.is_demo)}
              </div>
              <p style="color:var(--text-secondary);margin-top:6px;">${S.esc(mod.description)}</p>
            </div>
            <button class="btn btn-secondary btn-sm" id="edit-mod-btn">Edit Module</button>
          </div>

          <div class="grid grid-2">
            <div>
              <strong>Learning Outcomes:</strong>
              <p style="font-size:0.9rem;color:var(--text-secondary);margin-top:4px;">${S.esc(mod.learning_objectives || "-")}</p>
            </div>
            <div>
              <strong>Topics Covered:</strong>
              <div class="row-wrap" style="margin-top:6px;">
                ${mod.topics.map((tp) => `<span class="badge badge-neutral">${S.esc(tp)}</span>`).join("")}
              </div>
            </div>
          </div>

          ${
            (mod.practical_activities && mod.practical_activities.length) || (mod.assessment_evidence && mod.assessment_evidence.length)
              ? `<div class="grid grid-2">
                  <div style="border:1px solid var(--border);border-radius:8px;padding:12px;background:var(--bg-muted);">
                    <strong>Stage 2 — Practise (Workshop Activities):</strong>
                    <ul style="margin:6px 0 0 18px;padding:0;font-size:0.87rem;color:var(--text-secondary);">
                      ${(mod.practical_activities || []).map((pa) => `<li>${S.esc(pa)}</li>`).join("")}
                    </ul>
                  </div>
                  <div style="border:1px solid var(--border);border-radius:8px;padding:12px;background:var(--bg-muted);">
                    <strong>Stage 3 — Prove (Assessment Evidence):</strong>
                    <ul style="margin:6px 0 0 18px;padding:0;font-size:0.87rem;color:var(--text-secondary);">
                      ${(mod.assessment_evidence || []).map((ae) => `<li>${S.esc(ae)}</li>`).join("")}
                    </ul>
                  </div>
                </div>`
              : ""
          }

          ${mod.safety_notes ? `<div class="alert alert-warning"><strong>Module Safety Notes:</strong> ${S.esc(mod.safety_notes)}</div>` : ""}
          ${mod.safety_restrictions ? `<div class="alert alert-danger">${S.esc(mod.safety_restrictions)}</div>` : ""}

          <div class="row-wrap" style="padding:10px 14px;border:1px solid var(--border);border-radius:8px;background:#f0f9ff;justify-content:space-between;">
            <span style="font-size:0.88rem;"><strong>Learn → Practise → Prove Flow:</strong> Complete lessons &amp; quiz, then practise under supervision.</span>
            <div class="row-wrap">
              <button class="btn btn-secondary btn-sm" onclick="SparkL.state.taskModuleFilter='${mod.id}';SparkL.navigate('tasks')">Step 2: Module Practical Tasks →</button>
              <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('assessments')">Step 3: Competency Assessment →</button>
            </div>
          </div>

          <div class="card-header" style="margin-top:6px;margin-bottom:0;">
            <h3 class="card-title">Stage 1: Digital Lessons (${mod.lessons.length})</h3>
            <button class="btn btn-primary btn-sm" id="add-lesson-btn">+ Add Lesson</button>
          </div>

          <div class="stack-md">
            ${
              mod.lessons.length
                ? mod.lessons
                    .map(
                      (l, idx) => `
                  <div style="border:1px solid var(--border);border-radius:10px;padding:16px;background:#fff;">
                    <div class="row-wrap" style="justify-content:space-between;margin-bottom:8px;">
                      <div>
                        <strong style="font-size:1.02rem;">Lesson ${idx + 1}: ${S.esc(l.title)}</strong>
                        <span class="badge badge-neutral" style="margin-left:6px;">${l.duration_minutes} min digital instruction</span>
                      </div>
                      <div class="row-wrap">
                        <span class="badge badge-success">${l.completions.length} trainee(s) completed</span>
                        <button class="btn btn-secondary btn-sm" data-mark-lesson="${l.id}">Mark Completion</button>
                        <button class="btn btn-secondary btn-sm" data-edit-lesson="${l.id}">Edit</button>
                      </div>
                    </div>

                    ${l.learning_outcomes ? `<div style="font-size:0.88rem;margin-bottom:8px;"><strong>Learning Outcomes:</strong> <span style="color:var(--text-secondary)">${S.esc(l.learning_outcomes)}</span></div>` : ""}

                    <div style="font-size:0.92rem;color:var(--text-main);white-space:pre-line;line-height:1.55;">${S.esc(l.content)}</div>

                    ${l.diagram_url ? `<div style="margin-top:12px;"><img src="${S.esc(l.diagram_url)}" alt="${S.esc(l.title)} diagram" style="width:100%;max-width:820px;height:auto;border-radius:8px;border:1px solid var(--border);background:#f8fafc;display:block;" onerror="this.style.display='none'" /></div>` : ""}

                    ${
                      l.procedures && l.procedures.length
                        ? `<div style="margin-top:12px;padding:10px 14px;background:var(--bg-muted);border-radius:8px;border:1px solid var(--border);">
                            <strong style="font-size:0.88rem;">Numbered Procedure:</strong>
                            <ol style="margin:6px 0 0 18px;padding:0;font-size:0.88rem;color:var(--text-secondary);display:flex;flex-direction:column;gap:4px;">
                              ${l.procedures.map((st) => `<li>${S.esc(st)}</li>`).join("")}
                            </ol>
                          </div>`
                        : ""
                    }

                    ${
                      l.examples || l.common_mistakes
                        ? `<div class="grid grid-2" style="margin-top:10px;font-size:0.87rem;">
                            ${l.examples ? `<div style="padding:10px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:6px;"><strong>Workshop Example:</strong><br>${S.esc(l.examples)}</div>` : ""}
                            ${l.common_mistakes ? `<div style="padding:10px;background:#fffbeb;border:1px solid #fde68a;border-radius:6px;"><strong>Common Mistakes to Avoid:</strong><br>${S.esc(l.common_mistakes)}</div>` : ""}
                          </div>`
                        : ""
                    }

                    ${l.safety_notes ? `<div style="font-size:0.85rem;color:#991b1b;background:#fef2f2;border:1px solid #fecaca;border-radius:6px;padding:8px 12px;margin-top:10px;"><strong>Safety Note:</strong> ${S.esc(l.safety_notes)}</div>` : ""}
                    ${l.summary ? `<div style="font-size:0.87rem;color:var(--text-secondary);margin-top:8px;"><strong>Summary:</strong> ${S.esc(l.summary)}</div>` : ""}

                    ${
                      l.knowledge_checks && l.knowledge_checks.length
                        ? `<div style="margin-top:10px;padding-top:10px;border-top:1px dashed var(--border);">
                            <strong style="font-size:0.86rem;">Quick Self-Check (Learn Stage):</strong>
                            <div class="stack-sm" style="margin-top:6px;">
                              ${l.knowledge_checks
                                .map(
                                  (kc, kIdx) => `
                                <div style="font-size:0.85rem;padding:8px 10px;border:1px solid var(--border);border-radius:6px;background:var(--bg-muted);" data-kc-box>
                                  <div style="font-weight:600;margin-bottom:4px;">${kIdx + 1}. ${S.esc(kc.q)}</div>
                                  <div class="row-wrap" style="gap:6px;">
                                    ${(kc.options || [])
                                      .map(
                                        (opt) =>
                                          `<button type="button" class="btn btn-secondary btn-sm kc-opt-btn" data-correct="${S.esc(kc.answer)}" data-val="${S.esc(opt)}">${S.esc(opt)}</button>`
                                      )
                                      .join("")}
                                  </div>
                                  <div class="kc-feedback" style="font-size:0.82rem;margin-top:4px;font-weight:600;"></div>
                                </div>`
                                )
                                .join("")}
                            </div>
                          </div>`
                        : ""
                    }

                    ${l.diagram_url || l.video_url ? `<div class="row-wrap" style="margin-top:8px;font-size:0.84rem;">${l.diagram_url ? `<a href="${S.esc(l.diagram_url)}" target="_blank">Open Diagram Full-Size ↗</a>` : ""}${l.video_url ? `<a href="${S.esc(l.video_url)}" target="_blank">Reference Video ↗</a>` : ""}</div>` : ""}
                  </div>`
                    )
                    .join("")
                : '<p style="color:var(--text-muted)">No lessons added to this module yet.</p>'
            }
          </div>

          <div class="card-header" style="margin-top:10px;margin-bottom:0;">
            <h3 class="card-title">Module Quizzes (${mod.quizzes.length})</h3>
            <button class="btn btn-secondary btn-sm" id="add-quiz-btn">+ Add Quiz</button>
          </div>
          <div class="stack-sm">
            ${
              mod.quizzes.length
                ? mod.quizzes
                    .map(
                      (q) => `
                  <div class="row-wrap" style="border:1px solid var(--border);border-radius:8px;padding:14px;justify-content:space-between;">
                    <div style="flex:1;">
                      <strong>${S.esc(q.title)}</strong>
                      <div style="font-size:0.84rem;color:var(--text-muted);">${q.questions.length} questions · Passing score: ${q.passing_score}% · ${q.attempts_count} attempt(s) recorded</div>
                    </div>
                    <div class="row-wrap">
                      <button class="btn btn-secondary btn-sm" data-edit-quiz="${q.id}">Edit Quiz</button>
                      <button class="btn btn-primary btn-sm" data-run-quiz="${q.id}">Take / Record Quiz</button>
                    </div>
                  </div>`
                    )
                    .join("")
                : '<p style="color:var(--text-muted)">No quizzes configured for this module.</p>'
            }
          </div>
        </div>`
          : '<div class="empty-state">No modules created yet.</div>'
      }
    `;

    root.querySelectorAll(".kc-opt-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const box = btn.closest("[data-kc-box]");
        const fb = box.querySelector(".kc-feedback");
        const isCorrect = btn.dataset.val === btn.dataset.correct;
        fb.style.color = isCorrect ? "var(--success)" : "var(--danger)";
        fb.textContent = isCorrect
          ? "✓ Correct! Note: Quick checks support learning only — take the module quiz & supervised practical task."
          : `✗ Not quite — expected: "${btn.dataset.correct}".`;
      });
    });

    root.querySelector("#add-module-btn").addEventListener("click", () => S.openModuleModal());
    if (mod) {
      root.querySelector("#edit-mod-btn").addEventListener("click", () => S.openModuleModal(mod));
      root.querySelector("#add-lesson-btn").addEventListener("click", () => S.openLessonModal(mod.id));
      root.querySelectorAll("[data-edit-lesson]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const l = mod.lessons.find((x) => x.id === Number(btn.dataset.editLesson));
          S.openLessonModal(mod.id, l);
        });
      });
      root.querySelectorAll("[data-mark-lesson]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const l = mod.lessons.find((x) => x.id === Number(btn.dataset.markLesson));
          const completedIds = new Set(l.completions.map((c) => c.trainee_pk));
          S.openModal(
            `Lesson Completion: ${l.title}`,
            `<div class="stack-sm">
              ${trainees
                .filter((t) => t.status === "Active")
                .map(
                  (t) => `
                <label class="row-wrap" style="justify-content:space-between;padding:8px;border:1px solid var(--border);border-radius:6px;cursor:pointer;">
                  <span><strong>${S.esc(t.full_name)}</strong> (${S.esc(t.trainee_id)})</span>
                  <input type="checkbox" ${completedIds.has(t.id) ? "checked" : ""} data-lc-trainee="${t.id}" />
                </label>`
                )
                .join("")}
            </div>`,
            (body) => {
              body.querySelectorAll("[data-lc-trainee]").forEach((cb) => {
                cb.addEventListener("change", async () => {
                  await S.api(`/api/lessons/${l.id}/complete`, {
                    method: "POST",
                    body: { trainee_pk: Number(cb.dataset.lcTrainee), completed: cb.checked },
                  });
                  S.toast("Completion updated.", "success");
                });
              });
            }
          );
        });
      });
      root.querySelector("#add-quiz-btn").addEventListener("click", () => {
        S.openModal(
          `Create Quiz for ${mod.module_code}`,
          `<form id="quiz-create-form" class="stack-md">
            <div class="field"><label>Quiz Title *</label><input name="title" type="text" required /></div>
            <div class="field"><label>Passing Score (%) *</label><input name="passing_score" type="number" min="1" max="100" value="70" required /></div>
            <div class="field"><label>Description</label><textarea name="description"></textarea></div>
            <div class="row-wrap" style="justify-content:flex-end;">
              <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
              <button type="submit" class="btn btn-primary">Create Quiz</button>
            </div>
          </form>`,
          (body) => {
            body.querySelector("#quiz-create-form").addEventListener("submit", async (e) => {
              e.preventDefault();
              const payload = Object.fromEntries(new FormData(e.target).entries());
              payload.passing_score = Number(payload.passing_score);
              try {
                await S.api(`/api/modules/${mod.id}/quizzes`, { method: "POST", body: payload });
                S.toast("Quiz created.", "success");
                S.closeModal();
                S.renderCurrentPage();
              } catch (err) {
                S.toast(err.message, "error");
              }
            });
          }
        );
      });
      root.querySelectorAll("[data-edit-quiz]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const q = mod.quizzes.find((x) => x.id === Number(btn.dataset.editQuiz));
          if (!q) return;
          S.openModal(
            `Edit Quiz: ${q.title}`,
            `<form id="quiz-edit-form" class="stack-md">
              <div class="field"><label>Quiz Title *</label><input name="title" type="text" required value="${S.esc(q.title)}" /></div>
              <div class="field"><label>Passing Score (%) *</label><input name="passing_score" type="number" min="1" max="100" value="${S.esc(q.passing_score)}" required /></div>
              <div class="field"><label>Description</label><textarea name="description">${S.esc(q.description || "")}</textarea></div>
              <div class="row-wrap" style="justify-content:flex-end;">
                <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
                <button type="submit" class="btn btn-primary">Save Quiz</button>
              </div>
            </form>`,
            (body) => {
              body.querySelector("#quiz-edit-form").addEventListener("submit", async (e) => {
                e.preventDefault();
                const payload = Object.fromEntries(new FormData(e.target).entries());
                payload.passing_score = Number(payload.passing_score);
                try {
                  await S.api(`/api/quizzes/${q.id}`, { method: "PUT", body: payload });
                  S.toast("Quiz updated.", "success");
                  S.closeModal();
                  S.renderCurrentPage();
                } catch (err) {
                  S.toast(err.message, "error");
                }
              });
            }
          );
        });
      });
      root.querySelectorAll("[data-run-quiz]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const q = mod.quizzes.find((x) => x.id === Number(btn.dataset.runQuiz));
          S.openQuizRunnerModal(q, mod.title);
        });
      });
    }
  };

  // =========================================================================
  // 7. PRACTICAL TASKS & PRACTICE ATTEMPTS
  // =========================================================================
  S.openLogAttemptModal = async function (presetTraineeId = null, presetTaskId = null) {
    const [{ trainees }, { tasks }, { trainers }] = await Promise.all([
      S.api("/api/trainees"),
      S.api("/api/tasks?status=Active"),
      S.api("/api/trainers"),
    ]);
    const activeTrainees = trainees.filter((t) => t.status === "Active");
    const activeTrainers = trainers.filter((t) => t.status === "Active");

    S.openModal(
      "Log Practical Task Attempt",
      `
      <div class="alert alert-info">
        Every practice attempt is stored separately with an auto-incremented attempt number. Earlier attempts are never overwritten.
      </div>
      <form id="attempt-form" class="form-grid">
        <div class="field">
          <label>Trainee *</label>
          <select name="trainee_pk" required>
            <option value="">-- Select Trainee --</option>
            ${activeTrainees.map((t) => `<option value="${t.id}" ${Number(presetTraineeId) === t.id ? "selected" : ""}>${S.esc(t.trainee_id)} · ${S.esc(t.full_name)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Practical Task *</label>
          <select name="task_pk" required>
            <option value="">-- Select Task --</option>
            ${tasks.map((tk) => `<option value="${tk.id}" ${Number(presetTaskId) === tk.id ? "selected" : ""}>${S.esc(tk.task_id)} · ${S.esc(tk.title)} (${S.esc(tk.vehicle_type)})</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Supervising Trainer *</label>
          <select name="trainer_pk" required>
            <option value="">-- Select Trainer --</option>
            ${activeTrainers.map((tn) => `<option value="${tn.id}">${S.esc(tn.full_name)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Date *</label>
          <input name="attempt_date" type="date" required value="${S.todayISO()}" />
        </div>
        <div class="field">
          <label>Practice Duration (Minutes) *</label>
          <input name="duration_minutes" type="number" min="5" value="35" required />
        </div>
        <div class="field">
          <label>Tools Used</label>
          <input name="tools_used" type="text" placeholder="e.g. Torque wrench, multimeter, PPE" />
        </div>
        <div class="field full">
          <label>Work Performed *</label>
          <textarea name="work_performed" required placeholder="Describe what the trainee performed during this attempt..."></textarea>
        </div>
        <div class="field full">
          <label>Trainer / Workshop Observations</label>
          <textarea name="observations" placeholder="Safety conduct, tool handling, accuracy notes..."></textarea>
        </div>
        <div id="att-err" class="alert alert-danger full hidden"></div>
        <div class="full row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">Save Practice Attempt</button>
        </div>
      </form>`,
      (body) => {
        body.querySelector("#attempt-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const payload = Object.fromEntries(new FormData(e.target).entries());
          payload.trainee_pk = Number(payload.trainee_pk);
          payload.task_pk = Number(payload.task_pk);
          payload.trainer_pk = Number(payload.trainer_pk);
          payload.duration_minutes = Number(payload.duration_minutes);
          try {
            await S.api("/api/attempts", { method: "POST", body: payload });
            S.toast("Practice attempt logged.", "success");
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            const errEl = body.querySelector("#att-err");
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      },
      true
    );
  };

  S.openTaskFormModal = async function (existing = null) {
    const t = existing || {};
    const { modules } = await S.api("/api/modules");
    const initialCriteria = (t.criteria && t.criteria.length)
      ? t.criteria.map((c) => ({
          criterion_text: c.criterion_text,
          is_safety_critical: Boolean(c.is_safety_critical),
          is_mandatory: Boolean(c.is_mandatory),
        }))
      : [
          { criterion_text: "Wears required PPE and follows workshop safety rules", is_safety_critical: true, is_mandatory: true },
          { criterion_text: "Follows task-specific safety precautions and supervision boundaries", is_safety_critical: true, is_mandatory: true },
          { criterion_text: "Correctly identifies components or hazards", is_safety_critical: false, is_mandatory: true },
          { criterion_text: "Selects appropriate tools and equipment", is_safety_critical: false, is_mandatory: true },
          { criterion_text: "Handles tools and instruments correctly without damage", is_safety_critical: false, is_mandatory: true },
          { criterion_text: "Follows the step-by-step procedure accurately", is_safety_critical: false, is_mandatory: true },
          { criterion_text: "Completes the task accurately against vehicle manual or checklist", is_safety_critical: false, is_mandatory: true },
          { criterion_text: "Maintains workstation housekeeping and returns tools", is_safety_critical: false, is_mandatory: true },
          { criterion_text: "Follows trainer instructions and reports findings clearly", is_safety_critical: false, is_mandatory: true },
          { criterion_text: "Explains reasoning or customer summary clearly (optional)", is_safety_critical: false, is_mandatory: false },
        ];

    S.openModal(
      existing ? `Edit Practical Task: ${existing.title}` : "Create Practical Task",
      `
      <form id="task-form" class="form-grid">
        <div class="field"><label>Task Title *</label><input name="title" type="text" required value="${S.esc(t.title || "")}" /></div>
        <div class="field">
          <label>Associated Module</label>
          <select name="module_pk">
            <option value="">-- General / Unassigned --</option>
            ${modules.map((m) => `<option value="${m.id}" ${Number(t.module_pk) === m.id ? "selected" : ""}>${S.esc(m.module_code)} · ${S.esc(m.title)}</option>`).join("")}
          </select>
        </div>
        <div class="field"><label>Category *</label><input name="category" type="text" required value="${S.esc(t.category || "General Servicing")}" /></div>
        <div class="field">
          <label>Vehicle Type *</label>
          <select name="vehicle_type">
            ${["General", "Petrol", "EV"].map((v) => `<option value="${v}" ${(t.vehicle_type || "General") === v ? "selected" : ""}>${v}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Difficulty Level *</label>
          <select name="difficulty_level">
            ${["Beginner", "Intermediate", "Supervised Advanced"].map((d) => `<option value="${d}" ${(t.difficulty_level || "Beginner") === d ? "selected" : ""}>${d}</option>`).join("")}
          </select>
        </div>
        <div class="field"><label>Estimated Duration (min) *</label><input name="estimated_duration_minutes" type="number" min="5" value="${S.esc(t.estimated_duration_minutes || 45)}" required /></div>
        <div class="field">
          <label>Status *</label>
          <select name="status">
            <option value="Active" ${(t.status || "Active") === "Active" ? "selected" : ""}>Active</option>
            <option value="Inactive" ${t.status === "Inactive" ? "selected" : ""}>Inactive</option>
          </select>
        </div>
        <div class="field full"><label>Supervision / Authorisation Requirement *</label><input name="supervision_requirement" type="text" required value="${S.esc(t.supervision_requirement || "Trainer supervision required")}" /></div>
        <div class="field full"><label>Description *</label><textarea name="description" required>${S.esc(t.description || "")}</textarea></div>
        <div class="field full"><label>Learning Objectives</label><textarea name="learning_objectives">${S.esc(t.learning_objectives || "")}</textarea></div>
        <div class="field full"><label>Tools &amp; Equipment</label><input name="tools_equipment" type="text" value="${S.esc(t.tools_equipment || "")}" /></div>
        <div class="field full"><label>Safety Precautions *</label><textarea name="safety_precautions">${S.esc(t.safety_precautions || "")}</textarea></div>
        <div class="field full"><label>Required Prior Knowledge</label><input name="required_prior_knowledge" type="text" value="${S.esc(t.required_prior_knowledge || "")}" /></div>
        <div class="field full"><label>Step-by-step Instructions (one step per line)</label><textarea name="steps" style="min-height:100px;">${S.esc((t.steps || []).join("\n"))}</textarea></div>
        <div class="field full"><label>Expected Outcome</label><input name="expected_outcome" type="text" value="${S.esc(t.expected_outcome || "")}" /></div>
        <div class="field full"><label>Simulation Note (if workshop equipment is unavailable)</label><input name="simulation_note" type="text" value="${S.esc(t.simulation_note || "")}" /></div>
        <div class="field full"><label>Evidence &amp; Trainer Remarks Guidance</label><input name="evidence_remarks_guidance" type="text" value="${S.esc(t.evidence_remarks_guidance || "")}" /></div>
        <div class="field full">
          <div class="row-wrap" style="justify-content:space-between;margin-bottom:6px;">
            <label>Assessment Checklist Criteria</label>
            <button type="button" id="add-crit-btn" class="btn btn-secondary btn-sm">+ Add Criterion</button>
          </div>
          <div id="task-crit-editor" class="stack-sm"></div>
        </div>
        <div id="task-err" class="alert alert-danger full hidden"></div>
        <div class="full row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Task" : "Create Task"}</button>
        </div>
      </form>`,
      (body) => {
        const critBox = body.querySelector("#task-crit-editor");
        let critList = initialCriteria.map((c) => ({ ...c }));

        function renderCritEditor() {
          critBox.innerHTML = critList
            .map(
              (c, idx) => `
            <div class="row-wrap" style="padding:8px;border:1px solid var(--border);border-radius:6px;background:var(--bg-muted);" data-cidx="${idx}">
              <input type="text" class="crit-text-inp" value="${S.esc(c.criterion_text)}" style="flex:1;min-width:220px;" placeholder="Criterion description" required />
              <label class="row-wrap" style="gap:4px;font-size:0.82rem;cursor:pointer;">
                <input type="checkbox" class="crit-sc-inp" ${c.is_safety_critical ? "checked" : ""} /> Safety-Critical
              </label>
              <label class="row-wrap" style="gap:4px;font-size:0.82rem;cursor:pointer;">
                <input type="checkbox" class="crit-mand-inp" ${c.is_mandatory || c.is_safety_critical ? "checked" : ""} /> Mandatory
              </label>
              <button type="button" class="btn btn-danger btn-sm crit-del-btn">×</button>
            </div>`
            )
            .join("");

          critBox.querySelectorAll("[data-cidx]").forEach((row) => {
            const idx = Number(row.dataset.cidx);
            row.querySelector(".crit-text-inp").addEventListener("input", (e) => {
              critList[idx].criterion_text = e.target.value;
            });
            row.querySelector(".crit-sc-inp").addEventListener("change", (e) => {
              critList[idx].is_safety_critical = e.target.checked;
              if (e.target.checked) {
                critList[idx].is_mandatory = true;
                row.querySelector(".crit-mand-inp").checked = true;
              }
            });
            row.querySelector(".crit-mand-inp").addEventListener("change", (e) => {
              critList[idx].is_mandatory = e.target.checked;
            });
            row.querySelector(".crit-del-btn").addEventListener("click", () => {
              if (critList.length <= 1) {
                S.toast("At least one assessment criterion is required.", "error");
                return;
              }
              critList.splice(idx, 1);
              renderCritEditor();
            });
          });
        }

        renderCritEditor();
        body.querySelector("#add-crit-btn").addEventListener("click", () => {
          critList.push({ criterion_text: "", is_safety_critical: false, is_mandatory: true });
          renderCritEditor();
        });

        body.querySelector("#task-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const payload = Object.fromEntries(new FormData(e.target).entries());
          payload.estimated_duration_minutes = Number(payload.estimated_duration_minutes);
          payload.criteria = critList.filter((c) => c.criterion_text.trim());
          try {
            if (existing) await S.api(`/api/tasks/${existing.id}`, { method: "PUT", body: payload });
            else await S.api("/api/tasks", { method: "POST", body: payload });
            S.toast("Practical task saved.", "success");
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            const errEl = body.querySelector("#task-err");
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      },
      true
    );
  };

  pages.tasks = async function (root) {
    root.innerHTML = S.renderLoading("Loading practical task library...");
    let vFilter = S.state.taskVehicleFilter || "";
    let mFilter = S.state.taskModuleFilter || "";
    const qs = new URLSearchParams();
    if (vFilter) qs.set("vehicle_type", vFilter);
    if (mFilter) qs.set("module_pk", mFilter);
    const [{ tasks }, { attempts }, { modules }] = await Promise.all([
      S.api(`/api/tasks${qs.toString() ? `?${qs.toString()}` : ""}`),
      S.api("/api/attempts"),
      S.api("/api/modules"),
    ]);
    const selectedTask = tasks.find((t) => t.id === S.state.selectedTaskId) || tasks[0];

    root.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="filters-row">
            <div class="field">
              <label>Module Association</label>
              <select id="task-mfilter">
                <option value="">All Modules</option>
                ${modules.map((m) => `<option value="${m.id}" ${String(mFilter) === String(m.id) ? "selected" : ""}>${S.esc(m.module_code)} · ${S.esc(m.title)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>Vehicle Type</label>
              <select id="task-vfilter">
                <option value="">All Types</option>
                <option value="Petrol" ${vFilter === "Petrol" ? "selected" : ""}>Petrol</option>
                <option value="EV" ${vFilter === "EV" ? "selected" : ""}>EV</option>
                <option value="General" ${vFilter === "General" ? "selected" : ""}>General</option>
              </select>
            </div>
          </div>
          <div class="row-wrap">
            <button id="log-attempt-btn" class="btn btn-primary">+ Log Practice Attempt</button>
            <button id="add-task-btn" class="btn btn-secondary">+ Add Practical Task</button>
          </div>
        </div>
      </div>

      <div class="grid grid-2" style="grid-template-columns: minmax(280px, 1fr) minmax(360px, 1.5fr);">
        <div class="card stack-sm" style="max-height:740px;overflow-y:auto;">
          <h3 class="card-title">Task Library (${tasks.length})</h3>
          ${tasks
            .map(
              (tk) => `
            <div onclick="SparkL.state.selectedTaskId=${tk.id};SparkL.renderCurrentPage()"
                 style="padding:12px;border:1px solid ${selectedTask && tk.id === selectedTask.id ? "var(--accent)" : "var(--border)"};background:${selectedTask && tk.id === selectedTask.id ? "var(--accent-soft)" : "#fff"};border-radius:8px;cursor:pointer;">
              <div class="row-wrap" style="justify-content:space-between;">
                <strong>${S.esc(tk.task_id)} · ${S.esc(tk.title)}</strong>
                ${S.statusBadge(tk.vehicle_type)}
              </div>
              <div style="font-size:0.82rem;color:var(--text-secondary);margin-top:4px;">
                ${tk.module_code ? `${S.esc(tk.module_code)} · ` : ""}${S.esc(tk.difficulty_level)} · ${tk.estimated_duration_minutes}m · ${tk.attempts_count} attempt(s)
              </div>
            </div>`
            )
            .join("")}
        </div>

        <div class="card stack-md">
          ${
            selectedTask
              ? `
              <div class="row-wrap" style="justify-content:space-between;">
                <div>
                  <div class="row-wrap">
                    <h2 style="font-size:1.18rem;">${S.esc(selectedTask.task_id)}: ${S.esc(selectedTask.title)}</h2>
                    ${selectedTask.module_code ? `<span class="badge badge-info">${S.esc(selectedTask.module_code)}</span>` : ""}
                    ${S.statusBadge(selectedTask.vehicle_type)}
                    ${S.statusBadge(selectedTask.status)}
                    ${S.demoBadge(selectedTask.is_demo)}
                  </div>
                  <div style="font-size:0.85rem;color:var(--text-muted);margin-top:4px;">
                    ${S.esc(selectedTask.category)} · ${S.esc(selectedTask.difficulty_level)} · Est. ${selectedTask.estimated_duration_minutes} min
                  </div>
                </div>
                <div class="row-wrap">
                  <button class="btn btn-primary btn-sm" onclick="SparkL.openLogAttemptModal(null, ${selectedTask.id})">Log Attempt</button>
                  <button class="btn btn-secondary btn-sm" id="edit-sel-task">Edit Task</button>
                </div>
              </div>

              <div class="alert alert-warning">
                <strong>Supervision &amp; Safety Requirement:</strong> ${S.esc(selectedTask.supervision_requirement)}<br>
                <strong>Safety Precautions:</strong> ${S.esc(selectedTask.safety_precautions)}
              </div>

              ${selectedTask.simulation_note ? `<div class="alert alert-info"><strong>Workshop Equipment / Simulation Note:</strong> ${S.esc(selectedTask.simulation_note)}</div>` : ""}

              <p style="font-size:0.92rem;">${S.esc(selectedTask.description)}</p>
              <div style="font-size:0.88rem;"><strong>Learning Objective:</strong> ${S.esc(selectedTask.learning_objectives)}</div>
              <div style="font-size:0.88rem;"><strong>Tools &amp; Equipment:</strong> ${S.esc(selectedTask.tools_equipment)}</div>
              <div style="font-size:0.88rem;"><strong>Required Prior Knowledge:</strong> ${S.esc(selectedTask.required_prior_knowledge)}</div>

              <div>
                <h4 style="font-size:0.95rem;margin-bottom:6px;">Step-by-Step Procedure</h4>
                <ol style="margin:0;padding-left:20px;font-size:0.9rem;display:flex;flex-direction:column;gap:4px;">
                  ${selectedTask.steps.map((st) => `<li>${S.esc(st)}</li>`).join("")}
                </ol>
              </div>

              <div style="font-size:0.88rem;"><strong>Expected Result:</strong> ${S.esc(selectedTask.expected_outcome)}</div>
              ${selectedTask.evidence_remarks_guidance ? `<div style="font-size:0.88rem;"><strong>Evidence &amp; Trainer Remarks Guidance:</strong> ${S.esc(selectedTask.evidence_remarks_guidance)}</div>` : ""}

              <div>
                <h4 style="font-size:0.95rem;margin-bottom:6px;">Assessment Checklist Criteria</h4>
                <div class="stack-sm">
                  ${selectedTask.criteria
                    .map(
                      (c) => `
                    <div class="row-wrap" style="justify-content:space-between;padding:8px 10px;border:1px solid var(--border);border-radius:6px;font-size:0.88rem;">
                      <span>${S.esc(c.criterion_text)}</span>
                      <span>${c.is_safety_critical ? '<span class="badge badge-danger">Safety-Critical</span>' : c.is_mandatory ? '<span class="badge badge-info">Mandatory</span>' : '<span class="badge badge-neutral">Optional</span>'}</span>
                    </div>`
                    )
                    .join("")}
                </div>
              </div>`
              : '<div class="empty-state">Select a task to view instructions and criteria.</div>'
          }
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Recent Practice Attempts (${attempts.length})</h3>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Attempt</th><th>Date</th><th>Trainee</th><th>Task</th><th>Trainer</th><th>Duration</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              ${
                attempts.length
                  ? attempts
                      .map(
                        (pa) => `
                      <tr>
                        <td><strong>${S.esc(pa.attempt_id)}</strong><br><small>Attempt #${pa.attempt_number}</small></td>
                        <td>${S.esc(pa.attempt_date)}</td>
                        <td>${S.esc(pa.trainee_name)} ${S.demoBadge(pa.is_demo)}</td>
                        <td>${S.esc(pa.task_id)} ${S.esc(pa.task_title)}</td>
                        <td>${S.esc(pa.trainer_name || "-")}</td>
                        <td>${pa.duration_minutes}m</td>
                        <td>${S.statusBadge(pa.assessment_status)}</td>
                        <td>
                          <div class="row-wrap">
                            <button class="btn btn-secondary btn-sm" onclick="SparkL.openPhotoUploadModal(${pa.trainee_pk}, ${pa.id}, ${pa.task_pk})">+ Photo</button>
                            <button class="btn btn-primary btn-sm" onclick="SparkL.startAssessmentForAttempt(${pa.id})">Assess</button>
                          </div>
                        </td>
                      </tr>`
                      )
                      .join("")
                  : '<tr><td colspan="8" style="color:var(--text-muted)">No practice attempts recorded yet.</td></tr>'
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    root.querySelector("#task-mfilter").addEventListener("change", (e) => {
      S.state.taskModuleFilter = e.target.value;
      S.renderCurrentPage();
    });
    root.querySelector("#task-vfilter").addEventListener("change", (e) => {
      S.state.taskVehicleFilter = e.target.value;
      S.renderCurrentPage();
    });
    root.querySelector("#log-attempt-btn").addEventListener("click", () => S.openLogAttemptModal());
    root.querySelector("#add-task-btn").addEventListener("click", () => S.openTaskFormModal());
    if (selectedTask) {
      root.querySelector("#edit-sel-task").addEventListener("click", () => S.openTaskFormModal(selectedTask));
    }
  };
})(window.SparkL);
