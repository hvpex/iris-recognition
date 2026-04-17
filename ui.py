# -*- coding: utf-8 -*-

import tkinter as tk
from tkinter import messagebox, ttk


class Palette:
    BG = "#111219"
    SURFACE = "#191B27"
    SURFACE_2 = "#202334"
    INPUT = "#151824"
    STROKE = "#30364C"
    TEXT = "#F3F4F8"
    MUTED = "#A9AEC2"
    ACCENT = "#9B8CFF"
    ACCENT_2 = "#B7A9FF"
    GREEN = "#78E6B5"
    RED = "#FF8C9D"
    YELLOW = "#FFD98E"


class IrisAuthUI:
    def __init__(self, root, database, auth_manager, user_manager, biometric_manager):
        self.root = root
        self.database = database
        self.auth_manager = auth_manager
        self.user_manager = user_manager
        self.biometric_manager = biometric_manager
        self.current_user = None
        self.selected_login = None

        self.root.title("Iris Access")
        self.root.geometry("1120x720")
        self.root.minsize(980, 640)
        self.root.configure(bg=Palette.BG)

        self._setup_style()
        self.show_login()

    def _setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Root.TFrame", background=Palette.BG)
        style.configure("Card.TFrame", background=Palette.SURFACE)
        style.configure("Card2.TFrame", background=Palette.SURFACE_2)
        style.configure("TLabel", background=Palette.BG, foreground=Palette.TEXT, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=Palette.BG, foreground=Palette.MUTED, font=("Segoe UI", 10))
        style.configure("Title.TLabel", background=Palette.BG, foreground=Palette.TEXT, font=("Segoe UI", 26, "bold"))
        style.configure("CardTitle.TLabel", background=Palette.SURFACE, foreground=Palette.TEXT, font=("Segoe UI", 13, "bold"))
        style.configure("CardText.TLabel", background=Palette.SURFACE, foreground=Palette.MUTED, font=("Segoe UI", 10))
        style.configure("Card2Title.TLabel", background=Palette.SURFACE_2, foreground=Palette.TEXT, font=("Segoe UI", 13, "bold"))
        style.configure("Card2Text.TLabel", background=Palette.SURFACE_2, foreground=Palette.MUTED, font=("Segoe UI", 10))
        style.configure("Soft.TButton", background=Palette.SURFACE_2, foreground=Palette.TEXT, borderwidth=0, padding=10, font=("Segoe UI", 10, "bold"))
        style.map("Soft.TButton", background=[("active", "#2B3045")])
        style.configure("Accent.TButton", background=Palette.ACCENT, foreground="white", borderwidth=0, padding=11, font=("Segoe UI", 10, "bold"))
        style.map("Accent.TButton", background=[("active", Palette.ACCENT_2)])
        style.configure("Danger.TButton", background="#73414B", foreground="white", borderwidth=0, padding=10, font=("Segoe UI", 10, "bold"))
        style.map("Danger.TButton", background=[("active", "#8B4D5A")])
        style.configure("Treeview", background=Palette.INPUT, fieldbackground=Palette.INPUT, foreground=Palette.TEXT, rowheight=30, borderwidth=0, font=("Segoe UI", 10))
        style.map("Treeview", background=[("selected", "#363D5C")], foreground=[("selected", "white")])
        style.configure("Treeview.Heading", background=Palette.SURFACE_2, foreground=Palette.TEXT, relief="flat", font=("Segoe UI", 10, "bold"))
        style.configure("TCombobox", fieldbackground=Palette.INPUT, background=Palette.INPUT, foreground=Palette.TEXT, arrowcolor=Palette.TEXT)

    def clear(self):
        for child in self.root.winfo_children():
            child.destroy()

    def card(self, parent, style="Card.TFrame", padding=18):
        frame = ttk.Frame(parent, style=style, padding=padding)
        return frame

    def entry(self, parent, textvariable=None, show=None):
        entry = tk.Entry(
            parent,
            textvariable=textvariable,
            show=show,
            bg=Palette.INPUT,
            fg=Palette.TEXT,
            insertbackground=Palette.TEXT,
            relief="flat",
            bd=0,
            font=("Segoe UI", 11),
        )
        return entry

    def show_login(self):
        self.clear()
        wrap = ttk.Frame(self.root, style="Root.TFrame", padding=34)
        wrap.pack(fill="both", expand=True)

        ttk.Label(wrap, text="Iris Access", style="Title.TLabel").pack(anchor="w")
        ttk.Label(wrap, text="Авторизация с проверкой по радужке", style="Muted.TLabel").pack(anchor="w", pady=(4, 30))

        panel = self.card(wrap)
        panel.place(relx=0.5, rely=0.48, anchor="center", width=420)

        ttk.Label(panel, text="Вход в систему", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 18))
        ttk.Label(panel, text="Логин", style="CardText.TLabel").pack(anchor="w")
        self.login_var = tk.StringVar()
        self.login_entry = self.entry(panel, self.login_var)
        self.login_entry.pack(fill="x", ipady=9, pady=(6, 14))

        ttk.Label(panel, text="Пароль", style="CardText.TLabel").pack(anchor="w")
        self.password_var = tk.StringVar()
        password_entry = self.entry(panel, self.password_var, show="*")
        password_entry.pack(fill="x", ipady=9, pady=(6, 18))
        password_entry.bind("<Return>", lambda _event: self.handle_login())

        ttk.Button(panel, text="Войти", style="Accent.TButton", command=self.handle_login).pack(fill="x")
        hint = "admin / admin123"
        ttk.Label(panel, text=hint, style="CardText.TLabel").pack(anchor="w", pady=(16, 0))
        self.login_entry.focus_set()

    def handle_login(self):
        login = self.login_var.get().strip()
        password = self.password_var.get()
        user = self.auth_manager.authenticate(login, password)
        if user is None:
            messagebox.showerror("Вход", "Неверный логин или пароль.")
            return

        if user.role == "admin":
            self.database.set_last_login(user.login)
            self.current_user = self.database.get_user_by_login(user.login)
            self.show_admin()
            return

        try:
            messagebox.showinfo("Биометрия", "Сейчас откроется окно камеры. Нажмите SPACE для проверки 7 кадров.")
            result = self.biometric_manager.verify(user.login)
        except Exception as exc:
            messagebox.showerror("Биометрия", str(exc))
            return

        if not result.success:
            messagebox.showerror(
                "Доступ запрещен",
                f"Средний score: {result.avg_score:.4f}\nУспешных кадров: {result.passed_frames}/{result.valid_frames}",
            )
            return

        self.database.set_last_login(user.login)
        self.current_user = self.database.get_user_by_login(user.login)
        self.show_user_cabinet()

    def show_admin(self):
        self.clear()
        root = ttk.Frame(self.root, style="Root.TFrame", padding=24)
        root.pack(fill="both", expand=True)

        header = ttk.Frame(root, style="Root.TFrame")
        header.pack(fill="x", pady=(0, 18))
        ttk.Label(header, text="Административная панель", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Выйти", style="Soft.TButton", command=self.show_login).pack(side="right")

        content = ttk.Frame(root, style="Root.TFrame")
        content.pack(fill="both", expand=True)

        left = self.card(content)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        right = self.card(content, padding=16)
        right.pack(side="right", fill="y")
        right.configure(width=360)
        right.pack_propagate(False)

        ttk.Label(left, text="Пользователи", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 12))
        columns = ("login", "full_name", "role", "department", "position", "templates", "bio")
        self.users_tree = ttk.Treeview(left, columns=columns, show="headings", height=15)
        headings = {
            "login": "Логин",
            "full_name": "ФИО",
            "role": "Роль",
            "department": "Отдел",
            "position": "Должность",
            "templates": "Шаблоны",
            "bio": "Биометрия",
        }
        widths = {"login": 110, "full_name": 180, "role": 70, "department": 120, "position": 140, "templates": 75, "bio": 140}
        for col in columns:
            self.users_tree.heading(col, text=headings[col])
            self.users_tree.column(col, width=widths[col], anchor="w")
        self.users_tree.pack(fill="both", expand=True)
        self.users_tree.bind("<<TreeviewSelect>>", self.on_user_select)

        btns = ttk.Frame(left, style="Card.TFrame")
        btns.pack(fill="x", pady=(12, 0))
        ttk.Button(btns, text="Обновить", style="Soft.TButton", command=self.refresh_users).pack(side="left", padx=(0, 8))
        ttk.Button(btns, text="Удалить пользователя", style="Danger.TButton", command=self.delete_selected_user).pack(side="left")

        self._build_user_form(right)
        self.refresh_users()

    def _build_user_form(self, parent):
        ttk.Label(parent, text="Карточка пользователя", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 14))
        self.form_full_name = tk.StringVar()
        self.form_login = tk.StringVar()
        self.form_password = tk.StringVar()
        self.form_role = tk.StringVar(value="user")
        self.form_department = tk.StringVar()
        self.form_position = tk.StringVar()

        self._form_field(parent, "ФИО", self.form_full_name)
        self.login_form_entry = self._form_field(parent, "Логин", self.form_login)
        self._form_field(parent, "Пароль", self.form_password, show="*")
        ttk.Label(parent, text="Роль", style="CardText.TLabel").pack(anchor="w")
        role = ttk.Combobox(parent, textvariable=self.form_role, values=("user", "admin"), state="readonly")
        role.pack(fill="x", ipady=6, pady=(6, 12))
        self._form_field(parent, "Отдел", self.form_department)
        self._form_field(parent, "Должность", self.form_position)

        ttk.Button(parent, text="Создать", style="Accent.TButton", command=self.create_user).pack(fill="x", pady=(8, 8))
        ttk.Button(parent, text="Сохранить изменения", style="Soft.TButton", command=self.update_user).pack(fill="x", pady=(0, 8))
        ttk.Button(parent, text="Очистить форму", style="Soft.TButton", command=self.clear_form).pack(fill="x", pady=(0, 16))

        ttk.Label(parent, text="Биометрические шаблоны", style="CardTitle.TLabel").pack(anchor="w", pady=(8, 12))
        ttk.Button(parent, text="Зарегистрировать / перерегистрировать", style="Accent.TButton", command=self.enroll_selected_user).pack(fill="x", pady=(0, 8))
        ttk.Button(parent, text="Удалить шаблоны", style="Danger.TButton", command=self.delete_selected_templates).pack(fill="x")

    def _form_field(self, parent, label, variable, show=None):
        ttk.Label(parent, text=label, style="CardText.TLabel").pack(anchor="w")
        entry = self.entry(parent, variable, show=show)
        entry.pack(fill="x", ipady=8, pady=(6, 12))
        return entry

    def refresh_users(self):
        for item in self.users_tree.get_children():
            self.users_tree.delete(item)
        for user in self.user_manager.list_users():
            count = self.user_manager.template_count(user.login)
            bio = self.user_manager.biometric_status(user.login)
            self.users_tree.insert(
                "",
                "end",
                values=(user.login, user.full_name, user.role, user.department, user.position, count, bio),
            )

    def on_user_select(self, _event=None):
        selected = self.users_tree.selection()
        if not selected:
            self.selected_login = None
            return
        values = self.users_tree.item(selected[0])["values"]
        self.selected_login = values[0]
        user = self.user_manager.get_user(self.selected_login)
        if user is None:
            return
        self.form_full_name.set(user.full_name)
        self.form_login.set(user.login)
        self.form_password.set("")
        self.form_role.set(user.role)
        self.form_department.set(user.department)
        self.form_position.set(user.position)
        self.login_form_entry.configure(state="disabled")

    def clear_form(self):
        self.selected_login = None
        for var in (
            self.form_full_name,
            self.form_login,
            self.form_password,
            self.form_department,
            self.form_position,
        ):
            var.set("")
        self.form_role.set("user")
        self.login_form_entry.configure(state="normal")

    def create_user(self):
        try:
            self.user_manager.create_user(
                self.form_full_name.get(),
                self.form_login.get(),
                self.form_password.get(),
                self.form_role.get(),
                self.form_department.get(),
                self.form_position.get(),
            )
        except Exception as exc:
            messagebox.showerror("Создание", str(exc))
            return
        self.clear_form()
        self.refresh_users()

    def update_user(self):
        if not self.selected_login:
            messagebox.showinfo("Редактирование", "Выберите пользователя в списке.")
            return
        try:
            self.user_manager.update_user(
                self.selected_login,
                self.form_full_name.get(),
                self.form_password.get(),
                self.form_role.get(),
                self.form_department.get(),
                self.form_position.get(),
            )
        except Exception as exc:
            messagebox.showerror("Редактирование", str(exc))
            return
        self.refresh_users()

    def delete_selected_user(self):
        if not self.selected_login:
            messagebox.showinfo("Удаление", "Выберите пользователя в списке.")
            return
        if not messagebox.askyesno("Удаление", f"Удалить пользователя {self.selected_login}?"):
            return
        try:
            self.user_manager.delete_user(self.selected_login)
        except Exception as exc:
            messagebox.showerror("Удаление", str(exc))
            return
        self.clear_form()
        self.refresh_users()

    def enroll_selected_user(self):
        login = self.selected_login
        if not login:
            messagebox.showinfo("Биометрия", "Выберите пользователя в списке.")
            return
        try:
            count = self.biometric_manager.enroll(login)
        except Exception as exc:
            messagebox.showerror("Биометрия", str(exc))
            return
        messagebox.showinfo("Биометрия", f"Сохранено шаблонов: {count}")
        self.refresh_users()

    def delete_selected_templates(self):
        login = self.selected_login
        if not login:
            messagebox.showinfo("Биометрия", "Выберите пользователя в списке.")
            return
        if not messagebox.askyesno("Биометрия", f"Удалить все шаблоны пользователя {login}?"):
            return
        self.biometric_manager.delete_templates(login)
        self.refresh_users()

    def show_user_cabinet(self):
        self.clear()
        user = self.current_user
        wrap = ttk.Frame(self.root, style="Root.TFrame", padding=34)
        wrap.pack(fill="both", expand=True)

        header = ttk.Frame(wrap, style="Root.TFrame")
        header.pack(fill="x", pady=(0, 22))
        ttk.Label(header, text="Личный кабинет", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Выйти", style="Soft.TButton", command=self.show_login).pack(side="right")

        card = self.card(wrap, padding=24)
        card.pack(fill="x")
        ttk.Label(card, text=user.full_name, style="CardTitle.TLabel").pack(anchor="w", pady=(0, 16))

        info = [
            ("ФИО", user.full_name),
            ("Логин", user.login),
            ("Роль", user.role),
            ("Отдел", user.department or "-"),
            ("Должность", user.position or "-"),
            ("Дата регистрации", user.registered_at),
            ("Последний вход", user.last_login or "-"),
            ("Количество шаблонов", str(self.user_manager.template_count(user.login))),
            ("Статус биометрии", self.user_manager.biometric_status(user.login)),
        ]

        grid = ttk.Frame(card, style="Card.TFrame")
        grid.pack(fill="x")
        for index, (label, value) in enumerate(info):
            row = index // 2
            col = (index % 2) * 2
            ttk.Label(grid, text=label, style="CardText.TLabel").grid(row=row, column=col, sticky="w", pady=7, padx=(0, 12))
            tk.Label(
                grid,
                text=value,
                bg=Palette.SURFACE,
                fg=Palette.TEXT,
                font=("Segoe UI", 11, "bold"),
                anchor="w",
            ).grid(row=row, column=col + 1, sticky="ew", pady=7, padx=(0, 28))
        grid.columnconfigure(1, weight=1)
        grid.columnconfigure(3, weight=1)
