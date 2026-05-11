"""
Phase 1.2 -- Grab frames from webcam.
Displays live feed. Press 'q' to quit.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
from config import CAMERA_INDEX

cap = cv2.VideoCapture(CAMERA_INDEX)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

if not cap.isOpened():
    print("Failed to open webcam.")
    exit(1)

print("Webcam opened. Press 'q' to quit.")
frame_count = 0
while True:
    ret, frame = cap.read()
    if not ret:
        print("Failed to read frame")
        break
    frame_count += 1
    cv2.imshow("Webcam Feed", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

print(f"Received {frame_count} frames")
cap.release()
cv2.destroyAllWindows()
