# -*- coding: utf-8 -*-

import os

import cv2
import numpy as np


LEFT_EYE_IDXS = [33, 133, 160, 159, 158, 144, 145, 153]
RIGHT_EYE_IDXS = [362, 263, 387, 386, 385, 373, 374, 380]


def ensure_dirs():
    os.makedirs("templates", exist_ok=True)
    os.makedirs("logs", exist_ok=True)


def normalize_eye_crop(frame, eye_points, padding=12, out_size=(160, 100)):
    """
    Вырезает прямоугольную область глаза по landmark-точкам.
    """
    h, w = frame.shape[:2]
    pts = np.array(eye_points, dtype=np.int32)

    x_min = max(np.min(pts[:, 0]) - padding, 0)
    y_min = max(np.min(pts[:, 1]) - padding, 0)
    x_max = min(np.max(pts[:, 0]) + padding, w)
    y_max = min(np.max(pts[:, 1]) + padding, h)

    crop = frame[y_min:y_max, x_min:x_max]
    if crop.size == 0:
        return None

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    gray = cv2.resize(gray, out_size)

    return gray


def _fallback_iris_mask(shape):
    """
    Запасная маска: центральное кольцо, если круги не найдены.
    """
    h, w = shape[:2]
    cx, cy = w // 2, h // 2

    inner_r = max(6, int(min(w, h) * 0.12))
    outer_r = max(inner_r + 6, int(min(w, h) * 0.28))

    yy, xx = np.ogrid[:h, :w]
    dist2 = (xx - cx) ** 2 + (yy - cy) ** 2

    mask = np.zeros((h, w), dtype=np.uint8)
    ring = (dist2 >= inner_r**2) & (dist2 <= outer_r**2)
    mask[ring] = 255
    return mask, (cx, cy, inner_r, outer_r)


def segment_iris_region(eye_img):
    """
    Пытается выделить область радужки:
    1. Ищет темный круг, похожий на зрачок.
    2. Строит внешнее кольцо радужки вокруг него.
    3. Возвращает нормализованное изображение глаза, маску радужки
       и отладочную информацию.
    """
    if eye_img is None:
        return None, None, None

    img = eye_img.copy()
    h, w = img.shape[:2]

    # Дополнительное сглаживание для HoughCircles.
    blur = cv2.medianBlur(img, 5)

    min_radius = max(5, int(min(w, h) * 0.07))
    max_radius = max(min_radius + 2, int(min(w, h) * 0.20))

    circles = cv2.HoughCircles(
        blur,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=max(12, int(min(w, h) * 0.20)),
        param1=80,
        param2=14,
        minRadius=min_radius,
        maxRadius=max_radius,
    )

    if circles is None:
        mask, debug_info = _fallback_iris_mask(img.shape)
        return img, mask, debug_info

    circles = np.round(circles[0, :]).astype(int)

    # Берем круг, который ближе к центру изображения.
    cx_img, cy_img = w // 2, h // 2

    best = None
    best_score = None
    for c in circles:
        x, y, r = c
        center_dist = np.hypot(x - cx_img, y - cy_img)
        score = center_dist + abs(r - (min(w, h) * 0.12)) * 0.3
        if best_score is None or score < best_score:
            best_score = score
            best = (x, y, r)

    px, py, pupil_r = best

    iris_inner_r = max(4, int(pupil_r * 1.15))
    iris_outer_r = max(iris_inner_r + 6, int(pupil_r * 2.7))

    yy, xx = np.ogrid[:h, :w]
    dist2 = (xx - px) ** 2 + (yy - py) ** 2

    mask = np.zeros((h, w), dtype=np.uint8)
    ring = (dist2 >= iris_inner_r**2) & (dist2 <= iris_outer_r**2)
    mask[ring] = 255

    return img, mask, (px, py, iris_inner_r, iris_outer_r)


def create_iris_debug_view(eye_img):
    """
    Создает отладочное изображение:
    - исходный crop глаза;
    - найденная маска радужки;
    - окружности поверх изображения.
    """
    if eye_img is None:
        return None

    img, mask, debug = segment_iris_region(eye_img)
    if img is None or mask is None:
        return None

    dbg = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)

    ys, xs = np.where(mask > 0)
    if len(xs) > 0 and debug is not None:
        cx, cy, r1, r2 = debug
        cv2.circle(dbg, (int(cx), int(cy)), int(r1), (255, 180, 120), 1, cv2.LINE_AA)
        cv2.circle(dbg, (int(cx), int(cy)), int(r2), (155, 140, 255), 1, cv2.LINE_AA)
        cv2.circle(dbg, (int(cx), int(cy)), 2, (120, 255, 180), -1, cv2.LINE_AA)

    # Полупрозрачная маска.
    overlay = dbg.copy()
    overlay[mask > 0] = (180, 150, 255)
    cv2.addWeighted(overlay, 0.22, dbg, 0.78, 0, dbg)

    return dbg


def build_template(eye_img, out_size=(64, 64)):
    """
    Формирует шаблон именно по выделенной области радужки.

    Шаблон:
    - нормализует глаз;
    - выделяет маску радужки;
    - берет bounding box маски;
    - приводит область к фиксированному размеру;
    - маскирует лишние пиксели;
    - превращает результат в вектор.
    """
    if eye_img is None:
        return None

    img, mask, _ = segment_iris_region(eye_img)
    if img is None or mask is None:
        return None

    ys, xs = np.where(mask > 0)
    if len(xs) == 0 or len(ys) == 0:
        return None

    x1, x2 = xs.min(), xs.max()
    y1, y2 = ys.min(), ys.max()

    iris_crop = img[y1 : y2 + 1, x1 : x2 + 1]
    iris_mask = mask[y1 : y2 + 1, x1 : x2 + 1]

    if iris_crop.size == 0:
        return None

    iris_crop = cv2.resize(iris_crop, out_size, interpolation=cv2.INTER_AREA)
    iris_mask = cv2.resize(iris_mask, out_size, interpolation=cv2.INTER_NEAREST)

    iris_crop = cv2.GaussianBlur(iris_crop, (3, 3), 0)
    iris_crop = iris_crop.astype(np.float32) / 255.0
    iris_mask = (iris_mask > 0).astype(np.float32)

    iris_crop = iris_crop * iris_mask

    vec = iris_crop.flatten()
    norm = np.linalg.norm(vec)
    if norm > 1e-8:
        vec = vec / norm

    return vec.astype(np.float32)


def compare_templates(t1, t2):
    """
    Косинусное сходство: ближе к 1 значит больше похоже.
    """
    if t1 is None or t2 is None:
        return 0.0

    denom = (np.linalg.norm(t1) * np.linalg.norm(t2)) + 1e-8
    return float(np.dot(t1, t2) / denom)
