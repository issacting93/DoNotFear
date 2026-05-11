"""
Shared gaze detection: head pose estimation via MediaPipe + solvePnP.
"""
import cv2
import numpy as np
from config import YAW_THRESHOLD_DEG, PITCH_THRESHOLD_DEG

# 3D model points of key facial landmarks (mm, relative to nose tip)
MODEL_POINTS = np.array([
    (0.0, 0.0, 0.0),           # Nose tip
    (0.0, -63.6, -12.5),       # Chin
    (-43.3, 32.7, -26.0),      # Left eye left corner
    (43.3, 32.7, -26.0),       # Right eye right corner
    (-28.9, -28.9, -24.1),     # Left mouth corner
    (28.9, -28.9, -24.1),      # Right mouth corner
], dtype=np.float64)

# MediaPipe landmark indices matching the 3D model points
LANDMARK_IDS = [1, 152, 33, 263, 61, 291]


def compute_gaze(face, w, h):
    """Return (yaw, pitch, looking) for a detected face."""
    image_points = np.array([
        (face[i].x * w, face[i].y * h)
        for i in LANDMARK_IDS
    ], dtype=np.float64)

    camera_matrix = np.array([
        [w, 0, w / 2],
        [0, w, h / 2],
        [0, 0, 1],
    ], dtype=np.float64)
    dist_coeffs = np.zeros((4, 1))

    success, rvec, _ = cv2.solvePnP(
        MODEL_POINTS, image_points, camera_matrix, dist_coeffs,
        flags=cv2.SOLVEPNP_ITERATIVE,
    )
    if not success:
        return None, None, False

    rmat, _ = cv2.Rodrigues(rvec)
    sy = np.sqrt(rmat[0, 0] ** 2 + rmat[1, 0] ** 2)
    pitch = np.degrees(np.arctan2(-rmat[2, 0], sy))
    yaw = np.degrees(np.arctan2(rmat[1, 0], rmat[0, 0]))

    looking = bool(abs(yaw) < YAW_THRESHOLD_DEG and abs(pitch) < PITCH_THRESHOLD_DEG)
    return yaw, pitch, looking
