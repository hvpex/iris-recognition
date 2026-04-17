# Iris Access

Python-прототип авторизации пользователей с проверкой по радужке глаза.

## Что нужно установить

Создайте виртуальное окружение:

```bash
python -m venv .venv
```

Активируйте окружение:

```bash
.\.venv\Scripts\activate
```

Установите библиотеки:

```bash
pip install numpy opencv-python mediapipe pillow
```

Если `opencv-python` уже установлен, но камера или окна OpenCV работают нестабильно, можно заменить его на:

```bash
pip uninstall opencv-python
pip install opencv-contrib-python
```

`tkinter` используется для интерфейса. В стандартной установке Python для Windows он обычно уже включен.

## Запуск

```bash
python main.py
```

При первом запуске приложение создаст локальную базу `users.db`, папку `templates/` для биометрических шаблонов и папку `logs/` для журнала проверок.

Стартовый администратор:

```text
login: admin
password: admin123
```
