# -*- coding: utf-8 -*-

import tkinter as tk

from auth_manager import AuthManager
from biometric_manager import BiometricManager
from database import Database
from ui import IrisAuthUI
from user_manager import UserManager


def main():
    database = Database()
    auth_manager = AuthManager(database)
    auth_manager.seed_admin()

    user_manager = UserManager(database, auth_manager)
    user_manager.seed_users_from_templates()

    biometric_manager = BiometricManager()

    root = tk.Tk()
    IrisAuthUI(root, database, auth_manager, user_manager, biometric_manager)
    root.mainloop()


if __name__ == "__main__":
    main()
