import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

directory = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = str(Path(directory.name) / "test.db")
os.environ["SECRET_KEY"] = "s" * 48
os.environ["ADMIN_INVITE_KEY"] = "a" * 48
os.environ["ALLOW_INSECURE_LOCAL_HTTP"] = "1"
from app import app, get_db

class ZeroTrustTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        with app.app_context():
            db = get_db()
            db.execute("DELETE FROM invites")
            db.execute("DELETE FROM messages")
            db.execute("DELETE FROM users")
            db.commit()

    def test_public_invite_page_never_lists_codes(self):
        self.client.post("/admin/invite", data={"admin_key": "a" * 48})
        with app.app_context():
            code = get_db().execute("SELECT code FROM invites").fetchone()["code"]
        response = self.client.get("/admin/invite")
        self.assertNotIn(code.encode(), response.data)
        self.assertEqual(response.headers.get("Cache-Control"), "no-store")

    def test_incorrect_key_cannot_issue_invite(self):
        self.client.post("/admin/invite", data={"admin_key": "admin-invite-key"})
        with app.app_context():
            self.assertEqual(get_db().execute("SELECT count(*) FROM invites").fetchone()[0], 0)

    def test_missing_key_denies(self):
        with patch.dict(app.config, {"ADMIN_INVITE_KEY": None}):
            self.client.post("/admin/invite", data={"admin_key": "a" * 48})
        with app.app_context():
            self.assertEqual(get_db().execute("SELECT count(*) FROM invites").fetchone()[0], 0)

    def test_stale_session_denies_chat(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = 999
        self.assertEqual(self.client.get("/chat").status_code, 302)

if __name__ == "__main__":
    unittest.main()
