"""
Phase 1.3 -- Detect faces from webcam using MediaPipe Tasks API.
Draws key landmarks on each detected face.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from config import (
    CAMERA_INDEX, MODEL_PATH,
    FACE_DETECTION_CONFIDENCE, FACE_PRESENCE_CONFIDENCE,
    FACE_TRACKING_CONFIDENCE,
)

# Set up Face Landmarker
base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_faces=3,
    min_face_detection_confidence=FACE_DETECTION_CONFIDENCE,
    min_face_presence_confidence=FACE_PRESENCE_CONFIDENCE,
    min_tracking_confidence=FACE_TRACKING_CONFIDENCE,
)
detector = vision.FaceLandmarker.create_from_options(options)

cap = cv2.VideoCapture(CAMERA_INDEX)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

frame_ts = 0
while True:
    ret, frame = cap.read()
    if not ret:
        continue

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect_for_video(mp_image, frame_ts)
    frame_ts += 33  # ~30 fps

    h, w, _ = frame.shape
    if result.face_landmarks:
        for face in result.face_landmarks:
            # Draw nose, cheeks, eyes
            for idx in [1, 234, 454, 33, 263]:
                lm = face[idx]
                x, y = int(lm.x * w), int(lm.y * h)
                cv2.circle(frame, (x, y), 3, (0, 255, 0), -1)

    cv2.imshow("Face Detection", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
