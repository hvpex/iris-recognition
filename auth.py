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

from utils import RIGHT_EYE_IDXS, build_template, compare_templates, normalize_eye_crop


user_id = input("Введите user_id для проверки: ").strip()
template_path = os.path.join("templates", f"{user_id}.npy")

if not os.path.exists(template_path):
    raise FileNotFoundError(f"Шаблон не найден: {template_path}")

stored_template = np.load(template_path)

mp_face_mesh = mp.solutions.face_mesh
face_mesh = mp_face_mesh.FaceMesh(
    static_image_mode=False,
    max_num_faces=1,
    refine_landmarks=True,
    min_detection_confidence=0.5,
    min_tracking_confidence=0.5,
)

cap = cv2.VideoCapture(0)

print("Нажмите SPACE для проверки, ESC для выхода.")
threshold = 0.92

while True:
    ok, frame = cap.read()
    if not ok:
        print("Не удалось получить кадр.")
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

    cv2.imshow("Auth", preview)
    key = cv2.waitKey(1) & 0xFF

    if key == 27:
        break

    if key == 32 and eye_crop is not None:
        current_template = build_template(eye_crop)
        score = compare_templates(current_template, stored_template)

        print(f"Similarity score: {score:.4f}")
        if score >= threshold:
            print("ACCESS GRANTED")
        else:
            print("ACCESS DENIED")

cap.release()
cv2.destroyAllWindows()
face_mesh.close()
