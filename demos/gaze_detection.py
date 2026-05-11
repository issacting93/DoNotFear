"""
Phase 1.4 -- Real head pose detection from webcam.
Prints LOOKING / NOT LOOKING based on head yaw and pitch via solvePnP.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import mediapipe as mp
import time
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from config import (
    CAMERA_INDEX, MODEL_PATH,
    FACE_DETECTION_CONFIDENCE, FACE_PRESENCE_CONFIDENCE,
    FACE_TRACKING_CONFIDENCE,
)
from gaze import compute_gaze

# Set up Face Landmarker
base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
options = vision.FaceLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_faces=1,
    min_face_detection_confidence=FACE_DETECTION_CONFIDENCE,
    min_face_presence_confidence=FACE_PRESENCE_CONFIDENCE,
    min_tracking_confidence=FACE_TRACKING_CONFIDENCE,
)
detector = vision.FaceLandmarker.create_from_options(options)

cap = cv2.VideoCapture(CAMERA_INDEX)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    h, w, _ = frame.shape
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    result = detector.detect_for_video(mp_image, int(time.time() * 1000))

    looking = False
    yaw, pitch = None, None

    if result.face_landmarks:
        yaw, pitch, looking = compute_gaze(result.face_landmarks[0], w, h)

    # Visualize
    status = "LOOKING" if looking else "not looking"
    color = (0, 0, 255) if looking else (0, 255, 0)
    cv2.putText(frame, status, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
    if yaw is not None:
        cv2.putText(frame, f"yaw: {yaw:+.0f}  pitch: {pitch:+.0f}",
                    (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    cv2.imshow("Gaze Detection", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
