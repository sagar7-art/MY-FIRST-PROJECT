import pathlib
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import app as A


class FeedbackAppTests(unittest.TestCase):
    def setUp(self):
        self.db = pathlib.Path(tempfile.mkdtemp()) / "test.db"
        A.DATABASE = self.db
        A.init_db()
        A.app.config["TESTING"] = True
        self.c = A.app.test_client()

    def count(self, table):
        return sqlite3.connect(self.db).execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    def login(self):
        return self.c.post("/admin/login", data={"username": A.ADMIN_USERNAME, "password": A.ADMIN_PASSWORD}, follow_redirects=True)

    def test_public_pages_load(self):
        for url in ["/", "/students/register", "/feedback/submit", "/admin/login", "/static/css/style.css"]:
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertEqual(self.c.get("/missing").status_code, 404)

    def test_register_student(self):
        r = self.c.post("/students/register", data={"student_name": "Ali", "course": "SE"}, follow_redirects=True)
        self.assertIn("registered successfully", r.get_data(as_text=True))
        self.assertEqual(self.count("students"), 1)
        self.c.post("/students/register", data={"student_name": " ", "course": "SE"})
        self.assertEqual(self.count("students"), 1)

    def test_submit_feedback_and_validation(self):
        self.c.post("/feedback/submit", data={"student_name": "Ali", "course": "SE", "feedback": "Great"})
        self.assertEqual(self.count("feedbacks"), 1)
        r = self.c.post("/feedback/submit", data={"student_name": "Ali", "course": "SE", "feedback": ""})
        self.assertIn("All fields are required", r.get_data(as_text=True))
        self.assertEqual(self.count("feedbacks"), 1)

    def test_html_is_escaped(self):
        self.c.post("/feedback/submit", data={"student_name": "<script>x</script>", "course": "SE", "feedback": "hi"})
        self.assertNotIn("<script>x</script>", self.c.get("/").get_data(as_text=True))

    def test_admin_requires_login(self):
        self.assertEqual(self.c.get("/admin").status_code, 302)
        self.assertEqual(self.c.post("/admin/feedback/x/delete").status_code, 302)
        self.assertEqual(self.c.post("/admin/student/x/delete").status_code, 302)

    def test_login_logout(self):
        r = self.c.post("/admin/login", data={"username": "admin", "password": "bad"}, follow_redirects=True)
        self.assertIn("Incorrect username or password", r.get_data(as_text=True))
        self.assertIn("Dashboard", self.login().get_data(as_text=True))
        self.c.get("/admin/logout")
        self.assertEqual(self.c.get("/admin").status_code, 302)

    def test_navbar_changes_after_login(self):
        self.assertIn("Admin</a>", self.c.get("/").get_data(as_text=True))
        self.login()
        page = self.c.get("/").get_data(as_text=True)
        self.assertIn("Sign Out", page)
        self.assertIn("Dashboard", page)

    def test_search_edit_delete(self):
        self.c.post("/feedback/submit", data={"student_name": "Sara", "course": "SE", "feedback": "More labs"})
        self.c.post("/feedback/submit", data={"student_name": "Omar", "course": "AI", "feedback": "Loved it"})
        self.c.post("/students/register", data={"student_name": "Sara", "course": "SE"})
        self.login()
        page = self.c.get("/admin?q=labs").get_data(as_text=True)
        self.assertIn("More labs", page)
        self.assertNotIn("Loved it", page)

        fid = sqlite3.connect(self.db).execute("SELECT id FROM feedbacks WHERE student_name='Sara'").fetchone()[0]
        self.assertEqual(self.c.get(f"/admin/feedback/{fid}/edit").status_code, 200)
        r = self.c.post(f"/admin/feedback/{fid}/edit", data={"student_name": "Sara", "course": "SE", "feedback": "Updated"}, follow_redirects=True)
        self.assertIn("Feedback updated", r.get_data(as_text=True))
        r = self.c.post(f"/admin/feedback/{fid}/edit", data={"student_name": "", "course": "SE", "feedback": "x"})
        self.assertIn("All fields are required", r.get_data(as_text=True))
        self.assertIn("not found", self.c.get("/admin/feedback/nope/edit", follow_redirects=True).get_data(as_text=True))

        self.assertEqual(self.c.get(f"/admin/feedback/{fid}/delete").status_code, 405)
        self.c.post(f"/admin/feedback/{fid}/delete")
        self.assertEqual(self.count("feedbacks"), 1)
        sid = sqlite3.connect(self.db).execute("SELECT id FROM students").fetchone()[0]
        self.c.post(f"/admin/student/{sid}/delete")
        self.assertEqual(self.count("students"), 0)

    # ---------------- JSON API ----------------
    def test_api_public_create_and_stats(self):
        r = self.c.post("/api/feedback", json={"student_name": "Ali", "course": "SE", "feedback": "Great"})
        self.assertEqual(r.status_code, 201)
        self.assertIn("id", r.get_json())
        r = self.c.post("/api/students", json={"student_name": "Ali", "course": "SE"})
        self.assertEqual(r.status_code, 201)
        stats = self.c.get("/api/stats").get_json()
        self.assertEqual(stats["students"], 1)
        self.assertEqual(stats["feedbacks"], 1)
        self.assertEqual(stats["feedback_by_course"], [{"course": "SE", "total": 1}])

    def test_api_validation_errors(self):
        r = self.c.post("/api/feedback", json={"student_name": "Ali", "course": "SE", "feedback": " "})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.get_json()["fields"], ["feedback"])
        self.assertEqual(self.c.post("/api/students", data="not json").status_code, 400)
        self.assertEqual(self.count("feedbacks"), 0)

    def test_api_admin_endpoints_need_login(self):
        for method, url in [("get", "/api/feedback"), ("get", "/api/students"), ("get", "/api/feedback/x"),
                            ("put", "/api/feedback/x"), ("delete", "/api/feedback/x"), ("delete", "/api/students/x")]:
            r = getattr(self.c, method)(url)
            self.assertEqual(r.status_code, 401, url)
            self.assertIn("error", r.get_json())

    def test_api_admin_crud(self):
        fid = self.c.post("/api/feedback", json={"student_name": "Sara", "course": "SE", "feedback": "More labs"}).get_json()["id"]
        self.c.post("/api/feedback", json={"student_name": "Omar", "course": "AI", "feedback": "Loved it"})
        sid = self.c.post("/api/students", json={"student_name": "Sara", "course": "SE"}).get_json()["id"]
        self.login()
        self.assertEqual(len(self.c.get("/api/feedback").get_json()), 2)
        self.assertEqual(len(self.c.get("/api/feedback?course=AI").get_json()), 1)
        self.assertEqual(len(self.c.get("/api/feedback?q=labs").get_json()), 1)
        self.assertEqual(self.c.get(f"/api/feedback/{fid}").get_json()["feedback"], "More labs")
        r = self.c.put(f"/api/feedback/{fid}", json={"student_name": "Sara", "course": "SE", "feedback": "Updated"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get(f"/api/feedback/{fid}").get_json()["feedback"], "Updated")
        self.assertEqual(self.c.put(f"/api/feedback/{fid}", json={"student_name": ""}).status_code, 400)
        self.assertEqual(self.c.get("/api/feedback/nope").status_code, 404)
        self.assertEqual(self.c.put("/api/feedback/nope", json={"student_name": "a", "course": "b", "feedback": "c"}).status_code, 404)
        self.assertEqual(len(self.c.get("/api/students").get_json()), 1)
        self.assertEqual(self.c.delete(f"/api/feedback/{fid}").status_code, 200)
        self.assertEqual(self.c.delete(f"/api/feedback/{fid}").status_code, 404)
        self.assertEqual(self.c.delete(f"/api/students/{sid}").status_code, 200)
        self.assertEqual(self.count("feedbacks"), 1)
        self.assertEqual(self.count("students"), 0)

    def test_api_unknown_path_returns_json_404(self):
        r = self.c.get("/api/nothing")
        self.assertEqual(r.status_code, 404)
        self.assertIn("error", r.get_json())

    def test_sql_injection_search_is_safe(self):
        self.c.post("/feedback/submit", data={"student_name": "Omar", "course": "AI", "feedback": "Loved it"})
        self.login()
        page = self.c.get("/admin?q=' OR 1=1 --")
        self.assertEqual(page.status_code, 200)
        self.assertNotIn("Loved it", page.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
