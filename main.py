"""
Full pipeline: webcam gaze detection + ESP32 servo control.
When you look at camera: ESP32 receives CLOSE (servos close).
When hidden duration passes: ESP32 receives OPEN (servos open).
"""
import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
os.environ["GLOG_minloglevel"] = "3"  # suppress MediaPipe telemetry spam

import cv2
import mediapipe as mp
import time
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from config import (
    CAMERA_INDEX, MODEL_PATH,
    ESP32_BAUD,
    DWELL_SECONDS, HIDDEN_DURATION,
    CLOSING_DURATION, OPENING_DURATION,
    IDLE_FLAP_SECONDS,
    FACE_DETECTION_CONFIDENCE, FACE_PRESENCE_CONFIDENCE,
    FACE_TRACKING_CONFIDENCE,
)
from gaze import compute_gaze
from esp32_serial import ESP32, find_esp32_port

IDLE, CLOSING, HIDDEN, OPENING, FLAPPING = "IDLE", "CLOSING", "HIDDEN", "OPENING", "FLAPPING"

# How long to flap before returning to IDLE (re-sends FLAP periodically)
FLAP_DURATION = 10


def main():
    port = find_esp32_port()
    print(f"ESP32 found on {port}")
    esp = ESP32(port, ESP32_BAUD)
    esp.send("OPEN")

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
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_ZOOM, 0)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        print("ERROR: Could not open webcam")
        esp.close()
        return

    state = IDLE
    gaze_start = None
    state_enter = time.time()
    no_face_count = 0
    frame_fail_count = 0
    NO_FACE_THRESHOLD = 30
    FRAME_FAIL_MAX = 30
    frame_ts_ms = 0

    try:
        while True:
            # Grab (don't decode) to skip stale buffer, then retrieve latest
            cap.grab()
            ret, frame = cap.read()
            if not ret:
                frame_fail_count += 1
                if frame_fail_count >= FRAME_FAIL_MAX:
                    print("Camera lost, attempting to reopen...")
                    cap.release()
                    time.sleep(1)
                    cap = cv2.VideoCapture(CAMERA_INDEX)
                    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    frame_fail_count = 0
                continue
            frame_fail_count = 0

            now = time.time()
            esp.drain()

            h, w, _ = frame.shape

            # Downscale for detection (much faster than running on full 1080p)
            scale = 640.0 / w
            small = cv2.resize(frame, (640, int(h * scale)))
            sh, sw, _ = small.shape

            rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            frame_ts_ms += 33

            face_detected = False
            looking = False
            yaw, pitch = None, None

            try:
                result = detector.detect_for_video(mp_image, frame_ts_ms)
            except Exception as e:
                print(f"  [MediaPipe] Detection error: {e}")
                result = None

            if result and result.face_landmarks:
                face_detected = True
                face = result.face_landmarks[0]
                # Use small frame dimensions for gaze computation
                yaw, pitch, looking = compute_gaze(face, sw, sh)

                if yaw is not None:
                    # Scale bounding box back to full resolution for display
                    xs = [lm.x * w for lm in face]
                    ys = [lm.y * h for lm in face]
                    pad = 20
                    x1, y1 = int(min(xs)) - pad, int(min(ys)) - pad
                    x2, y2 = int(max(xs)) + pad, int(max(ys)) + pad
                    box_color = (0, 0, 255) if looking else (0, 255, 0)
                    cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
                    cv2.putText(frame, f"yaw:{yaw:+.0f} pitch:{pitch:+.0f} {'LOOKING' if looking else ''}",
                                (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

            # State transitions
            if state == IDLE and looking:
                if gaze_start is None:
                    gaze_start = now
                elif now - gaze_start >= DWELL_SECONDS:
                    print("-> CLOSING")
                    esp.send("CLOSE")
                    state, state_enter, gaze_start = CLOSING, now, None
            elif state == IDLE:
                gaze_start = None
                if now - state_enter >= IDLE_FLAP_SECONDS:
                    print("-> FLAPPING")
                    esp.send("FLAP")
                    state, state_enter = FLAPPING, now

            elif state == FLAPPING:
                if looking:
                    if gaze_start is None:
                        gaze_start = now
                    elif now - gaze_start >= DWELL_SECONDS:
                        print("-> CLOSING (from flap)")
                        esp.send("CLOSE")
                        state, state_enter, gaze_start = CLOSING, now, None
                else:
                    gaze_start = None
                    # Return to IDLE after flap duration so cycle can repeat
                    if now - state_enter >= FLAP_DURATION:
                        print("-> IDLE (flap done)")
                        state, state_enter = IDLE, now

            elif state == CLOSING:
                if not face_detected:
                    no_face_count += 1
                else:
                    no_face_count = 0
                if no_face_count >= NO_FACE_THRESHOLD:
                    print("-> OPENING (no face)")
                    esp.send("OPEN")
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
                    esp.send("OPEN")
                    state, state_enter = OPENING, now
                    no_face_count = 0
                elif now - state_enter >= HIDDEN_DURATION:
                    print("-> OPENING")
                    esp.send("OPEN")
                    state, state_enter = OPENING, now

            elif state == OPENING and now - state_enter >= OPENING_DURATION:
                print("-> IDLE")
                state, state_enter = IDLE, now

            color = (0, 0, 255) if state != IDLE else (0, 255, 0)
            cv2.putText(frame, state, (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
            cv2.imshow("Full Pipeline", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        try:
            if esp.connected:
                esp.send("OPEN")
        except Exception:
            pass
        esp.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
