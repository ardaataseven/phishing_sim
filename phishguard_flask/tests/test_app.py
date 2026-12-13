import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import User, create_app, db


class PhishGuardSmokeTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "WTF_CSRF_ENABLED": False,
            }
        )
        self.client = self.app.test_client()

    def test_seeded_questions_and_employee_flow(self):
        with self.app.app_context():
            self.assertEqual(db.session.query(User).count(), 0)

        self.client.post(
            "/register",
            data={
                "name": "Employee One",
                "email": "employee@example.com",
                "password": "ChangeMe123!",
                "role": "Employee",
            },
            follow_redirects=True,
        )
        self.client.post(
            "/login",
            data={"email": "employee@example.com", "password": "ChangeMe123!"},
            follow_redirects=True,
        )

        test_page = self.client.get("/test/start")
        self.assertEqual(test_page.status_code, 200)
        self.assertIn(b"Scenario 20", test_page.data)

        answers = {f"question_{question_id}": "Phishing" for question_id in range(1, 21)}
        result_page = self.client.post("/test/submit", data=answers, follow_redirects=True)
        self.assertEqual(result_page.status_code, 200)
        self.assertIn(b"Simulation result", result_page.data)

    def test_admin_dashboard_requires_admin(self):
        response = self.client.get("/admin/dashboard", follow_redirects=True)
        self.assertIn(b"Please log in first", response.data)


if __name__ == "__main__":
    unittest.main()
