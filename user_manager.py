# -*- coding: utf-8 -*-

import shutil
from pathlib import Path


class UserManager:
    def __init__(self, database, auth_manager, templates_root="templates"):
        self.database = database
        self.auth_manager = auth_manager
        self.templates_root = Path(templates_root)
        self.templates_root.mkdir(parents=True, exist_ok=True)

    def list_users(self):
        return self.database.list_users()

    def get_user(self, login):
        return self.database.get_user_by_login(login)

    def create_user(self, full_name, login, password, role, department="", position=""):
        self._validate_login(login)
        if role not in ("admin", "user"):
            raise ValueError("Роль должна быть admin или user.")
        if self.database.get_user_by_login(login):
            raise ValueError("Пользователь с таким логином уже существует.")
        if not password:
            raise ValueError("Пароль не может быть пустым.")

        self.database.create_user(
            {
                "full_name": full_name.strip(),
                "login": login.strip(),
                "password_hash": self.auth_manager.hash_password(password),
                "role": role,
                "department": department.strip(),
                "position": position.strip(),
            }
        )

    def update_user(self, original_login, full_name, password, role, department="", position=""):
        user = self.database.get_user_by_login(original_login)
        if user is None:
            raise ValueError("Пользователь не найден.")
        if role not in ("admin", "user"):
            raise ValueError("Роль должна быть admin или user.")

        data = {
            "full_name": full_name.strip(),
            "role": role,
            "department": department.strip(),
            "position": position.strip(),
        }
        if password:
            data["password_hash"] = self.auth_manager.hash_password(password)
        self.database.update_user(original_login, data)

    def delete_user(self, login):
        if login == "admin":
            raise ValueError("Встроенного администратора нельзя удалить.")
        self.database.delete_user(login)
        self.delete_templates(login)

    def template_count(self, login):
        user_dir = self.templates_root / login
        if not user_dir.is_dir():
            return 0
        return len(list(user_dir.glob("sample_*.npy")))

    def biometric_status(self, login):
        count = self.template_count(login)
        if count >= 6:
            return "готова"
        if count:
            return "нужно больше шаблонов"
        return "не зарегистрирована"

    def delete_templates(self, login):
        user_dir = self.templates_root / login
        if user_dir.exists():
            shutil.rmtree(user_dir)

    def seed_users_from_templates(self):
        for user_dir in sorted(self.templates_root.iterdir()):
            if not user_dir.is_dir():
                continue
            login = user_dir.name
            if self.database.get_user_by_login(login):
                continue
            self.database.create_user(
                {
                    "full_name": login.replace("_", " ").title(),
                    "login": login,
                    "password_hash": self.auth_manager.hash_password("user123"),
                    "role": "user",
                    "department": "Demo",
                    "position": "Demo user",
                }
            )

    def _validate_login(self, login):
        if not login or not login.strip():
            raise ValueError("Логин не может быть пустым.")
        if any(ch in login for ch in "\\/:*?\"<>| "):
            raise ValueError("Логин не должен содержать пробелы и символы пути.")
