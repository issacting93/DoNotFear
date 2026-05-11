"""
Test the full state machine visually using only the webcam.
No ESP32 required — serial commands are printed to terminal instead.
Press 'q' to quit.
"""
import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"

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
    DWELL_SECONDS, HIDDEN_DURATION,
    CLOSING_DURATION, OPENING_DURATION,
    IDLE_FLAP_SECONDS,
    FACE_DETECTION_CONFIDENCE, FACE_PRESENCE_CONFIDENCE,
    FACE_TRACKING_CONFIDENCE,
)
from gaze import compute_gaze

IDLE, CLOSING, HIDDEN, OPENING, FLAPPING = "IDLE", "CLOSING", "HIDDEN", "OPENING", "FLAPPING"

STATE_COLORS = {
    IDLE: (0, 255, 0),
    CLOSING: (0, 0, 255),
    HIDDEN: (0, 0, 180),
    OPENING: (0, 180, 255),
    FLAPPING: (255, 180, 0),
}


def fake_send(cmd):
    print(f"  [Would send] {cmd}")


def main():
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

    if not cap.isOpened():
        print("ERROR: Could not open webcam")
        return

    state = IDLE
    gaze_start = None
    state_enter = time.time()
    no_face_count = 0
    NO_FACE_THRESHOLD = 10
    frame_ts_ms = 0

    print("State machine test — no ESP32 needed.")
    print("Look at the camera to trigger CLOSE. Look away to OPEN.")
    print("Press 'q' to quit.\n")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                continue

            now = time.time()
            h, w, _ = frame.shape
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            frame_ts_ms += 33
            result = detector.detect_for_video(mp_image, frame_ts_ms)

            face_detected = False
            looking = False
            yaw, pitch = None, None

            if result.face_landmarks:
                face_detected = True
                face = result.face_landmarks[0]
                yaw, pitch, looking = compute_gaze(face, w, h)

                if yaw is not None:
                    xs = [lm.x * w for lm in face]
                    ys = [lm.y * h for lm in face]
                    pad = 20
                    x1, y1 = int(min(xs)) - pad, int(min(ys)) - pad
                    x2, y2 = int(max(xs)) + pad, int(max(ys)) + pad
                    box_color = (0, 0, 255) if looking else (0, 255, 0)
                    cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)

            # State transitions
            if state == IDLE and looking:
                if gaze_start is None:
                    gaze_start = now
                elif now - gaze_start >= DWELL_SECONDS:
                    print("-> CLOSING")
                    fake_send("CLOSE")
                    state, state_enter, gaze_start = CLOSING, now, None
            elif state == IDLE:
                gaze_start = None
                if now - state_enter >= IDLE_FLAP_SECONDS:
                    print("-> FLAPPING")
                    fake_send("FLAP")
                    state, state_enter = FLAPPING, now

            elif state == FLAPPING:
                if looking:
                    if gaze_start is None:
                        gaze_start = now
                    elif now - gaze_start >= DWELL_SECONDS:
                        print("-> CLOSING (from flap)")
                        fake_send("CLOSE")
                        state, state_enter, gaze_start = CLOSING, now, None
                else:
                    gaze_start = None

            elif state == CLOSING:
                if not face_detected:
                    no_face_count += 1
                else:
                    no_face_count = 0
                if no_face_count >= NO_FACE_THRESHOLD:
                    print("-> OPENING (no face)")
                    fake_send("OPEN")
                    state, state_enter = OPENING, now
                    no_face_count = 0
                elif now - state_enter >= CLOSING_DURATION:
                    print("-> HIDDEN")
                    state, state_enter = HIDDEN, now

            elif state == HIDDEN:
                if not face_detected:
                    no_face_count += 1
                else:
                    no_face_count = 0
                if no_face_count >= NO_FACE_THRESHOLD:
                    print("-> OPENING (no face)")
                    fake_send("OPEN")
                    state, state_enter = OPENING, now
                    no_face_count = 0
                elif now - state_enter >= HIDDEN_DURATION:
                    print("-> OPENING")
                    fake_send("OPEN")
                    state, state_enter = OPENING, now

            elif state == OPENING and now - state_enter >= OPENING_DURATION:
                print("-> IDLE")
                state, state_enter = IDLE, now

            # Draw HUD
            color = STATE_COLORS.get(state, (255, 255, 255))
            cv2.putText(frame, state, (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
            if yaw is not None:
                cv2.putText(frame, f"yaw:{yaw:+.0f} pitch:{pitch:+.0f}",
                            (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            gaze_label = "LOOKING" if looking else "not looking"
            cv2.putText(frame, gaze_label, (20, 110),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

            cv2.imshow("State Machine Test", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
