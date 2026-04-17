# -*- coding: utf-8 -*-

import base64
import hashlib
import hmac
import os


class AuthManager:
    def __init__(self, database):
        self.database = database

    def hash_password(self, password):
        salt = os.urandom(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
        return "pbkdf2_sha256$200000${}${}".format(
            base64.b64encode(salt).decode("ascii"),
            base64.b64encode(digest).decode("ascii"),
        )

    def verify_password(self, password, encoded):
        try:
            algo, rounds, salt_b64, digest_b64 = encoded.split("$", 3)
            if algo != "pbkdf2_sha256":
                return False
            salt = base64.b64decode(salt_b64)
            expected = base64.b64decode(digest_b64)
            actual = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, int(rounds)
            )
            return hmac.compare_digest(actual, expected)
        except Exception:
            return False

    def authenticate(self, login, password):
        user = self.database.get_user_by_login(login)
        if user is None or not user.is_active:
            return None
        if not self.verify_password(password, user.password_hash):
            return None
        return user

    def seed_admin(self):
        if self.database.get_user_by_login("admin"):
            return
        self.database.create_user(
            {
                "full_name": "System Administrator",
                "login": "admin",
                "password_hash": self.hash_password("admin123"),
                "role": "admin",
                "department": "Security",
                "position": "Administrator",
            }
        )
