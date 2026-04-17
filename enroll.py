# -*- coding: utf-8 -*-

import os

os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("ABSL_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import cv2
import mediapipe as mp
import numpy as np

try:
    from absl import logging as absl_logging

    absl_logging.set_verbosity(absl_logging.ERROR)
except Exception:
    pass

from utils import RIGHT_EYE_IDXS, build_template, ensure_dirs, normalize_eye_crop


ensure_dirs()

user_id = input("Введите user_id для регистрации: ").strip()
if not user_id:
    raise ValueError("user_id пустой")

mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)

cap = cv2.VideoCapture(0)
samples = []

print("Нажимайте S для сохранения удачного кадра глаза, ESC для выхода.")
print("Нужно собрать 10 кадров.")

while True:
    ok, frame = cap.read()
    if not ok:
        print("Не удалось получить кадр с камеры.")
        break

    frame = cv2.flip(frame, 1)
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = face_mesh.process(rgb)

    preview = frame.copy()
    eye_crop = None

    if result.multi_face_landmarks:
        landmarks = result.multi_face_landmarks[0].landmark
        h, w = frame.shape[:2]

        eye_points = []
        for idx in RIGHT_EYE_IDXS:
            x = int(landmarks[idx].x * w)
            y = int(landmarks[idx].y * h)
            eye_points.append((x, y))
            cv2.circle(preview, (x, y), 2, (0, 255, 0), -1)

        eye_crop = normalize_eye_crop(frame, eye_points)

        if eye_crop is not None:
            cv2.imshow("Eye crop", eye_crop)

    cv2.putText(
        preview,
        f"Saved samples: {len(samples)}/10",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        (0, 255, 0),
        2,
    )

    cv2.imshow("Enroll", preview)
    key = cv2.waitKey(1) & 0xFF

    if key == 27:
        break

    if key == ord("s") and eye_crop is not None:
        template = build_template(eye_crop)
        samples.append(template)
        print(f"Сохранен образец {len(samples)}/10")

        if len(samples) >= 10:
            break

cap.release()
cv2.destroyAllWindows()
face_mesh.close()

if len(samples) < 3:
    print("Слишком мало образцов, регистрация отменена.")
    raise SystemExit

final_template = np.mean(np.stack(samples), axis=0)
template_path = os.path.join("templates", f"{user_id}.npy")
np.save(template_path, final_template)

print(f"Регистрация завершена. Шаблон сохранен: {template_path}")
