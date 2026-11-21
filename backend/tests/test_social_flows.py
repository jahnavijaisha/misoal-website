"""Repeatable integration checks for Misoal account and social flows."""
import os
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

os.environ.setdefault("JWT_SECRET", "test_secret_that_is_longer_than_thirty_two_characters")
os.environ.setdefault("SEED_DATABASE", "false")

from fastapi.testclient import TestClient


class SocialFlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.database_file = Path(tempfile.gettempdir()) / "misoal-test-social.db"
        cls.database_file.unlink(missing_ok=True)
        os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{cls.database_file.as_posix()}"
        from app.main import app
        from app.database import engine
        cls.app = app
        cls.engine = engine

    @classmethod
    def tearDownClass(cls):
        cls.engine.dispose()
        cls.database_file.unlink(missing_ok=True)

    def setUp(self):
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)

    def register(self, name: str, username: str, email: str, *, is_private: bool = False) -> dict:
        response = self.client.post("/auth/register", json={"name": name, "username": username, "email": email, "password": "a secure test password", "is_private": is_private})
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertNotIn("access_token", body)
        body["access_token"] = response.cookies.get("misoal_access_token")
        self.assertTrue(body["access_token"])
        return body

    @staticmethod
    def auth_headers(account: dict) -> dict[str, str]:
        from app.config import settings
        return {
            "Cookie": f"misoal_access_token={account['access_token']}",
            "Origin": settings.frontend_origin,
        }

    def test_auth_cookie_is_httponly_and_logout_revokes_it(self):
        self.register("Cookie User", "cookieuser", "cookie@example.com")
        from app.config import settings
        preflight = self.client.options("/auth/login", headers={
            "Origin": settings.frontend_origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        })
        self.assertEqual(preflight.status_code, 200)
        self.assertEqual(preflight.headers.get("access-control-allow-origin"), settings.frontend_origin)
        self.assertEqual(preflight.headers.get("access-control-allow-credentials"), "true")
        login_response = self.client.post("/auth/login", json={"identifier": "cookieuser", "password": "a secure test password"})
        self.assertEqual(login_response.status_code, 200)
        self.assertNotIn("access_token", login_response.json())
        self.assertIn("httponly", login_response.headers["set-cookie"].lower())
        self.assertIn("samesite=strict", login_response.headers["set-cookie"].lower())
        self.assertEqual(self.client.get("/auth/me").status_code, 200)
        self.assertEqual(self.client.post("/auth/logout", headers={"Origin": "http://evil.example"}).status_code, 403)
        logout = self.client.post("/auth/logout", headers={"Origin": settings.frontend_origin})
        self.assertEqual(logout.status_code, 204)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)

    def test_account_visibility_is_registered_returned_and_editable(self):
        private_account = self.register("Private User", "privateuser", "private@example.com", is_private=True)
        headers = self.auth_headers(private_account)
        user_id = private_account["user"]["id"]

        self.assertTrue(private_account["user"]["is_private"])
        self.assertTrue(self.client.get("/auth/me", headers=headers).json()["is_private"])
        self.assertTrue(self.client.get("/profile/me", headers=headers).json()["is_private"])
        self.assertTrue(self.client.get(f"/profile/{user_id}").json()["is_private"])

        updated = self.client.put("/profile/me", headers=headers, json={"is_private": False})
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertFalse(updated.json()["is_private"])
        self.assertFalse(self.client.get("/auth/me", headers=headers).json()["is_private"])

        public_account = self.register("Public User", "publicuser", "public@example.com")
        self.assertFalse(public_account["user"]["is_private"])

    def test_private_posts_are_hidden_from_public_lists_and_discovery(self):
        private_account = self.register("Hidden Creator", "hiddencreator", "hidden@example.com", is_private=True)
        public_account = self.register("Visible Creator", "visiblecreator", "visible@example.com")
        private_headers = self.auth_headers(private_account)
        public_headers = self.auth_headers(public_account)
        private_post = self.client.post("/posts", json={"text": "![Hidden image](https://images.example/hidden.jpg)"}, headers=private_headers).json()
        public_post = self.client.post("/posts", json={"text": "![Visible image](https://images.example/visible.jpg)"}, headers=public_headers).json()

        public_feed_ids = [item["id"] for item in self.client.get("/posts").json()]
        self.assertIn(public_post["id"], public_feed_ids)
        self.assertNotIn(private_post["id"], public_feed_ids)
        self.assertEqual([item["id"] for item in self.client.get(f"/profile/{private_account['user']['id']}").json()["posts"]], [])
        self.assertEqual([item["id"] for item in self.client.get(f"/profile/{private_account['user']['id']}", headers=private_headers).json()["posts"]], [private_post["id"]])
        explore_ids = [item["id"] for item in self.client.get("/explore").json()["posts"]]
        self.assertIn(public_post["id"], explore_ids)
        self.assertNotIn(private_post["id"], explore_ids)
        self.assertEqual(self.client.get("/users/search?q=hiddencreator").json(), [])

    def test_public_collage_contains_only_public_image_posts(self):
        public_account = self.register("Collage Public", "collagepublic", "collagepublic@example.com")
        private_account = self.register("Collage Private", "collageprivate", "collageprivate@example.com", is_private=True)
        public_headers = self.auth_headers(public_account)
        private_headers = self.auth_headers(private_account)
        public_post = self.client.post("/posts", json={"text": "![Spring editorial](https://images.example/spring.jpg)"}, headers=public_headers).json()
        private_post = self.client.post("/posts", json={"text": "![Private shot](https://images.example/private.jpg)"}, headers=private_headers).json()

        response = self.client.get("/posts/public-collage")
        self.assertEqual(response.status_code, 200)
        items = response.json()
        self.assertIn({"id": public_post["id"], "username": "collagepublic", "handle": "collagepublic", "caption": "Spring editorial", "image_url": "https://images.example/spring.jpg", "is_private": False}, items)
        self.assertNotIn(private_post["id"], [item["id"] for item in items])
        self.assertTrue(all(item["is_private"] is False for item in items))

    def test_social_lifecycle_and_guards(self):
        first = self.register("Asha Rao", "asharao", "asha@example.com")
        second = self.register("Ravi Shah", "ravishah", "ravi@example.com")
        first_headers = self.auth_headers(first)
        second_headers = self.auth_headers(second)
        post = self.client.post("/posts", json={"text": "A social test post"}, headers=first_headers).json()

        self.assertEqual(self.client.post(f"/posts/{post['id']}/like", headers=second_headers).status_code, 200)
        self.assertEqual(self.client.post(f"/posts/{post['id']}/like", headers=second_headers).status_code, 409)
        self.assertEqual(self.client.delete(f"/posts/{post['id']}/like", headers=second_headers).status_code, 200)

        comment = self.client.post(f"/posts/{post['id']}/comments", json={"content": "Nice work"}, headers=second_headers).json()
        self.assertEqual(self.client.delete(f"/posts/comments/{comment['id']}", headers=first_headers).status_code, 403)
        self.assertEqual(self.client.delete(f"/posts/comments/{comment['id']}", headers=second_headers).status_code, 204)

        target_id = first["user"]["id"]
        self.assertEqual(self.client.post(f"/users/{target_id}/follow", headers=second_headers).status_code, 200)
        self.assertEqual(self.client.post(f"/users/{target_id}/follow", headers=second_headers).status_code, 409)
        self.assertEqual(self.client.delete(f"/users/{target_id}/follow", headers=second_headers).status_code, 200)
        self.assertEqual(self.client.get("/users/search?q=asha").status_code, 200)
        self.assertEqual(self.client.get("/explore").status_code, 200)

    def test_public_social_lists_are_bounded_and_paginated(self):
        from app.database.session import SessionLocal
        from app.models import Comment, Follow, Post, User

        account = self.register("Page Owner", "pageowner", "pageowner@example.com")
        owner_id = account["user"]["id"]
        with SessionLocal() as db:
            posts = [Post(user_id=owner_id, content=f"Page test post {index}") for index in range(25)]
            db.add_all(posts)
            db.flush()
            db.add_all([Comment(post_id=posts[0].id, user_id=owner_id, content=f"Comment {index}") for index in range(25)])
            followers = [User(name=f"Follower {index}", username=f"follower{index}{uuid4().hex[:6]}", email=f"{uuid4().hex}@example.com") for index in range(25)]
            db.add_all(followers)
            db.flush()
            db.add_all([Follow(follower_id=follower.id, following_id=owner_id) for follower in followers])
            db.commit()
            comment_post_id = posts[0].id

        feed_page = self.client.get("/posts?limit=5&offset=5")
        self.assertEqual(feed_page.status_code, 200)
        self.assertEqual(len(feed_page.json()), 5)
        profile_page = self.client.get(f"/profile/{owner_id}?limit=5&offset=20")
        self.assertEqual(profile_page.status_code, 200)
        self.assertEqual(profile_page.json()["posts_count"], 25)
        self.assertEqual(len(profile_page.json()["posts"]), 5)
        comment_page = self.client.get(f"/posts/{comment_post_id}/comments?limit=5&offset=20")
        self.assertEqual(comment_page.status_code, 200)
        self.assertEqual(len(comment_page.json()), 5)
        follower_page = self.client.get(f"/users/{owner_id}/followers?limit=5&offset=20")
        self.assertEqual(follower_page.status_code, 200)
        self.assertEqual(len(follower_page.json()), 5)
        self.assertEqual(self.client.get("/posts?limit=101").status_code, 422)

    def test_whitespace_only_name_is_rejected(self):
        response = self.client.post("/auth/register", json={"name": "   ", "username": "blankname", "email": "blank@example.com", "password": "a secure test password"})
        self.assertEqual(response.status_code, 422)
        account = self.register("Valid Name", "validname", "valid@example.com")
        headers = self.auth_headers(account)
        self.assertEqual(self.client.put("/profile/me", json={"name": "  "}, headers=headers).status_code, 422)

    def test_request_metadata_headers_are_added(self):
        request_id = "test-request-id-001"
        response = self.client.get("/health", headers={"X-Request-ID": request_id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Request-ID"], request_id)
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")


if __name__ == "__main__":
    unittest.main()
