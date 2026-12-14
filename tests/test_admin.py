import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import FastAPI
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

from app import admin as admin_module
from app.auth import hash_password
from app.database import Base
from app.models import AdminUser, User


class AdminDashboardTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        engine = create_engine(f"sqlite:///{Path(self.temp_dir.name) / 'admin.db'}")
        Base.metadata.create_all(engine)
        self.engine = engine
        self.session_factory = sessionmaker(engine, expire_on_commit=False)
        with self.session_factory() as session:
            session.add_all([
                User(
                    username="boss",
                    password_hash=hash_password("correct horse"),
                    is_admin=True,
                ),
                User(
                    username="collector",
                    password_hash=hash_password("correct horse"),
                    is_admin=False,
                ),
            ])
            session.commit()
            self.admin_id = session.execute(
                select(User.id).where(User.username == "boss")
            ).scalar_one()
            self.regular_id = session.execute(
                select(User.id).where(User.username == "collector")
            ).scalar_one()

    def tearDown(self):
        self.engine.dispose()
        self.temp_dir.cleanup()

    def test_admin_user_subclass_round_trips_with_superpowers(self):
        with self.session_factory() as session:
            session.add(AdminUser(username="root", password_hash="x"))
            session.commit()

            loaded = session.execute(
                select(User).where(User.username == "root")
            ).scalar_one()
            self.assertIsInstance(loaded, AdminUser)
            self.assertEqual(loaded.user_type, "admin")
            self.assertTrue(loaded.is_superuser)
            self.assertTrue(loaded.can_admin)

            regular = session.execute(
                select(User).where(User.username == "collector")
            ).scalar_one()
            self.assertNotIsInstance(regular, AdminUser)
            self.assertFalse(regular.can_admin)

    def test_load_admin_user_only_returns_admins(self):
        with patch.object(admin_module, "SyncSession", self.session_factory):
            self.assertEqual(admin_module._load_admin_user(self.admin_id).username, "boss")
            self.assertIsNone(admin_module._load_admin_user(self.regular_id))
            self.assertIsNone(admin_module._load_admin_user(999))
            self.assertIsNone(admin_module._load_admin_user("not-an-id"))

    def test_login_accepts_admin_credentials_only(self):
        import asyncio
        from urllib.parse import quote_plus

        backend = admin_module.CardAdminAuthentication("test-secret")

        def make_request(username, password):
            body = (
                f"username={quote_plus(username)}&password={quote_plus(password)}"
            ).encode()

            async def receive():
                return {"type": "http.request", "body": body, "more_body": False}

            return Request(
                {
                    "type": "http",
                    "method": "POST",
                    "headers": [
                        (b"content-type", b"application/x-www-form-urlencoded")
                    ],
                    "session": {},
                },
                receive,
            )

        with patch.object(admin_module, "SyncSession", self.session_factory):
            self.assertTrue(
                asyncio.run(backend.login(make_request("boss", "correct horse")))
            )
            self.assertFalse(
                asyncio.run(backend.login(make_request("collector", "correct horse")))
            )
            self.assertFalse(
                asyncio.run(backend.login(make_request("boss", "wrong")))
            )

    def test_seed_default_admin_creates_and_updates_admin_user(self):
        from app.auth import verify_password as check_password
        from app.main import seed_default_admin

        env = {
            "DEFAULT_ADMIN_USERNAME": "envboss",
            "DEFAULT_ADMIN_PASSWORD": "env-secret-1",
        }
        with patch.dict(os.environ, env):
            with self.engine.begin() as connection:
                seed_default_admin(connection)
                seed_default_admin(connection)

            with self.session_factory() as session:
                admins = session.execute(
                    select(User).where(User.username == "envboss")
                ).scalars().all()
                self.assertEqual(len(admins), 1)
                self.assertIsInstance(admins[0], AdminUser)
                self.assertTrue(admins[0].is_superuser)
                self.assertTrue(
                    check_password("env-secret-1", admins[0].password_hash)
                )

        with patch.dict(
            os.environ,
            {**env, "DEFAULT_ADMIN_PASSWORD": "env-secret-2"},
        ):
            with self.engine.begin() as connection:
                seed_default_admin(connection)

            with self.session_factory() as session:
                admin = session.execute(
                    select(User).where(User.username == "envboss")
                ).scalar_one()
                self.assertTrue(
                    check_password("env-secret-2", admin.password_hash)
                )

    def test_authenticate_uses_admin_session_not_app_login(self):
        import asyncio

        backend = admin_module.CardAdminAuthentication("test-secret")

        def make_request(session):
            return Request(
                {
                    "type": "http",
                    "method": "GET",
                    "headers": [],
                    "session": session,
                }
            )

        with patch.object(admin_module, "SyncSession", self.session_factory):
            self.assertFalse(
                asyncio.run(backend.authenticate(make_request({})))
            )
            self.assertTrue(
                asyncio.run(
                    backend.authenticate(make_request({"admin_user_id": self.admin_id}))
                )
            )
            self.assertFalse(
                asyncio.run(
                    backend.authenticate(make_request({"admin_user_id": self.regular_id}))
                )
            )

            # An admin already signed in to the main app goes straight in.
            from app.auth import create_session_token

            main_session_request = Request(
                {
                    "type": "http",
                    "method": "GET",
                    "headers": [
                        (
                            b"cookie",
                            f"session={create_session_token(self.admin_id)}".encode(),
                        )
                    ],
                    "session": {},
                }
            )
            self.assertTrue(
                asyncio.run(backend.authenticate(main_session_request))
            )
            self.assertEqual(
                main_session_request.session["admin_user_id"], self.admin_id
            )

    def test_setup_admin_mounts_secret_path_with_honeypot(self):
        app = FastAPI()
        with patch.dict(os.environ, {"ADMIN_PATH": "/secret-admin-xyz"}):
            admin_module.setup_admin(app)

        paths = {route.path for route in app.routes}
        self.assertTrue(any(p.startswith("/secret-admin-xyz") for p in paths))
        self.assertIn("/admin", paths)
        self.assertTrue(any(p.startswith("/admin/") for p in paths))

    def test_setup_admin_default_path_has_no_honeypot_conflict(self):
        app = FastAPI()
        with patch.dict(os.environ, {"ADMIN_PATH": "/admin"}):
            admin_module.setup_admin(app)

        paths = [route.path for route in app.routes]
        self.assertTrue(any(p.startswith("/admin") for p in paths))


if __name__ == "__main__":
    unittest.main()
