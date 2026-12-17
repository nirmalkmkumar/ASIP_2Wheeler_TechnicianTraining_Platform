(function (S) {
  const pages = (S.pages = S.pages || {});

  // =========================================================================
  // 1. DASHBOARD
  // =========================================================================
  pages.dashboard = async function (root) {
    root.innerHTML = S.renderLoading("Calculating live workshop dashboard...");
    const data = await S.api("/api/dashboard");
    S.setDemoPill(data.has_demo_data);
    const s = data.summary;

    const demoNotice = data.has_demo_data
      ? `<div class="alert alert-info">
           <strong>Demonstration Mode Active:</strong> Records marked <span class="badge badge-demo">Demo Data</span> are fictional examples for testing and do not represent actual SparkL trainees, trainers, or approved programme outcomes. You can manage or clear demo data in <a href="#settings" onclick="SparkL.navigate('settings');return false;">Settings</a>.
         </div>`
      : "";

    const alertsHtml = data.alerts.length
      ? data.alerts
          .map(
            (a) => `
          <div class="alert alert-${a.severity === "warning" ? "warning" : "info"} row-wrap" style="justify-content:space-between;">
            <span>${S.esc(a.title)}</span>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('${a.action_page}')">Review →</button>
          </div>`
          )
          .join("")
      : `<div class="alert alert-success">No incomplete record alerts detected right now.</div>`;

    const modBars = data.module_progress
      .map(
        (m) => `
        <div class="stack-sm" style="gap:4px;">
          <div class="row-wrap" style="justify-content:space-between;font-size:0.86rem;">
            <span><strong>${S.esc(m.module_code)}</strong> ${S.esc(m.title)} (${m.planned_hours}h) ${S.demoBadge(m.is_demo)}</span>
            <span style="color:var(--text-secondary);">${m.completion_percentage}% (${m.completions_count} completions · ${m.quiz_attempts_count} quizzes)</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill teal" style="width:${m.completion_percentage}%"></div>
          </div>
        </div>`
      )
      .join("");

    root.innerHTML = `
      ${demoNotice}
      <div class="grid grid-4">
        <div class="stat-card accent">
          <div class="stat-label">Total Trainees</div>
          <div class="stat-value">${s.total_trainees}</div>
          <div class="stat-sub">${s.active_trainees} currently active</div>
        </div>
        <div class="stat-card teal">
          <div class="stat-label">Active Batches</div>
          <div class="stat-value">${s.active_batches}</div>
          <div class="stat-sub">Workshop cohorts in progress</div>
        </div>
        <div class="stat-card accent">
          <div class="stat-label">Active Trainers</div>
          <div class="stat-value">${s.total_trainers}</div>
          <div class="stat-sub">Supervising instructors</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">Average Attendance</div>
          <div class="stat-value">${s.average_attendance}%</div>
          <div class="stat-sub">${s.training_hours_completed} training hrs logged</div>
        </div>
        <div class="stat-card teal">
          <div class="stat-label">Training Hours Completed</div>
          <div class="stat-value">${s.training_hours_completed}h</div>
          <div class="stat-sub">From saved attendance logs</div>
        </div>
        <div class="stat-card accent">
          <div class="stat-label">Practical Assessments</div>
          <div class="stat-value">${s.practical_assessments_completed}</div>
          <div class="stat-sub">Evaluated with checklists</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">Competent Task Count</div>
          <div class="stat-value">${s.competent_task_count}</div>
          <div class="stat-sub">Unique trainee-task sign-offs</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">Awaiting Review</div>
          <div class="stat-value">${s.assessments_awaiting_review}</div>
          <div class="stat-sub">Pending or reassessment needed</div>
        </div>
      </div>

      <div class="grid grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h3 class="card-title">Training Progress by Module</h3>
              ${
                data.curriculum_stage_summary
                  ? `<div style="font-size:0.8rem;color:var(--text-muted);margin-top:2px;">Proposed ${data.curriculum_stage_summary.total_hours}h Programme · Learn: ${data.curriculum_stage_summary.learn_hours}h · Practise: ${data.curriculum_stage_summary.practise_hours}h · Prove: ${data.curriculum_stage_summary.prove_hours}h</div>`
                  : ""
              }
            </div>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('modules')">Open Curriculum</button>
          </div>
          <div class="stack-md">${modBars || '<p style="color:var(--text-muted)">No modules configured.</p>'}</div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Competency Status Distribution</h3>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('assessments')">Assessments</button>
          </div>
          ${S.renderCompetencyDonut(data.competency_distribution)}
          <hr style="border:none;border-top:1px solid var(--border);margin:16px 0;" />
          <h4 style="font-size:0.92rem;margin-bottom:10px;">Alerts &amp; Incomplete Records</h4>
          <div class="stack-sm">${alertsHtml}</div>
        </div>
      </div>

      <div class="grid grid-2">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Pending / Reassessment Queue</h3>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('assessments')">Assess Now</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Attempt</th><th>Trainee</th><th>Task</th><th>Status</th></tr></thead>
              <tbody>
                ${
                  data.pending_assessments.length
                    ? data.pending_assessments
                        .map(
                          (p) => `
                        <tr style="cursor:pointer;" onclick="SparkL.startAssessmentForAttempt(${p.id})" title="Click to assess this attempt">
                          <td><strong>${S.esc(p.attempt_id)}</strong><br><small style="color:var(--text-muted)">${S.esc(p.attempt_date)}</small></td>
                          <td>${S.esc(p.trainee_name)} ${S.demoBadge(p.is_demo)}</td>
                          <td>${S.esc(p.task_title)}</td>
                          <td>${S.statusBadge(p.assessment_status)}</td>
                        </tr>`
                        )
                        .join("")
                    : '<tr><td colspan="4" style="color:var(--text-muted)">No pending assessments.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Recent Trainee Registrations</h3>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('trainees')">All Trainees</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Trainee</th><th>Batch</th><th>Qualification</th><th>Status</th></tr></thead>
              <tbody>
                ${
                  data.recent_trainees.length
                    ? data.recent_trainees
                        .map(
                          (t) => `
                        <tr style="cursor:pointer;" onclick="SparkL.openTraineeProfile(${t.id})">
                          <td><strong>${S.esc(t.full_name)}</strong> ${S.demoBadge(t.is_demo)}<br><small style="color:var(--text-muted)">${S.esc(t.trainee_id)} · Age ${t.age}</small></td>
                          <td>${S.esc(t.batch_name || "Unassigned")}</td>
                          <td>${S.esc(t.education_qualification)}</td>
                          <td>${S.statusBadge(t.status)}</td>
                        </tr>`
                        )
                        .join("")
                    : '<tr><td colspan="4" style="color:var(--text-muted)">No trainees registered.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="grid grid-2">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Recent Attendance Records</h3>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('attendance')">Mark Attendance</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Trainee</th><th>Status</th><th>Hours</th></tr></thead>
              <tbody>
                ${
                  data.recent_attendance.length
                    ? data.recent_attendance
                        .map(
                          (a) => `
                        <tr>
                          <td>${S.esc(a.attendance_date)}</td>
                          <td>${S.esc(a.trainee_name)} ${S.demoBadge(a.is_demo)}</td>
                          <td>${S.statusBadge(a.status)}</td>
                          <td>${a.hours_attended}h</td>
                        </tr>`
                        )
                        .join("")
                    : '<tr><td colspan="4" style="color:var(--text-muted)">No attendance recorded yet.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Recent Practical Activity</h3>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('tasks')">Practical Library</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Trainee</th><th>Task</th><th>Outcome</th></tr></thead>
              <tbody>
                ${
                  data.recent_practical_activity.length
                    ? data.recent_practical_activity
                        .map(
                          (p) => `
                        <tr>
                          <td>${S.esc(p.attempt_date)}</td>
                          <td>${S.esc(p.trainee_name)} ${S.demoBadge(p.is_demo)}</td>
                          <td>${S.esc(p.task_title)} (#${p.attempt_number})</td>
                          <td>${S.statusBadge(p.assessment_status)}</td>
                        </tr>`
                        )
                        .join("")
                    : '<tr><td colspan="4" style="color:var(--text-muted)">No practical attempts logged yet.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;
  };

  // =========================================================================
  // 2. TRAINEES & 7-TAB INDIVIDUAL PROFILE
  // =========================================================================
  S.openTraineeProfile = function (traineeId, tab = "overview") {
    S.state.selectedTraineeId = traineeId;
    S.state.selectedTraineeTab = tab;
    S.navigate("trainees");
  };

  S.openTraineeFormModal = async function (existingTrainee = null, onSaved = null) {
    const { batches } = await S.api("/api/batches");
    const t = existingTrainee || {};
    const batchOpts = batches
      .filter((b) => b.status !== "Archived" || b.id === t.batch_pk)
      .map(
        (b) =>
          `<option value="${b.id}" ${Number(t.batch_pk) === b.id ? "selected" : ""}>${S.esc(b.batch_name)} (${b.active_trainees}/${b.max_capacity} active)</option>`
      )
      .join("");

    S.openModal(
      existingTrainee ? `Edit Trainee: ${existingTrainee.full_name}` : "Register New Trainee",
      `
      <form id="trainee-form" class="form-grid">
        <div class="field">
          <label>Trainee ID (Auto if blank)</label>
          <input name="trainee_id" type="text" value="${S.esc(t.trainee_id || "")}" ${existingTrainee ? "readonly" : ""} placeholder="Auto-generated e.g. TRN-2026-001" />
        </div>
        <div class="field">
          <label>Full Name *</label>
          <input name="full_name" type="text" required value="${S.esc(t.full_name || "")}" placeholder="Enter full name" />
        </div>
        <div class="field">
          <label>Age * (Target cohort 18–25)</label>
          <input name="age" type="number" min="15" max="60" required value="${S.esc(t.age || 20)}" />
        </div>
        <div class="field">
          <label>Gender (Optional)</label>
          <select name="gender">
            <option value="">Prefer not to specify</option>
            <option value="Male" ${t.gender === "Male" ? "selected" : ""}>Male</option>
            <option value="Female" ${t.gender === "Female" ? "selected" : ""}>Female</option>
            <option value="Other" ${t.gender === "Other" ? "selected" : ""}>Other</option>
          </select>
        </div>
        <div class="field">
          <label>Phone Number *</label>
          <input name="phone" type="tel" required value="${S.esc(t.phone || "")}" placeholder="+91-..." />
        </div>
        <div class="field">
          <label>Email (Optional)</label>
          <input name="email" type="email" value="${S.esc(t.email || "")}" placeholder="trainee@example.com" />
        </div>
        <div class="field">
          <label>Education Qualification *</label>
          <input name="education_qualification" type="text" required value="${S.esc(t.education_qualification || "")}" placeholder="e.g. ITI (NCVT) / Polytechnic Diploma" />
        </div>
        <div class="field">
          <label>Institution *</label>
          <input name="institution" type="text" required value="${S.esc(t.institution || "")}" placeholder="ITI or Polytechnic institution name" />
        </div>
        <div class="field">
          <label>Specialisation / Trade *</label>
          <input name="specialisation" type="text" required value="${S.esc(t.specialisation || "")}" placeholder="e.g. Electrician, Mechanic Motor Vehicle" />
        </div>
        <div class="field">
          <label>Joining Date *</label>
          <input name="joining_date" type="date" required value="${S.esc(t.joining_date || S.todayISO())}" />
        </div>
        <div class="field">
          <label>Assigned Batch</label>
          <select name="batch_pk">
            <option value="">-- Unassigned --</option>
            ${batchOpts}
          </select>
        </div>
        <div class="field">
          <label>Status *</label>
          <select name="status">
            <option value="Active" ${(t.status || "Active") === "Active" ? "selected" : ""}>Active</option>
            <option value="Completed" ${t.status === "Completed" ? "selected" : ""}>Completed</option>
            <option value="Withdrawn" ${t.status === "Withdrawn" ? "selected" : ""}>Withdrawn</option>
          </select>
        </div>
        <div class="field">
          <label>Emergency Contact (Optional)</label>
          <input name="emergency_contact" type="text" value="${S.esc(t.emergency_contact || "")}" placeholder="Name & phone" />
        </div>
        <div class="field">
          <label>Profile Photo (Optional JPG/PNG, max 5MB)</label>
          <input id="trainee-photo-input" type="file" accept="image/jpeg,image/png" />
        </div>
        <div class="field full">
          <label>Address (Optional)</label>
          <textarea name="address" placeholder="Residential address">${S.esc(t.address || "")}</textarea>
        </div>
        <div id="trainee-form-err" class="alert alert-danger full hidden"></div>
        <div class="full row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${existingTrainee ? "Save Changes" : "Register Trainee"}</button>
        </div>
      </form>
      `,
      (body) => {
        body.querySelector("#trainee-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = body.querySelector("#trainee-form-err");
          errEl.classList.add("hidden");
          const fd = new FormData(e.target);
          const payload = Object.fromEntries(fd.entries());
          try {
            const resp = existingTrainee
              ? await S.api(`/api/trainees/${existingTrainee.id}`, { method: "PUT", body: payload })
              : await S.api("/api/trainees", { method: "POST", body: payload });
            const savedId = resp.profile.trainee.id;
            const photoFile = body.querySelector("#trainee-photo-input").files[0];
            if (photoFile) {
              const pfd = new FormData();
              pfd.append("photo", photoFile);
              await S.api(`/api/trainees/${savedId}/photo`, { method: "POST", body: pfd });
            }
            S.toast(existingTrainee ? "Trainee updated." : "Trainee registered.", "success");
            S.closeModal();
            if (onSaved) onSaved(savedId);
            else S.renderCurrentPage();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      },
      true
    );
  };

  async function renderTraineeProfileView(root, traineeId) {
    root.innerHTML = S.renderLoading("Loading trainee profile...");
    const data = await S.api(`/api/trainees/${traineeId}`);
    const t = data.trainee;
    const p = data.pillars;
    const activeTab = S.state.selectedTraineeTab || "overview";

    const avatarHtml = t.profile_photo_path
      ? `<img src="/api/trainees/${t.id}/photo?t=${Date.now()}" alt="${S.esc(t.full_name)}" />`
      : S.esc(S.initials(t.full_name));

    let tabBody = "";
    if (activeTab === "overview") {
      const alertBanner = (data.alerts || []).length
        ? `<div class="alert alert-warning">
             <strong>Incomplete / Attention Items:</strong>
             <ul style="margin:4px 0 0 18px;padding:0;">
               ${data.alerts.map((al) => `<li>${S.esc(al)}</li>`).join("")}
             </ul>
           </div>`
        : "";
      tabBody = `
        ${alertBanner}
        <div class="alert alert-info">
          <strong>Independent Tracking Rule:</strong> Attendance, Learning/Quiz scores, Practical Exposure, and Competency assessments are tracked separately and never combined into one overall score.
        </div>
        <div class="grid grid-4">
          <div class="stat-card success">
            <div class="stat-label">1. Attendance</div>
            <div class="stat-value">${p.attendance.attendance_percentage}%</div>
            <div class="stat-sub">${p.attendance.days_attended} days · ${p.attendance.total_hours} hrs</div>
          </div>
          <div class="stat-card accent">
            <div class="stat-label">2. Learning</div>
            <div class="stat-value">${p.learning.lessons_completed}/${p.learning.total_lessons}</div>
            <div class="stat-sub">Lessons · ${p.learning.quizzes_passed}/${p.learning.quizzes_attempted} quizzes passed (Avg ${p.learning.average_quiz_score}%)</div>
          </div>
          <div class="stat-card teal">
            <div class="stat-label">3. Practical Exposure</div>
            <div class="stat-value">${p.practical_exposure.tasks_attempted} Tasks</div>
            <div class="stat-sub">${p.practical_exposure.total_attempts} attempts · ${p.practical_exposure.practice_hours} hrs</div>
          </div>
          <div class="stat-card warning">
            <div class="stat-label">4. Competency</div>
            <div class="stat-value">${p.competency.competent_tasks} Competent</div>
            <div class="stat-sub">${p.competency.needs_practice_tasks} needs practice · ${p.competency.reassessment_required_tasks} reassess</div>
          </div>
        </div>
        <div class="grid grid-2">
          <div class="card">
            <h3 class="card-title" style="margin-bottom:12px;">Trainee Details</h3>
            <div class="stack-sm" style="font-size:0.9rem;">
              <div><strong>Trainee ID:</strong> ${S.esc(t.trainee_id)}</div>
              <div><strong>Age / Gender:</strong> ${t.age} yrs · ${S.esc(t.gender || "Not specified")}</div>
              <div><strong>Phone:</strong> ${S.esc(t.phone)} ${t.email ? `· ${S.esc(t.email)}` : ""}</div>
              <div><strong>Education:</strong> ${S.esc(t.education_qualification)} — ${S.esc(t.institution)}</div>
              <div><strong>Specialisation:</strong> ${S.esc(t.specialisation)}</div>
              <div><strong>Assigned Batch:</strong> ${S.esc(t.batch_name || "Unassigned")}</div>
              <div><strong>Joining Date:</strong> ${S.esc(t.joining_date)}</div>
              <div><strong>Emergency Contact:</strong> ${S.esc(t.emergency_contact || "-")}</div>
              <div><strong>Address:</strong> ${S.esc(t.address || "-")}</div>
            </div>
          </div>
          <div class="card">
            <h3 class="card-title" style="margin-bottom:12px;">Chronological Activity History</h3>
            <div class="stack-sm">
              ${
                data.timeline.length
                  ? data.timeline
                      .map(
                        (item) => `
                    <div style="border-left:3px solid var(--accent);padding-left:10px;font-size:0.88rem;">
                      <div class="row-wrap" style="justify-content:space-between;">
                        <strong>${S.esc(item.summary)}</strong>
                        <span style="color:var(--text-muted);font-size:0.8rem;">${S.esc(item.date)} · ${S.esc(item.type)}</span>
                      </div>
                      ${item.detail ? `<div style="color:var(--text-secondary);font-size:0.82rem;">${S.esc(item.detail)}</div>` : ""}
                    </div>`
                      )
                      .join("")
                  : '<p style="color:var(--text-muted)">No recorded activity yet.</p>'
              }
            </div>
          </div>
        </div>`;
    } else if (activeTab === "attendance") {
      tabBody = `
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Attendance Summary: ${p.attendance.attendance_percentage}% (${p.attendance.total_hours} hrs)</h3>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('attendance')">Open Daily Register</button>
          </div>
          <div class="row-wrap" style="margin-bottom:14px;">
            <span class="badge badge-success">Present: ${p.attendance.present_days}</span>
            <span class="badge badge-warning">Late: ${p.attendance.late_days}</span>
            <span class="badge badge-warning">Half-day: ${p.attendance.half_days}</span>
            <span class="badge badge-danger">Absent: ${p.attendance.absent_days}</span>
            <span class="badge badge-neutral">Excused: ${p.attendance.excused_days}</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Batch</th><th>Status</th><th>Hours</th><th>Remarks</th><th>Updated</th></tr></thead>
              <tbody>
                ${
                  data.attendance_records.length
                    ? data.attendance_records
                        .map(
                          (a) => `<tr><td>${S.esc(a.attendance_date)}</td><td>${S.esc(a.batch_name || "-")}</td><td>${S.statusBadge(a.status)}</td><td>${a.hours_attended}h</td><td>${S.esc(a.remarks || "-")}</td><td><small>${S.esc(a.updated_at)}</small></td></tr>`
                        )
                        .join("")
                    : '<tr><td colspan="6" style="color:var(--text-muted)">No attendance records yet.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>`;
    } else if (activeTab === "learning") {
      tabBody = `
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Module Lessons (${p.learning.lessons_completed} / ${p.learning.total_lessons} completed)</h3>
            <button class="btn btn-secondary btn-sm" onclick="SparkL.navigate('modules')">Open Learning Modules</button>
          </div>
          <div class="stack-md">
            ${data.modules_learning
              .map(
                (m) => `
              <div style="border:1px solid var(--border);border-radius:8px;padding:12px;">
                <div class="row-wrap" style="justify-content:space-between;margin-bottom:8px;">
                  <strong>${S.esc(m.module_code)} · ${S.esc(m.title)}</strong>
                  <span class="badge badge-info">${m.completed_count}/${m.lessons.length} lessons</span>
                </div>
                <div class="stack-sm">
                  ${m.lessons
                    .map(
                      (l) => `
                    <label class="row-wrap" style="cursor:pointer;font-size:0.9rem;">
                      <input type="checkbox" ${l.completed ? "checked" : ""} onchange="SparkL.toggleTraineeLesson(${t.id}, ${l.id}, this.checked)" />
                      <span>${S.esc(l.title)} (${l.duration_minutes} min)</span>
                      ${l.completed ? `<small style="color:var(--success)">Completed</small>` : ""}
                    </label>`
                    )
                    .join("")}
                </div>
              </div>`
              )
              .join("")}
          </div>
        </div>
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Quiz Results (Knowledge Check Only)</h3>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Module</th><th>Quiz</th><th>Attempt #</th><th>Score</th><th>Result</th><th>Review</th></tr></thead>
              <tbody>
                ${
                  data.quiz_attempts.length
                    ? data.quiz_attempts
                        .map(
                          (q, qIdx) => `<tr><td>${S.esc(q.attempt_date)}</td><td>${S.esc(q.module_code)}</td><td>${S.esc(q.quiz_title)}</td><td>#${q.attempt_number}</td><td><strong>${q.score}%</strong> (${q.correct_count}/${q.total_questions})</td><td>${S.statusBadge(q.passed ? "Passed" : "Not Passed")}</td><td><button class="btn btn-secondary btn-sm" data-view-qattempt="${qIdx}">View Answers</button></td></tr>`
                        )
                        .join("")
                    : '<tr><td colspan="7" style="color:var(--text-muted)">No quiz attempts recorded.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>`;
    } else if (activeTab === "practical") {
      tabBody = `
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Practical Task Attempts (${data.practice_attempts.length})</h3>
            <button class="btn btn-primary btn-sm" onclick="SparkL.openLogAttemptModal(${t.id})">+ Log Practice Attempt</button>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Attempt</th><th>Date</th><th>Task</th><th>Trainer</th><th>Duration</th><th>Status</th><th>Photos</th></tr></thead>
              <tbody>
                ${
                  data.practice_attempts.length
                    ? data.practice_attempts
                        .map(
                          (pa) => `
                        <tr>
                          <td><strong>${S.esc(pa.attempt_id)}</strong><br><small>Attempt #${pa.attempt_number}</small></td>
                          <td>${S.esc(pa.attempt_date)}</td>
                          <td>${S.esc(pa.task_id)} ${S.esc(pa.task_title)}<br><small style="color:var(--text-secondary)">${S.esc(pa.work_performed)}</small></td>
                          <td>${S.esc(pa.trainer_name || "-")}</td>
                          <td>${pa.duration_minutes}m</td>
                          <td>${S.statusBadge(pa.assessment_status)}</td>
                          <td>${pa.photo_count}</td>
                        </tr>`
                        )
                        .join("")
                    : '<tr><td colspan="7" style="color:var(--text-muted)">No practice attempts logged yet.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>`;
    } else if (activeTab === "assessments") {
      tabBody = `
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Practical Assessment History (${data.assessments.length})</h3>
            <button class="btn btn-primary btn-sm" onclick="SparkL.navigate('assessments')">Conduct Assessment</button>
          </div>
          <div class="stack-md">
            ${
              data.assessments.length
                ? data.assessments
                    .map(
                      (a) => `
                  <div style="border:1px solid var(--border);border-radius:8px;padding:14px;">
                    <div class="row-wrap" style="justify-content:space-between;margin-bottom:8px;">
                      <div>
                        <strong>${S.esc(a.assessment_id)}</strong> · ${S.esc(a.task_id)} ${S.esc(a.task_title)} (Attempt #${a.attempt_number})
                        <div style="font-size:0.83rem;color:var(--text-muted);">Date: ${S.esc(a.assessment_date)} · Trainer: ${S.esc(a.trainer_name)}</div>
                      </div>
                      <div class="row-wrap">
                        ${S.statusBadge(a.overall_result)}
                        <span class="badge ${a.safety_passed ? "badge-success" : "badge-danger"}">Safety: ${a.safety_passed ? "Pass" : "Fail"}</span>
                      </div>
                    </div>
                    <div class="table-wrap">
                      <table>
                        <thead><tr><th>Criterion</th><th>Flags</th><th>Result</th></tr></thead>
                        <tbody>
                          ${a.criteria_results
                            .map(
                              (c) => `<tr><td>${S.esc(c.criterion_text)}</td><td>${c.is_safety_critical ? '<span class="badge badge-danger">Safety-Critical</span>' : c.is_mandatory ? '<span class="badge badge-info">Mandatory</span>' : '<span class="badge badge-neutral">Optional</span>'}</td><td>${S.statusBadge(c.result === "Pass" ? "Competent" : c.result)}</td></tr>`
                            )
                            .join("")}
                        </tbody>
                      </table>
                    </div>
                  </div>`
                    )
                    .join("")
                : '<p style="color:var(--text-muted)">No practical assessments recorded yet.</p>'
            }
          </div>
        </div>`;
    } else if (activeTab === "gallery") {
      tabBody = `
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Evidence Gallery (${data.evidence_photos.length} photos)</h3>
            <button class="btn btn-primary btn-sm" onclick="SparkL.openPhotoUploadModal(${t.id})">+ Upload / Capture Photo</button>
          </div>
          ${
            data.evidence_photos.length
              ? `<div class="photo-grid">
                  ${data.evidence_photos
                    .map(
                      (ep) => `
                    <div class="photo-card" onclick="SparkL.openPhotoViewer(${ep.id})">
                      <img class="photo-thumb" src="/api/photos/${ep.id}/file" alt="${S.esc(ep.caption || ep.original_filename)}" />
                      <div class="photo-body">
                        <div class="row-wrap" style="justify-content:space-between;">
                          <strong>${S.esc(ep.photo_id)}</strong>
                          ${S.demoBadge(ep.is_demo)}
                        </div>
                        <div style="font-size:0.85rem;">${S.esc(ep.task_title || "General Evidence")}</div>
                        <div style="font-size:0.82rem;color:var(--text-secondary);">${S.esc(ep.caption || ep.original_filename)}</div>
                        <div style="font-size:0.78rem;color:var(--text-muted);">${S.esc(ep.upload_date)}</div>
                      </div>
                    </div>`
                    )
                    .join("")}
                </div>`
              : '<div class="empty-state">No evidence photos attached to this trainee yet.</div>'
          }
        </div>`;
    } else if (activeTab === "feedback") {
      tabBody = `
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Trainer Observations &amp; Feedback History</h3>
          </div>
          <div class="stack-md">
            ${
              data.feedback_history.length
                ? data.feedback_history
                    .map(
                      (fb) => `
                  <div style="border:1px solid var(--border);border-radius:8px;padding:14px;">
                    <div class="row-wrap" style="justify-content:space-between;margin-bottom:8px;">
                      <strong>${S.esc(fb.task_title)} (${S.esc(fb.assessment_id)})</strong>
                      <div class="row-wrap">${S.statusBadge(fb.overall_result)} <span style="font-size:0.82rem;color:var(--text-muted);">${S.esc(fb.assessment_date)} · ${S.esc(fb.trainer_name)}</span></div>
                    </div>
                    <div class="grid grid-2" style="font-size:0.88rem;">
                      <div><strong>What went well:</strong> ${S.esc(fb.what_went_well || "-")}</div>
                      <div><strong>Needs improvement:</strong> ${S.esc(fb.needs_improvement || "-")}</div>
                      <div><strong>Safety observations:</strong> ${S.esc(fb.safety_observations || "-")}</div>
                      <div><strong>Mistakes / difficulties:</strong> ${S.esc(fb.mistakes_difficulties || "-")}</div>
                      <div><strong>Recommended practice:</strong> ${S.esc(fb.recommended_practice || "-")}</div>
                      <div><strong>Next assessment recommendation:</strong> ${S.esc(fb.next_assessment_recommendation || "-")}</div>
                    </div>
                  </div>`
                    )
                    .join("")
                : '<p style="color:var(--text-muted)">No trainer feedback recorded yet.</p>'
            }
          </div>
        </div>`;
    }

    const tabs = [
      ["overview", "1. Overview"],
      ["attendance", "2. Attendance"],
      ["learning", "3. Learning"],
      ["practical", "4. Practical Tasks"],
      ["assessments", "5. Assessments"],
      ["gallery", "6. Evidence Gallery"],
      ["feedback", "7. Trainer Feedback"],
    ];

    root.innerHTML = `
      <div class="card">
        <div class="row-wrap" style="justify-content:space-between;">
          <div class="row-wrap" style="gap:16px;">
            <div class="avatar-circle">${avatarHtml}</div>
            <div>
              <div class="row-wrap">
                <h2 style="font-size:1.25rem;">${S.esc(t.full_name)}</h2>
                ${S.statusBadge(t.status)}
                ${S.demoBadge(t.is_demo)}
              </div>
              <div style="font-size:0.88rem;color:var(--text-secondary);">
                ${S.esc(t.trainee_id)} · ${S.esc(t.education_qualification)} · Batch: <strong>${S.esc(t.batch_name || "Unassigned")}</strong>
              </div>
            </div>
          </div>
          <div class="row-wrap">
            <button class="btn btn-secondary btn-sm" onclick="SparkL.state.selectedTraineeId=null;SparkL.navigate('trainees')">← Back to List</button>
            <button class="btn btn-secondary btn-sm" onclick='SparkL.editTraineeById(${t.id})'>Edit Profile</button>
            <a class="btn btn-primary btn-sm" href="/api/reports?type=individual_trainee&trainee_pk=${t.id}&format=pdf" target="_blank">Download PDF Report</a>
          </div>
        </div>
        <div class="tabs" style="margin-top:16px;">
          ${tabs
            .map(
              ([key, label]) =>
                `<button class="tab-btn ${activeTab === key ? "active" : ""}" onclick="SparkL.openTraineeProfile(${t.id}, '${key}')">${label}</button>`
            )
            .join("")}
        </div>
      </div>
      ${tabBody}
    `;

    root.querySelectorAll("[data-view-qattempt]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const qa = data.quiz_attempts[Number(btn.dataset.viewQattempt)];
        if (!qa) return;
        S.openModal(
          `${qa.quiz_title} — Attempt #${qa.attempt_number} (${qa.score}%)`,
          `
          <div class="alert ${qa.passed ? "alert-success" : "alert-warning"}">
            Score: <strong>${qa.score}%</strong> (${qa.correct_count}/${qa.total_questions}) · ${qa.passed ? "Passed" : "Not Passed"} · Date: ${S.esc(qa.attempt_date)}
          </div>
          <div class="stack-sm">
            ${(qa.question_breakdown || [])
              .map(
                (qb, i) => `
              <div style="border:1px solid var(--border);border-radius:8px;padding:12px;">
                <div style="font-weight:600;">Q${i + 1}. ${S.esc(qb.question_text)}</div>
                <div style="font-size:0.86rem;margin-top:4px;">
                  <strong>Given:</strong> ${S.esc(qb.given_answer || "(No answer)")} ·
                  <span style="color:${qb.is_correct ? "var(--success)" : "var(--danger)"};font-weight:700;">${qb.is_correct ? "✓ Correct" : `✗ Expected: ${S.esc(qb.correct_answer)}`}</span>
                </div>
                ${qb.explanation ? `<div style="font-size:0.83rem;color:var(--text-secondary);margin-top:4px;">${S.esc(qb.explanation)}</div>` : ""}
              </div>`
              )
              .join("")}
          </div>`
        );
      });
    });
  }

  S.toggleTraineeLesson = async function (traineePk, lessonPk, completed) {
    try {
      await S.api(`/api/lessons/${lessonPk}/complete`, {
        method: "POST",
        body: { trainee_pk: traineePk, completed },
      });
      S.toast(completed ? "Lesson marked completed." : "Lesson completion removed.", "success");
      S.renderCurrentPage();
    } catch (err) {
      S.toast(err.message, "error");
    }
  };

  S.editTraineeById = async function (traineeId) {
    const data = await S.api(`/api/trainees/${traineeId}`);
    S.openTraineeFormModal(data.trainee, () => S.renderCurrentPage());
  };

  S.archiveTrainee = async function (traineeId, archiveFlag) {
    await S.api(`/api/trainees/${traineeId}`, {
      method: "PUT",
      body: { is_archived: archiveFlag ? 1 : 0 },
    });
    S.toast(archiveFlag ? "Trainee archived (historical records preserved)." : "Trainee restored.", "success");
    S.renderCurrentPage();
  };

  pages.trainees = async function (root) {
    if (S.state.selectedTraineeId) {
      await renderTraineeProfileView(root, S.state.selectedTraineeId);
      return;
    }

    root.innerHTML = S.renderLoading("Loading trainees...");
    const [{ batches }, initData] = await Promise.all([
      S.api("/api/batches"),
      S.api("/api/trainees"),
    ]);

    let filters = { search: "", batch_pk: "", status: "", sort: "created_desc", include_archived: "0" };

    const renderList = (trainees) => {
      const tbody = root.querySelector("#trainees-tbody");
      if (!tbody) return;
      if (!trainees.length) {
        tbody.innerHTML = '<tr><td colspan="7" style="color:var(--text-muted);text-align:center;padding:24px;">No trainees match the current filters.</td></tr>';
        return;
      }
      tbody.innerHTML = trainees
        .map(
          (t) => `
          <tr>
            <td>
              <strong>${S.esc(t.full_name)}</strong> ${S.demoBadge(t.is_demo)}
              <div style="font-size:0.8rem;color:var(--text-muted);">${S.esc(t.trainee_id)} · Age ${t.age} · ${S.esc(t.phone)}</div>
            </td>
            <td>${S.esc(t.education_qualification)}<br><small style="color:var(--text-muted)">${S.esc(t.specialisation)}</small></td>
            <td>${S.esc(t.batch_name || "Unassigned")}</td>
            <td>${t.attendance_summary.attendance_percentage}% <small style="color:var(--text-muted)">(${t.attendance_summary.total_hours}h)</small></td>
            <td>${t.competent_tasks} competent · ${t.attempts_count} attempts</td>
            <td>${S.statusBadge(t.is_archived ? "Archived" : t.status)}</td>
            <td>
              <div class="row-wrap">
                <button class="btn btn-primary btn-sm" onclick="SparkL.openTraineeProfile(${t.id})">Profile</button>
                <button class="btn btn-secondary btn-sm" onclick="SparkL.editTraineeById(${t.id})">Edit</button>
                <button class="btn btn-secondary btn-sm" onclick="SparkL.archiveTrainee(${t.id}, ${t.is_archived ? "false" : "true"})">${t.is_archived ? "Restore" : "Archive"}</button>
              </div>
            </td>
          </tr>`
        )
        .join("");
    };

    const reload = async () => {
      const qs = new URLSearchParams(filters).toString();
      const res = await S.api(`/api/trainees?${qs}`);
      renderList(res.trainees);
    };

    root.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div class="filters-row">
            <div class="field" style="flex:1;min-width:200px;">
              <label>Search Name / ID / Phone</label>
              <input id="tr-search" type="text" placeholder="Search trainee..." />
            </div>
            <div class="field">
              <label>Batch</label>
              <select id="tr-batch">
                <option value="">All Batches</option>
                ${batches.map((b) => `<option value="${b.id}">${S.esc(b.batch_name)}</option>`).join("")}
              </select>
            </div>
            <div class="field">
              <label>Status</label>
              <select id="tr-status">
                <option value="">All Statuses</option>
                <option value="Active">Active</option>
                <option value="Completed">Completed</option>
                <option value="Withdrawn">Withdrawn</option>
              </select>
            </div>
            <div class="field">
              <label>Sort By</label>
              <select id="tr-sort">
                <option value="created_desc">Newest First</option>
                <option value="name_asc">Name (A–Z)</option>
                <option value="id_asc">Trainee ID</option>
                <option value="joining_desc">Joining Date</option>
              </select>
            </div>
            <div class="field" style="min-width:120px;">
              <label>Archived</label>
              <select id="tr-arch">
                <option value="0">Hide Archived</option>
                <option value="1">Include Archived</option>
              </select>
            </div>
          </div>
          <button id="add-trainee-btn" class="btn btn-primary">+ Register Trainee</button>
        </div>
      </div>

      <div class="card">
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Trainee</th>
                <th>Qualification &amp; Trade</th>
                <th>Batch</th>
                <th>Attendance</th>
                <th>Practical</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody id="trainees-tbody"></tbody>
          </table>
        </div>
      </div>
    `;

    renderList(initData.trainees);
    root.querySelector("#add-trainee-btn").addEventListener("click", () => S.openTraineeFormModal(null, () => reload()));
    root.querySelector("#tr-search").addEventListener("input", (e) => {
      filters.search = e.target.value;
      reload();
    });
    root.querySelector("#tr-batch").addEventListener("change", (e) => {
      filters.batch_pk = e.target.value;
      reload();
    });
    root.querySelector("#tr-status").addEventListener("change", (e) => {
      filters.status = e.target.value;
      reload();
    });
    root.querySelector("#tr-sort").addEventListener("change", (e) => {
      filters.sort = e.target.value;
      reload();
    });
    root.querySelector("#tr-arch").addEventListener("change", (e) => {
      filters.include_archived = e.target.value;
      reload();
    });
  };

  // =========================================================================
  // 3. BATCHES
  // =========================================================================
  S.openBatchFormModal = async function (existingBatch = null) {
    const { trainers } = await S.api("/api/trainers");
    const b = existingBatch || {};
    const selectedTrainerIds = new Set(b.trainer_pks || []);

    S.openModal(
      existingBatch ? `Edit Batch: ${existingBatch.batch_name}` : "Create Training Batch",
      `
      <form id="batch-form" class="form-grid">
        <div class="field">
          <label>Batch ID (Auto if blank)</label>
          <input name="batch_id" type="text" value="${S.esc(b.batch_id || "")}" ${existingBatch ? "readonly" : ""} placeholder="Auto e.g. BAT-2026-01" />
        </div>
        <div class="field">
          <label>Batch Name *</label>
          <input name="batch_name" type="text" required value="${S.esc(b.batch_name || "")}" placeholder="e.g. Batch 02 – Petrol & EV Servicing" />
        </div>
        <div class="field">
          <label>Start Date *</label>
          <input name="start_date" type="date" required value="${S.esc(b.start_date || S.todayISO())}" />
        </div>
        <div class="field">
          <label>End Date *</label>
          <input name="end_date" type="date" required value="${S.esc(b.end_date || S.todayISO())}" />
        </div>
        <div class="field">
          <label>Maximum Capacity * (Default 20)</label>
          <input name="max_capacity" type="number" min="1" max="200" required value="${S.esc(b.max_capacity || 20)}" />
        </div>
        <div class="field">
          <label>Status *</label>
          <select name="status">
            ${["Planned", "Active", "Completed", "Archived"]
              .map((st) => `<option value="${st}" ${(b.status || "Active") === st ? "selected" : ""}>${st}</option>`)
              .join("")}
          </select>
        </div>
        <div class="field full">
          <label>Assigned Trainers</label>
          <div class="row-wrap" style="border:1px solid var(--border);padding:10px;border-radius:6px;">
            ${
              trainers.length
                ? trainers
                    .map(
                      (tr) => `
                  <label class="row-wrap" style="gap:6px;font-weight:500;cursor:pointer;margin-right:12px;">
                    <input type="checkbox" name="trainer_pks" value="${tr.id}" ${selectedTrainerIds.has(tr.id) ? "checked" : ""} />
                    <span>${S.esc(tr.full_name)} (${S.esc(tr.status)})</span>
                  </label>`
                    )
                    .join("")
                : '<span style="color:var(--text-muted)">No trainers created yet.</span>'
            }
          </div>
        </div>
        <div class="field full">
          <label>Notes</label>
          <textarea name="notes" placeholder="Schedule notes, workshop bay allocation, cohort details">${S.esc(b.notes || "")}</textarea>
        </div>
        <div id="batch-form-err" class="alert alert-danger full hidden"></div>
        <div class="full row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${existingBatch ? "Save Batch" : "Create Batch"}</button>
        </div>
      </form>
      `,
      (body) => {
        body.querySelector("#batch-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = body.querySelector("#batch-form-err");
          errEl.classList.add("hidden");
          const fd = new FormData(e.target);
          const payload = {
            batch_id: fd.get("batch_id"),
            batch_name: fd.get("batch_name"),
            start_date: fd.get("start_date"),
            end_date: fd.get("end_date"),
            max_capacity: Number(fd.get("max_capacity")),
            status: fd.get("status"),
            notes: fd.get("notes"),
            trainer_pks: fd.getAll("trainer_pks").map(Number),
          };
          try {
            if (existingBatch) {
              await S.api(`/api/batches/${existingBatch.id}`, { method: "PUT", body: payload });
              S.toast("Batch updated.", "success");
            } else {
              await S.api("/api/batches", { method: "POST", body: payload });
              S.toast("Batch created.", "success");
            }
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  };

  S.openBatchDetail = function (batchId) {
    S.state.selectedBatchId = batchId;
    S.navigate("batches");
  };

  async function renderBatchDetailView(root, batchId) {
    root.innerHTML = S.renderLoading("Loading batch details...");
    const [batch, allTraineesRes] = await Promise.all([
      S.api(`/api/batches/${batchId}`),
      S.api("/api/trainees"),
    ]);
    const assignable = allTraineesRes.trainees.filter((t) => Number(t.batch_pk) !== batch.id && t.status === "Active");

    root.innerHTML = `
      <div class="card">
        <div class="row-wrap" style="justify-content:space-between;">
          <div>
            <div class="row-wrap">
              <h2 style="font-size:1.25rem;">${S.esc(batch.batch_name)}</h2>
              ${S.statusBadge(batch.status)}
              ${S.demoBadge(batch.is_demo)}
            </div>
            <div style="font-size:0.88rem;color:var(--text-secondary);">
              ${S.esc(batch.batch_id)} · ${S.esc(batch.start_date)} to ${S.esc(batch.end_date)} · Capacity: <strong>${batch.active_trainees} / ${batch.max_capacity} active trainees</strong>
            </div>
          </div>
          <div class="row-wrap">
            <button class="btn btn-secondary btn-sm" onclick="SparkL.state.selectedBatchId=null;SparkL.navigate('batches')">← All Batches</button>
            <button class="btn btn-secondary btn-sm" id="edit-this-batch">Edit Batch</button>
            <a class="btn btn-primary btn-sm" href="/api/reports?type=batch_summary&batch_pk=${batch.id}&format=pdf" target="_blank">Download PDF Summary</a>
          </div>
        </div>
        ${batch.notes ? `<p style="margin-top:10px;font-size:0.9rem;color:var(--text-secondary);">${S.esc(batch.notes)}</p>` : ""}
      </div>

      <div class="grid grid-4">
        <div class="stat-card accent"><div class="stat-label">Enrolled Trainees</div><div class="stat-value">${batch.active_trainees} / ${batch.max_capacity}</div><div class="stat-sub">${batch.total_trainees} total assigned</div></div>
        <div class="stat-card success"><div class="stat-label">Batch Attendance</div><div class="stat-value">${batch.attendance_percentage}%</div><div class="stat-sub">${batch.total_training_hours} training hours</div></div>
        <div class="stat-card teal"><div class="stat-label">Assigned Trainers</div><div class="stat-value">${batch.trainers.length}</div><div class="stat-sub">${S.esc(batch.trainers.map((t) => t.full_name).join(", ") || "None")}</div></div>
        <div class="stat-card success"><div class="stat-label">Competent Sign-offs</div><div class="stat-value">${batch.competent_assessments}</div><div class="stat-sub">${batch.assessments.length} total assessments</div></div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Batch Trainees &amp; Progress</h3>
          <div class="row-wrap">
            <select id="assign-trainee-select" style="width:auto;min-width:220px;">
              <option value="">-- Select trainee to add --</option>
              ${assignable.map((t) => `<option value="${t.id}">${S.esc(t.trainee_id)} · ${S.esc(t.full_name)}</option>`).join("")}
            </select>
            <button id="assign-trainee-btn" class="btn btn-primary btn-sm">Add to Batch</button>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Trainee</th><th>Status</th><th>Attendance</th><th>Hours</th><th>Lessons</th><th>Practical</th><th>Actions</th></tr></thead>
            <tbody>
              ${
                batch.trainees.length
                  ? batch.trainees
                      .map(
                        (tr) => `
                      <tr>
                        <td><strong>${S.esc(tr.full_name)}</strong> ${S.demoBadge(tr.is_demo)}<br><small>${S.esc(tr.trainee_id)}</small></td>
                        <td>${S.statusBadge(tr.status)}</td>
                        <td>${tr.attendance.attendance_percentage}%</td>
                        <td>${tr.attendance.total_hours}h</td>
                        <td>${tr.lessons_completed}/${tr.total_lessons}</td>
                        <td>${tr.competent_tasks} competent · ${tr.attempts_count} attempts</td>
                        <td>
                          <div class="row-wrap">
                            <button class="btn btn-secondary btn-sm" onclick="SparkL.openTraineeProfile(${tr.id})">Profile</button>
                            <button class="btn btn-secondary btn-sm" onclick="SparkL.removeTraineeFromBatch(${batch.id}, ${tr.id})">Remove</button>
                          </div>
                        </td>
                      </tr>`
                      )
                      .join("")
                  : '<tr><td colspan="7" style="color:var(--text-muted)">No trainees in this batch yet.</td></tr>'
              }
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid grid-2">
        <div class="card">
          <h3 class="card-title" style="margin-bottom:12px;">Batch Attendance History</h3>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Present</th><th>Late/Half</th><th>Absent</th><th>Hours</th></tr></thead>
              <tbody>
                ${
                  batch.daily_attendance.length
                    ? batch.daily_attendance
                        .map(
                          (d) => `<tr><td>${S.esc(d.attendance_date)}</td><td>${d.present_count}</td><td>${d.late_count + d.half_day_count}</td><td>${d.absent_count}</td><td>${d.total_hours}h</td></tr>`
                        )
                        .join("")
                    : '<tr><td colspan="5" style="color:var(--text-muted)">No attendance logged for this batch.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <h3 class="card-title" style="margin-bottom:12px;">Batch Assessment Results</h3>
          <div class="table-wrap">
            <table>
              <thead><tr><th>Date</th><th>Trainee</th><th>Task</th><th>Trainer</th><th>Result</th></tr></thead>
              <tbody>
                ${
                  batch.assessments.length
                    ? batch.assessments
                        .map(
                          (a) => `<tr><td>${S.esc(a.assessment_date)}</td><td>${S.esc(a.trainee_name)}</td><td>${S.esc(a.task_title)}</td><td>${S.esc(a.trainer_name)}</td><td>${S.statusBadge(a.overall_result)}</td></tr>`
                        )
                        .join("")
                    : '<tr><td colspan="5" style="color:var(--text-muted)">No assessments yet.</td></tr>'
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    `;

    root.querySelector("#edit-this-batch").addEventListener("click", () => S.openBatchFormModal(batch));
    root.querySelector("#assign-trainee-btn").addEventListener("click", async () => {
      const sel = root.querySelector("#assign-trainee-select").value;
      if (!sel) {
        S.toast("Please select a trainee first.", "error");
        return;
      }
      try {
        await S.api(`/api/batches/${batch.id}/trainees`, {
          method: "POST",
          body: { trainee_pk: Number(sel), assign: true },
        });
        S.toast("Trainee added to batch.", "success");
        S.renderCurrentPage();
      } catch (err) {
        S.toast(err.message, "error");
      }
    });
  }

  S.removeTraineeFromBatch = async function (batchId, traineeId) {
    try {
      await S.api(`/api/batches/${batchId}/trainees`, {
        method: "POST",
        body: { trainee_pk: traineeId, assign: false },
      });
      S.toast("Trainee removed from batch.", "success");
      S.renderCurrentPage();
    } catch (err) {
      S.toast(err.message, "error");
    }
  };

  pages.batches = async function (root) {
    if (S.state.selectedBatchId) {
      await renderBatchDetailView(root, S.state.selectedBatchId);
      return;
    }
    root.innerHTML = S.renderLoading("Loading training batches...");
    const { batches } = await S.api("/api/batches");

    root.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div>
            <h3 class="card-title">Training Batches</h3>
            <p style="font-size:0.85rem;color:var(--text-muted);">Standard batch capacity is capped at 20 active trainees unless explicitly updated by an administrator.</p>
          </div>
          <button id="create-batch-btn" class="btn btn-primary">+ Create Batch</button>
        </div>
      </div>

      <div class="grid grid-3">
        ${
          batches.length
            ? batches
                .map(
                  (b) => `
              <div class="card stack-md">
                <div class="row-wrap" style="justify-content:space-between;">
                  <span style="font-size:0.8rem;font-weight:700;color:var(--text-muted);">${S.esc(b.batch_id)}</span>
                  <div class="row-wrap">${S.statusBadge(b.status)} ${S.demoBadge(b.is_demo)}</div>
                </div>
                <div>
                  <h3 style="font-size:1.05rem;">${S.esc(b.batch_name)}</h3>
                  <div style="font-size:0.84rem;color:var(--text-secondary);margin-top:4px;">${S.esc(b.start_date)} to ${S.esc(b.end_date)}</div>
                </div>
                <div class="stack-sm" style="gap:5px;">
                  <div class="row-wrap" style="justify-content:space-between;font-size:0.85rem;">
                    <span>Capacity</span>
                    <strong>${b.active_trainees} / ${b.max_capacity} active</strong>
                  </div>
                  <div class="progress-track">
                    <div class="progress-fill ${b.active_trainees >= b.max_capacity ? "warning" : ""}" style="width:${Math.min(100, Math.round((b.active_trainees / b.max_capacity) * 100))}%"></div>
                  </div>
                </div>
                <div style="font-size:0.84rem;color:var(--text-secondary);">
                  <div><strong>Trainers:</strong> ${S.esc(b.trainers.map((t) => t.full_name).join(", ") || "Not assigned")}</div>
                  <div><strong>Attendance:</strong> ${b.attendance_percentage}% · ${b.total_training_hours}h · ${b.competent_assessments} competent sign-offs</div>
                </div>
                <div class="row-wrap" style="margin-top:auto;">
                  <button class="btn btn-primary btn-sm" onclick="SparkL.openBatchDetail(${b.id})">View Batch</button>
                  <button class="btn btn-secondary btn-sm" onclick='SparkL.editBatchById(${b.id})'>Edit</button>
                </div>
              </div>`
                )
                .join("")
            : '<div class="empty-state">No training batches created yet.</div>'
        }
      </div>
    `;
    root.querySelector("#create-batch-btn").addEventListener("click", () => S.openBatchFormModal());
  };

  S.editBatchById = async function (batchId) {
    const batch = await S.api(`/api/batches/${batchId}`);
    S.openBatchFormModal(batch);
  };

  // =========================================================================
  // 4. TRAINERS
  // =========================================================================
  S.openTrainerFormModal = function (existing = null) {
    const t = existing || {};
    S.openModal(
      existing ? `Edit Trainer: ${existing.full_name}` : "Add Trainer Record",
      `
      <form id="trainer-form" class="form-grid">
        <div class="field">
          <label>Trainer ID (Auto if blank)</label>
          <input name="trainer_id" type="text" value="${S.esc(t.trainer_id || "")}" ${existing ? "readonly" : ""} placeholder="Auto e.g. TNR-001" />
        </div>
        <div class="field">
          <label>Full Name *</label>
          <input name="full_name" type="text" required value="${S.esc(t.full_name || "")}" placeholder="Trainer full name" />
        </div>
        <div class="field">
          <label>Phone</label>
          <input name="phone" type="tel" value="${S.esc(t.phone || "")}" placeholder="+91-..." />
        </div>
        <div class="field">
          <label>Email</label>
          <input name="email" type="email" value="${S.esc(t.email || "")}" placeholder="trainer@example.com" />
        </div>
        <div class="field">
          <label>Specialisation</label>
          <input name="specialisation" type="text" value="${S.esc(t.specialisation || "")}" placeholder="e.g. Petrol Servicing, EV Safety" />
        </div>
        <div class="field">
          <label>Status *</label>
          <select name="status">
            <option value="Active" ${(t.status || "Active") === "Active" ? "selected" : ""}>Active</option>
            <option value="Inactive" ${t.status === "Inactive" ? "selected" : ""}>Inactive</option>
          </select>
        </div>
        <div class="field full">
          <label>Relevant Experience</label>
          <input name="experience" type="text" value="${S.esc(t.experience || "")}" placeholder="Workshop and instructional background" />
        </div>
        <div class="field full">
          <label>Notes</label>
          <textarea name="notes">${S.esc(t.notes || "")}</textarea>
        </div>
        <div id="trainer-err" class="alert alert-danger full hidden"></div>
        <div class="full row-wrap" style="justify-content:flex-end;">
          <button type="button" class="btn btn-secondary" onclick="SparkL.closeModal()">Cancel</button>
          <button type="submit" class="btn btn-primary">${existing ? "Save Trainer" : "Create Trainer"}</button>
        </div>
      </form>
      `,
      (body) => {
        body.querySelector("#trainer-form").addEventListener("submit", async (e) => {
          e.preventDefault();
          const errEl = body.querySelector("#trainer-err");
          errEl.classList.add("hidden");
          const payload = Object.fromEntries(new FormData(e.target).entries());
          try {
            if (existing) {
              await S.api(`/api/trainers/${existing.id}`, { method: "PUT", body: payload });
              S.toast("Trainer updated.", "success");
            } else {
              await S.api("/api/trainers", { method: "POST", body: payload });
              S.toast("Trainer added.", "success");
            }
            S.closeModal();
            S.renderCurrentPage();
          } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.remove("hidden");
          }
        });
      }
    );
  };

  pages.trainers = async function (root) {
    root.innerHTML = S.renderLoading("Loading trainers...");
    const { trainers } = await S.api("/api/trainers");

    root.innerHTML = `
      <div class="card">
        <div class="toolbar">
          <div>
            <h3 class="card-title">Trainer Directory</h3>
            <p style="font-size:0.85rem;color:var(--text-muted);">Trainers do not log in directly in v1; their records are linked to supervised practical attempts and assessments.</p>
          </div>
          <button id="add-trainer-btn" class="btn btn-primary">+ Add Trainer</button>
        </div>
      </div>

      <div class="card">
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Trainer</th>
                <th>Contact</th>
                <th>Specialisation &amp; Experience</th>
                <th>Assigned Batches</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${
                trainers.length
                  ? trainers
                      .map(
                        (t) => `
                      <tr>
                        <td><strong>${S.esc(t.full_name)}</strong> ${S.demoBadge(t.is_demo)}<br><small style="color:var(--text-muted)">${S.esc(t.trainer_id)}</small></td>
                        <td>${S.esc(t.phone || "-")}<br><small style="color:var(--text-muted)">${S.esc(t.email || "")}</small></td>
                        <td>${S.esc(t.specialisation || "-")}<br><small style="color:var(--text-muted)">${S.esc(t.experience || "")}</small></td>
                        <td>${S.esc(t.assigned_batches.map((b) => b.batch_name).join(", ") || "None")}</td>
                        <td>${S.statusBadge(t.status)}</td>
                        <td>
                          <div class="row-wrap">
                            <button class="btn btn-secondary btn-sm" data-edit-trainer="${t.id}">Edit</button>
                            <button class="btn btn-secondary btn-sm" data-arch-trainer="${t.id}">Archive</button>
                          </div>
                        </td>
                      </tr>`
                      )
                      .join("")
                  : '<tr><td colspan="6" style="color:var(--text-muted)">No trainer records yet.</td></tr>'
              }
            </tbody>
          </table>
        </div>
      </div>
    `;

    root.querySelector("#add-trainer-btn").addEventListener("click", () => S.openTrainerFormModal());
    root.querySelectorAll("[data-edit-trainer]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const t = trainers.find((x) => x.id === Number(btn.dataset.editTrainer));
        S.openTrainerFormModal(t);
      });
    });
    root.querySelectorAll("[data-arch-trainer]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await S.api(`/api/trainers/${btn.dataset.archTrainer}`, {
          method: "PUT",
          body: { is_archived: 1 },
        });
        S.toast("Trainer archived.", "success");
        S.renderCurrentPage();
      });
    });
  };
})(window.SparkL);
