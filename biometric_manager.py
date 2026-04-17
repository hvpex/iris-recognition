# -*- coding: utf-8 -*-

import csv
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

os.environ.setdefault("GLOG_minloglevel", "2")
os.environ.setdefault("ABSL_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

import cv2
import mediapipe as mp
import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    from absl import logging as absl_logging

    absl_logging.set_verbosity(absl_logging.ERROR)
except Exception:
    pass

from utils import (
    RIGHT_EYE_IDXS,
    build_template,
    compare_templates,
    create_iris_debug_view,
    ensure_dirs,
    normalize_eye_crop,
)


@dataclass
class VerificationResult:
    success: bool
    avg_score: float
    passed_frames: int
    valid_frames: int
    threshold: float


class BiometricManager:
    def __init__(
        self,
        templates_root="templates",
        threshold=0.92,
        samples_target=18,
        min_enroll_samples=6,
        verify_frames=7,
        min_pass_frames=5,
    ):
        ensure_dirs()
        self.templates_root = Path(templates_root)
        self.templates_root.mkdir(parents=True, exist_ok=True)
        self.threshold = threshold
        self.samples_target = samples_target
        self.min_enroll_samples = min_enroll_samples
        self.verify_frames = verify_frames
        self.min_pass_frames = min_pass_frames
        Path("logs").mkdir(exist_ok=True)

    def load_templates(self, login):
        user_dir = self.templates_root / login
        if not user_dir.is_dir():
            return []
        templates = []
        for path in sorted(user_dir.glob("sample_*.npy")):
            try:
                templates.append(np.load(path))
            except Exception:
                continue
        return templates

    def save_templates(self, login, templates):
        user_dir = self.templates_root / login
        user_dir.mkdir(parents=True, exist_ok=True)
        for path in user_dir.glob("*.npy"):
            path.unlink()
        for index, template in enumerate(templates, start=1):
            np.save(user_dir / f"sample_{index:02d}.npy", template)

    def delete_templates(self, login):
        user_dir = self.templates_root / login
        if not user_dir.is_dir():
            return
        for path in user_dir.glob("*.npy"):
            path.unlink()
        try:
            user_dir.rmdir()
        except OSError:
            pass

    def compare_with_bank(self, current_template, template_bank):
        if current_template is None or not template_bank:
            return 0.0
        scores = sorted(
            (compare_templates(current_template, ref) for ref in template_bank),
            reverse=True,
        )
        return float(np.mean(scores[:3])) if scores else 0.0

    def enroll(self, login, status_callback=None):
        samples = []
        face_mesh = self._create_face_mesh()
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            face_mesh.close()
            raise RuntimeError("Не удалось открыть камеру.")

        window_name = "Iris ID - enrollment"
        eye_window = "Iris ID - eye"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 980, 680)
        cv2.namedWindow(eye_window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(eye_window, 420, 220)

        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                frame = cv2.flip(frame, 1)
                preview, eye_crop = self._process_preview(frame, face_mesh, eye_window)

                self._draw_panel(
                    preview,
                    [
                        f"Пользователь: {login}",
                        f"Сохранено: {len(samples)}/{self.samples_target}",
                        "S - сохранить кадр",
                        "ESC - отменить",
                    ],
                    "Регистрация радужки",
                )

                cv2.imshow(window_name, preview)
                key = cv2.waitKey(1) & 0xFF
                if key == 27:
                    break
                if key == ord("s") and eye_crop is not None:
                    template = build_template(eye_crop)
                    if template is not None:
                        samples.append(template)
                        if status_callback:
                            status_callback(f"Сохранен шаблон {len(samples)}/{self.samples_target}")
                    if len(samples) >= self.samples_target:
                        break
        finally:
            cap.release()
            cv2.destroyAllWindows()
            face_mesh.close()

        valid_samples = [sample for sample in samples if sample is not None]
        if len(valid_samples) < self.min_enroll_samples:
            raise RuntimeError(
                f"Недостаточно качественных шаблонов: {len(valid_samples)}/{self.min_enroll_samples}."
            )
        self.save_templates(login, valid_samples)
        return len(valid_samples)

    def verify(self, login, threshold=None, status_callback=None):
        threshold = self.threshold if threshold is None else threshold
        template_bank = self.load_templates(login)
        if not template_bank:
            raise RuntimeError("Для пользователя нет биометрических шаблонов.")

        face_mesh = self._create_face_mesh()
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            face_mesh.close()
            raise RuntimeError("Не удалось открыть камеру.")

        window_name = "Iris ID - verification"
        eye_window = "Iris ID - eye"
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 980, 680)
        cv2.namedWindow(eye_window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(eye_window, 420, 220)

        result = None
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                frame = cv2.flip(frame, 1)
                preview, _ = self._process_preview(frame, face_mesh, eye_window)
                self._draw_panel(
                    preview,
                    [
                        f"Пользователь: {login}",
                        f"Порог: {threshold:.2f}",
                        "SPACE - проверить 7 кадров",
                        "ESC - отменить",
                    ],
                    "Биометрическая проверка",
                )
                cv2.imshow(window_name, preview)
                key = cv2.waitKey(1) & 0xFF
                if key == 27:
                    break
                if key == 32:
                    result = self._verify_frames(cap, face_mesh, template_bank, threshold)
                    self._write_auth_log(login, result)
                    if status_callback:
                        status_callback(
                            f"avg={result.avg_score:.4f}, pass={result.passed_frames}/{result.valid_frames}"
                        )
                    break
        finally:
            cap.release()
            cv2.destroyAllWindows()
            face_mesh.close()

        if result is None:
            raise RuntimeError("Проверка отменена.")
        return result

    def _verify_frames(self, cap, face_mesh, template_bank, threshold):
        scores = []
        passed = 0
        attempts = 0
        max_attempts = self.verify_frames * 3
        while len(scores) < self.verify_frames and attempts < max_attempts:
            attempts += 1
            ok, frame = cap.read()
            if not ok:
                continue
            frame = cv2.flip(frame, 1)
            eye_crop = self._extract_eye_crop(frame, face_mesh)
            if eye_crop is None:
                continue
            current = build_template(eye_crop)
            if current is None:
                continue
            score = self.compare_with_bank(current, template_bank)
            scores.append(score)
            if score >= threshold:
                passed += 1

        avg_score = float(np.mean(scores)) if scores else 0.0
        decision_scores = sorted(scores, reverse=True)[: self.min_pass_frames]
        decision_avg = float(np.mean(decision_scores)) if decision_scores else 0.0
        success = passed >= self.min_pass_frames and decision_avg >= threshold
        return VerificationResult(success, avg_score, passed, len(scores), threshold)

    def _extract_eye_crop(self, frame, face_mesh):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = face_mesh.process(rgb)
        if not result.multi_face_landmarks:
            return None
        landmarks = result.multi_face_landmarks[0].landmark
        h, w = frame.shape[:2]
        eye_points = [(int(landmarks[idx].x * w), int(landmarks[idx].y * h)) for idx in RIGHT_EYE_IDXS]
        return normalize_eye_crop(frame, eye_points)

    def _process_preview(self, frame, face_mesh, eye_window):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = face_mesh.process(rgb)
        preview = frame.copy()
        eye_crop = None

        if result.multi_face_landmarks:
            landmarks = result.multi_face_landmarks[0].landmark
            h, w = preview.shape[:2]
            eye_points = []
            for idx in RIGHT_EYE_IDXS:
                x = int(landmarks[idx].x * w)
                y = int(landmarks[idx].y * h)
                eye_points.append((x, y))
                cv2.circle(preview, (x, y), 2, (186, 174, 255), -1, cv2.LINE_AA)
            eye_crop = normalize_eye_crop(frame, eye_points)
            if eye_crop is not None:
                eye_bgr = create_iris_debug_view(eye_crop)
                if eye_bgr is None:
                    eye_bgr = cv2.cvtColor(eye_crop, cv2.COLOR_GRAY2BGR)
                cv2.imshow(eye_window, eye_bgr)

        return preview, eye_crop

    def _create_face_mesh(self):
        return mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

    def _draw_panel(self, frame, lines, title):
        overlay = frame.copy()
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = 18, 18, w - 18, 150
        cv2.rectangle(overlay, (x1, y1), (x2, y2), (22, 25, 38), -1)
        cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (155, 140, 255), 1)

        self._draw_unicode_text(frame, title, (34, 30), 24, (186, 174, 255))
        yy = 82
        for line in lines:
            self._draw_unicode_text(frame, line, (34, yy - 18), 18, (235, 238, 248))
            yy += 26

    def _draw_unicode_text(self, frame, text, position, font_size, color_bgr):
        image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(image)
        font = self._load_font(font_size)
        color_rgb = (color_bgr[2], color_bgr[1], color_bgr[0])
        draw.text(position, text, font=font, fill=color_rgb)
        frame[:, :, :] = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)

    def _load_font(self, size):
        font_paths = [
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("C:/Windows/Fonts/tahoma.ttf"),
        ]
        for path in font_paths:
            if path.exists():
                return ImageFont.truetype(str(path), size=size)
        return ImageFont.load_default()

    def _write_auth_log(self, login, result):
        path = Path("logs") / "auth_log.csv"
        is_new = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            if is_new:
                writer.writerow(["timestamp", "login", "score", "threshold", "passed", "valid", "result"])
            writer.writerow(
                [
                    datetime.now().isoformat(timespec="seconds"),
                    login,
                    f"{result.avg_score:.4f}",
                    f"{result.threshold:.2f}",
                    result.passed_frames,
                    result.valid_frames,
                    "granted" if result.success else "denied",
                ]
            )
