import http.cookiejar
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

# Point SparkL to an isolated temporary data directory BEFORE importing app modules
TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="sparkl_test_"))
os.environ["SPARKL_DATA_DIR"] = str(TEST_DATA_DIR)
os.environ["SPARKL_DB_PATH"] = str(TEST_DATA_DIR / "test_sparkl.db")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import config  # noqa: E402
import server  # noqa: E402
from seed_data import _generate_demo_diagram_png  # noqa: E402


class SparkLIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        server.bootstrap_application()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.SparkLRequestHandler)
        cls.port = cls.httpd.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)

    def _new_opener(self):
        cj = http.cookiejar.CookieJar()
        return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    def _req(self, opener, method: str, path: str, body=None, headers=None):
        data = None
        hdrs = dict(headers or {})
        if body is not None and isinstance(body, (dict, list)):
            data = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        elif body is not None:
            data = body
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, method=method, headers=hdrs)
        try:
            with opener.open(req) as resp:
                return resp.status, resp.headers, resp.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read()

    def test_01_unauthenticated_blocked(self) -> None:
        opener = self._new_opener()
        for endpoint in ("/api/dashboard", "/api/trainees", "/api/batches", "/api/assessments", "/api/reports"):
            status, _, _ = self._req(opener, "GET", endpoint)
            self.assertEqual(status, 401, f"{endpoint} should require authentication")

    def test_02_full_acceptance_workflow_and_rules(self) -> None:
        opener = self._new_opener()

        # 1. Log in securely (wrong password fails, valid succeeds)
        st, _, _ = self._req(opener, "POST", "/api/auth/login", {"email": config.DEFAULT_ADMIN_EMAIL, "password": "wrong"})
        self.assertEqual(st, 401)
        st, _, raw = self._req(opener, "POST", "/api/auth/login", {"email": config.DEFAULT_ADMIN_EMAIL, "password": config.DEFAULT_ADMIN_PASSWORD})
        self.assertEqual(st, 200)
        self.assertTrue(json.loads(raw)["authenticated"])

        # Verify demo data seeded
        st, _, raw = self._req(opener, "GET", "/api/dashboard")
        self.assertEqual(st, 200)
        dash = json.loads(raw)
        self.assertTrue(dash["has_demo_data"])
        self.assertGreaterEqual(dash["summary"]["total_trainees"], 8)

        # Create a real trainer for supervised activities
        st, _, raw = self._req(opener, "POST", "/api/trainers", {
            "full_name": "Test Supervising Trainer",
            "phone": "+91-91111-22222",
            "specialisation": "Petrol & EV Servicing",
            "status": "Active",
        })
        self.assertEqual(st, 201)
        trainer_pk = json.loads(raw)["trainer"]["id"]

        # 2. Create a training batch with capacity=1 first to test capacity enforcement, then expand to 20
        st, _, raw = self._req(opener, "POST", "/api/batches", {
            "batch_name": "Acceptance Test Batch",
            "start_date": "2026-12-01",
            "end_date": "2027-01-30",
            "max_capacity": 1,
            "status": "Active",
            "trainer_pks": [trainer_pk],
        })
        self.assertEqual(st, 201)
        batch_pk = json.loads(raw)["batch"]["id"]

        # 3 & 4. Register trainee & assign to batch
        st, _, raw = self._req(opener, "POST", "/api/trainees", {
            "full_name": "Acceptance Trainee One",
            "age": 20,
            "phone": "+91-98888-00001",
            "education_qualification": "ITI Electrician",
            "institution": "Test ITI",
            "specialisation": "Electrician",
            "joining_date": "2026-12-01",
            "batch_pk": batch_pk,
            "status": "Active",
        })
        self.assertEqual(st, 201)
        trainee_pk = json.loads(raw)["profile"]["trainee"]["id"]

        # Capacity enforcement check: second active trainee in capacity-1 batch must fail!
        st, _, raw = self._req(opener, "POST", "/api/trainees", {
            "full_name": "Overflow Trainee",
            "age": 21,
            "phone": "+91-98888-00002",
            "education_qualification": "Polytechnic",
            "institution": "Test Poly",
            "specialisation": "Automobile",
            "joining_date": "2026-12-01",
            "batch_pk": batch_pk,
            "status": "Active",
        })
        self.assertEqual(st, 400)
        self.assertIn("maximum capacity", json.loads(raw)["error"].lower())

        # Increase batch capacity to 20
        st, _, _ = self._req(opener, "PUT", f"/api/batches/{batch_pk}", {"max_capacity": 20})
        self.assertEqual(st, 200)

        # 5. Record daily attendance & hours + verify no double-counting + audit log on edit
        st, _, _ = self._req(opener, "POST", "/api/attendance", {
            "batch_pk": batch_pk,
            "attendance_date": "2026-12-10",
            "entries": [{"trainee_pk": trainee_pk, "status": "Present", "hours_attended": 6.0, "remarks": "On time"}],
        })
        self.assertEqual(st, 200)
        # Update same trainee & same date -> must update, not double count
        st, _, raw = self._req(opener, "POST", "/api/attendance", {
            "batch_pk": batch_pk,
            "attendance_date": "2026-12-10",
            "entries": [{"trainee_pk": trainee_pk, "status": "Late", "hours_attended": 5.5, "remarks": "Corrected arrival"}],
        })
        self.assertEqual(st, 200)
        att_sheet = json.loads(raw)
        self.assertEqual(att_sheet["batch_summary"]["total_days"], 1)
        self.assertEqual(att_sheet["batch_summary"]["total_hours"], 5.5)
        self.assertGreaterEqual(len(att_sheet["audit_logs"]), 2)

        # 6. Open learning modules & verify 60h allocation (19h Learn, 31h Practise, 10h Prove), 22 lessons, and quizzes
        st, _, raw = self._req(opener, "GET", "/api/modules")
        self.assertEqual(st, 200)
        modules = json.loads(raw)["modules"]
        self.assertEqual(len(modules), 6)
        self.assertEqual(sum(m["planned_hours"] for m in modules), 60.0)
        self.assertEqual(sum(m["learn_hours"] for m in modules), 19.0)
        self.assertEqual(sum(m["practise_hours"] for m in modules), 31.0)
        self.assertEqual(sum(m["prove_hours"] for m in modules), 10.0)
        total_lessons = sum(len(m["lessons"]) for m in modules)
        self.assertEqual(total_lessons, 22)
        for m in modules:
            self.assertGreaterEqual(len(m["quizzes"][0]["questions"]), 5)
            self.assertEqual(m["quizzes"][0]["passing_score"], 70)
            for l in m["lessons"]:
                self.assertTrue(l["content"])
                self.assertTrue(l["learning_outcomes"])
                self.assertTrue(l["safety_notes"])
                self.assertTrue(l["summary"])
                self.assertGreater(len(l["procedures"]), 0)
                if l["diagram_url"]:
                    dst, dhdrs, _ = self._req(opener, "GET", l["diagram_url"])
                    self.assertEqual(dst, 200)
                    self.assertIn("image/svg+xml", dhdrs.get("Content-Type", ""))
        first_mod = modules[0]
        first_lesson_id = first_mod["lessons"][0]["id"]
        first_quiz = first_mod["quizzes"][0]

        st, _, _ = self._req(opener, "POST", f"/api/lessons/{first_lesson_id}/complete", {
            "trainee_pk": trainee_pk,
            "completed": True,
        })
        self.assertEqual(st, 200)

        # 7. Record a quiz attempt & verify passing quiz does NOT create practical competency
        answers = {str(q["id"]): q["correct_answer"] for q in first_quiz["questions"]}
        st, _, raw = self._req(opener, "POST", f"/api/quizzes/{first_quiz['id']}/attempts", {
            "trainee_pk": trainee_pk,
            "attempt_date": "2026-12-10",
            "answers": answers,
        })
        self.assertEqual(st, 201)
        q_res = json.loads(raw)
        self.assertTrue(q_res["passed"])
        self.assertEqual(q_res["score"], 100.0)

        # Check trainee profile: competent_tasks must still be 0!
        _, _, prof_raw = self._req(opener, "GET", f"/api/trainees/{trainee_pk}")
        self.assertEqual(json.loads(prof_raw)["pillars"]["competency"]["competent_tasks"], 0)

        # 8 & 9. Open practical tasks (verify PT-01..PT-12, no duplicates) & record two practice attempts
        st, _, raw = self._req(opener, "GET", "/api/tasks")
        self.assertEqual(st, 200)
        tasks = json.loads(raw)["tasks"]
        self.assertEqual(len(tasks), 12)
        task_ids = [tk["task_id"] for tk in tasks]
        self.assertEqual(task_ids, [f"PT-{i:02d}" for i in range(1, 13)])
        for tk in tasks:
            self.assertIsNotNone(tk["module_pk"])
            self.assertGreaterEqual(len(tk["criteria"]), 9)
        task = tasks[0]
        task_pk = task["id"]

        st, _, raw = self._req(opener, "POST", "/api/attempts", {
            "trainee_pk": trainee_pk,
            "task_pk": task_pk,
            "trainer_pk": trainer_pk,
            "attempt_date": "2026-12-11",
            "duration_minutes": 30,
            "work_performed": "First supervised attempt",
            "tools_used": "Gauge",
        })
        self.assertEqual(st, 201)
        att1 = json.loads(raw)["attempt"]
        self.assertEqual(att1["attempt_number"], 1)

        st, _, raw = self._req(opener, "POST", "/api/attempts", {
            "trainee_pk": trainee_pk,
            "task_pk": task_pk,
            "trainer_pk": trainer_pk,
            "attempt_date": "2026-12-12",
            "duration_minutes": 25,
            "work_performed": "Second supervised attempt",
            "tools_used": "Gauge, PPE",
        })
        self.assertEqual(st, 201)
        att2 = json.loads(raw)["attempt"]
        self.assertEqual(att2["attempt_number"], 2)

        # 10. Upload photo evidence (invalid text file rejected, valid PNG accepted & served)
        boundary = "----SparkLTestBoundary"
        bad_mp = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"trainee_pk\"\r\n\r\n{trainee_pk}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"bad.png\"\r\nContent-Type: image/png\r\n\r\nnot-an-image\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        st, _, _ = self._req(opener, "POST", "/api/photos", bad_mp, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
        self.assertEqual(st, 400)

        png_bytes = _generate_demo_diagram_png("real_test.png", (255, 255, 255), (2, 132, 199))
        good_mp = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"trainee_pk\"\r\n\r\n{trainee_pk}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"attempt_pk\"\r\n\r\n{att2['id']}\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\nReal workshop check photo\r\n"
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"real_test.png\"\r\nContent-Type: image/png\r\n\r\n".encode("utf-8")
            + png_bytes
            + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )
        st, _, raw = self._req(opener, "POST", "/api/photos", good_mp, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
        self.assertEqual(st, 201)
        photo_id = json.loads(raw)["photo"]["id"]
        st, hdrs, fetched_img = self._req(opener, "GET", f"/api/photos/{photo_id}/file")
        self.assertEqual(st, 200)
        self.assertEqual(fetched_img, png_bytes)
        self.assertEqual(hdrs.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(hdrs.get("X-Frame-Options"), "DENY")

        # 11–14. Assessment rules: safety-critical failure MUST block Competent
        fail_criteria = [
            {
                "criterion_pk": c["id"],
                "criterion_text": c["criterion_text"],
                "is_safety_critical": bool(c["is_safety_critical"]),
                "is_mandatory": bool(c["is_mandatory"]),
                "result": "Needs practice" if c["is_safety_critical"] else "Pass",
            }
            for c in task["criteria"]
        ]
        st, _, raw = self._req(opener, "POST", "/api/assessments", {
            "attempt_pk": att1["id"],
            "trainer_pk": trainer_pk,
            "assessment_date": "2026-12-11",
            "overall_result": "Competent",
            "criteria_results": fail_criteria,
            "feedback": {"what_went_well": "Good effort", "needs_improvement": "Missed PPE"},
        })
        self.assertEqual(st, 400)
        self.assertIn("safety-critical", json.loads(raw)["error"].lower())

        # Save attempt 1 as Reassessment required, and attempt 2 as Competent
        st, _, _ = self._req(opener, "POST", "/api/assessments", {
            "attempt_pk": att1["id"],
            "trainer_pk": trainer_pk,
            "assessment_date": "2026-12-11",
            "overall_result": "Reassessment required",
            "criteria_results": fail_criteria,
            "feedback": {"what_went_well": "Accurate gauge reading", "needs_improvement": "Wear eye protection"},
        })
        self.assertEqual(st, 201)

        pass_criteria = [
            {
                "criterion_pk": c["id"],
                "criterion_text": c["criterion_text"],
                "is_safety_critical": bool(c["is_safety_critical"]),
                "is_mandatory": bool(c["is_mandatory"]),
                "result": "Pass",
            }
            for c in task["criteria"]
        ]
        st, _, raw = self._req(opener, "POST", "/api/assessments", {
            "attempt_pk": att2["id"],
            "trainer_pk": trainer_pk,
            "assessment_date": "2026-12-12",
            "overall_result": "Competent",
            "criteria_results": pass_criteria,
            "feedback": {
                "what_went_well": "All PPE and steps accurate",
                "needs_improvement": "Continue building speed",
                "safety_observations": "Full safety compliance",
                "next_assessment_recommendation": "Proceed to TSK-002",
            },
        })
        self.assertEqual(st, 201)
        self.assertEqual(json.loads(raw)["assessment"]["overall_result"], "Competent")

        # 15 & 16. Verify trainee profile & batch progress
        st, _, raw = self._req(opener, "GET", f"/api/trainees/{trainee_pk}")
        self.assertEqual(st, 200)
        profile = json.loads(raw)
        self.assertEqual(profile["pillars"]["attendance"]["total_hours"], 5.5)
        self.assertEqual(profile["pillars"]["learning"]["lessons_completed"], 1)
        self.assertEqual(profile["pillars"]["practical_exposure"]["total_attempts"], 2)
        self.assertEqual(profile["pillars"]["competency"]["competent_tasks"], 1)
        self.assertEqual(len(profile["evidence_photos"]), 1)
        self.assertEqual(len(profile["feedback_history"]), 2)
        self.assertIn("alerts", profile)
        self.assertGreater(len(profile["quiz_attempts"][0]["question_breakdown"]), 0)

        st, _, raw = self._req(opener, "GET", f"/api/batches/{batch_pk}")
        self.assertEqual(st, 200)
        b_detail = json.loads(raw)
        self.assertEqual(b_detail["competent_assessments"], 1)

        # 17. All 10 reports + PDF (with embedded image XObject on individual report) & CSV exports
        report_types = [
            "individual_trainee", "daily_attendance", "batch_attendance",
            "training_hours", "learning_completion", "quiz_performance",
            "practical_tasks", "competency_assessment", "trainer_feedback", "batch_summary",
        ]
        for rtype in report_types:
            st, _, raw_json = self._req(opener, "GET", f"/api/reports?type={rtype}&trainee_pk={trainee_pk}&batch_pk={batch_pk}&format=json")
            self.assertEqual(st, 200, f"JSON report failed: {rtype}")
            self.assertIn("headers", json.loads(raw_json))

            st, hdrs, raw_pdf = self._req(opener, "GET", f"/api/reports?type={rtype}&trainee_pk={trainee_pk}&batch_pk={batch_pk}&format=pdf")
            self.assertEqual(st, 200, f"PDF report failed: {rtype}")
            self.assertTrue(raw_pdf.startswith(b"%PDF-1.4"), f"Invalid PDF signature for {rtype}")
            if rtype == "individual_trainee":
                self.assertIn(b"/Subtype /Image", raw_pdf, "Expected embedded photo evidence XObject in individual trainee PDF")

            st, hdrs, raw_csv = self._req(opener, "GET", f"/api/reports?type={rtype}&trainee_pk={trainee_pk}&batch_pk={batch_pk}&format=csv")
            self.assertEqual(st, 200, f"CSV report failed: {rtype}")
            self.assertGreater(len(raw_csv), 10)

        # Verify quiz question add -> update -> delete, lesson diagram upload, and JSON backup
        st, _, raw = self._req(opener, "POST", f"/api/quizzes/{first_quiz['id']}/questions", {
            "question_type": "tf",
            "question_text": "Temp question?",
            "options": ["True", "False"],
            "correct_answer": "True",
            "explanation": "Temp",
        })
        self.assertEqual(st, 201)
        added_q_id = json.loads(raw)["module"]["quizzes"][0]["questions"][-1]["id"]
        st, _, raw = self._req(opener, "PUT", f"/api/questions/{added_q_id}", {
            "question_type": "tf",
            "question_text": "Updated question?",
            "correct_answer": "False",
            "explanation": "Updated",
        })
        self.assertEqual(st, 200)
        st, _, _ = self._req(opener, "DELETE", f"/api/questions/{added_q_id}")
        self.assertEqual(st, 200)

        diag_mp = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"diagram\"; filename=\"diag.png\"\r\nContent-Type: image/png\r\n\r\n".encode("utf-8")
            + png_bytes
            + f"\r\n--{boundary}--\r\n".encode("utf-8")
        )
        st, _, raw = self._req(opener, "POST", "/api/lessons/diagram", diag_mp, {"Content-Type": f"multipart/form-data; boundary={boundary}"})
        self.assertEqual(st, 201)
        diag_url = json.loads(raw)["diagram_url"]
        st, _, fetched_diag = self._req(opener, "GET", diag_url)
        self.assertEqual(st, 200)
        self.assertEqual(fetched_diag, png_bytes)

        st, _, raw_bak = self._req(opener, "GET", "/api/settings/backup")
        self.assertEqual(st, 200)
        bak_json = json.loads(raw_bak)
        self.assertIn("trainees", bak_json["tables"])
        self.assertNotIn("administrators", bak_json["tables"])

        # Sign out and sign back in; verify persistence + Clear Demo Data leaves real records intact
        self._req(opener, "POST", "/api/auth/logout")
        st, _, _ = self._req(opener, "GET", f"/api/trainees/{trainee_pk}")
        self.assertEqual(st, 401)

        st, _, _ = self._req(opener, "POST", "/api/auth/login", {"email": config.DEFAULT_ADMIN_EMAIL, "password": config.DEFAULT_ADMIN_PASSWORD})
        self.assertEqual(st, 200)

        st, _, _ = self._req(opener, "POST", "/api/settings/demo/clear")
        self.assertEqual(st, 200)

        st, _, raw = self._req(opener, "GET", f"/api/trainees/{trainee_pk}")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)["trainee"]["full_name"], "Acceptance Trainee One")


if __name__ == "__main__":
    unittest.main(verbosity=2)
