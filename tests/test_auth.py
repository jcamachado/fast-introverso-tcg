import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from http.cookies import SimpleCookie

from fastapi import HTTPException, Response
from starlette.requests import Request

from app.auth import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    clear_session_cookie,
    create_session_token,
    get_current_user,
    get_session_user_id,
    set_session_cookie,
)


USER_ID = "3f6d2b7a-5c1e-4a8b-9d0e-1234567890ab"


class SessionAuthTests(unittest.IsolatedAsyncioTestCase):
    def test_signed_session_token_verifies_and_expires(self):
        token = create_session_token(USER_ID, issued_at=1_000)

        self.assertEqual(get_session_user_id(token, now=1_060), USER_ID)
        self.assertIsNone(
            get_session_user_id(
                token,
                now=1_000 + SESSION_MAX_AGE_SECONDS + 1,
            )
        )

    def test_tampered_and_malformed_tokens_are_rejected(self):
        token = create_session_token(USER_ID, issued_at=1_000)
        user_id, issued_at, signature = token.split(".")

        self.assertIsNone(
            get_session_user_id(f"00000000-0000-4000-8000-000000000000.{issued_at}.{signature}", now=1_001)
        )
        self.assertIsNone(get_session_user_id("not-a-session", now=1_001))
        self.assertIsNone(get_session_user_id("1.1000.%%%", now=1_001))
        self.assertIsNone(get_session_user_id(None, now=1_001))

    def test_session_cookie_is_http_only_and_lax(self):
        response = Response()

        set_session_cookie(response, USER_ID)

        cookies = SimpleCookie()
        cookies.load(response.headers["set-cookie"])
        session_cookie = cookies[SESSION_COOKIE_NAME]
        self.assertTrue(session_cookie["httponly"])
        self.assertEqual(session_cookie["samesite"], "lax")
        self.assertEqual(int(session_cookie["max-age"]), SESSION_MAX_AGE_SECONDS)

    def test_logout_clears_the_signed_and_legacy_cookies(self):
        response = Response()
        clear_session_cookie(response)
        set_cookie_headers = response.headers.getlist("set-cookie")

        self.assertTrue(any("session=" in header and "Max-Age=0" in header for header in set_cookie_headers))
        self.assertTrue(any("user_id=" in header and "Max-Age=0" in header for header in set_cookie_headers))

    async def test_get_current_user_rejects_unsigned_legacy_cookie(self):
        request = Request({
            "type": "http",
            "headers": [(b"cookie", b"user_id=42")],
        })
        db = SimpleNamespace(execute=AsyncMock())

        with self.assertRaises(HTTPException) as error:
            await get_current_user(request, db)

        self.assertEqual(error.exception.status_code, 401)
        db.execute.assert_not_awaited()

    async def test_get_current_user_loads_user_from_verified_cookie(self):
        user = SimpleNamespace(id=USER_ID)
        request = Request({
            "type": "http",
            "headers": [
                (b"cookie", f"{SESSION_COOKIE_NAME}={create_session_token(USER_ID)}".encode())
            ],
        })
        db = SimpleNamespace(
            execute=AsyncMock(
                return_value=SimpleNamespace(
                    scalar_one_or_none=lambda: user,
                )
            )
        )

        result = await get_current_user(request, db)

        self.assertIs(result, user)
        db.execute.assert_awaited_once()


class RootRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_root_redirects_to_login(self):
        from app.main import root

        response = await root()

        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/login")


if __name__ == "__main__":
    unittest.main()
