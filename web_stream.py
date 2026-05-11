"""
Web interface to stream webcam video with gaze detection and state tracking
"""
import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
os.environ["GLOG_minloglevel"] = "3"

import cv2
import mediapipe as mp
import threading
import time
from flask import Flask, render_template, Response, jsonify
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
from config import (
    CAMERA_INDEX, MODEL_PATH,
    DWELL_SECONDS, HIDDEN_DURATION, CLOSING_DURATION, OPENING_DURATION,
    IDLE_FLAP_SECONDS, FACE_DETECTION_CONFIDENCE, FACE_PRESENCE_CONFIDENCE,
    FACE_TRACKING_CONFIDENCE, ESP32_BAUD,
)
from gaze import compute_gaze
from esp32_serial import ESP32, find_esp32_port

app = Flask(__name__)

# Shared state
frame_lock = threading.Lock()
state_lock = threading.Lock()
latest_frame = None
gaze_data = {"yaw": None, "pitch": None, "looking": False, "state": "IDLE"}

IDLE, CLOSING, HIDDEN, OPENING, FLAPPING = "IDLE", "CLOSING", "HIDDEN", "OPENING", "FLAPPING"
FLAP_DURATION = 10


def gaze_detection_thread():
    """Run gaze detection in background"""
    global latest_frame, gaze_data

    # Initialize ESP32
    esp = None
    try:
        port = find_esp32_port()
        print(f"[ESP32] Found on {port}")
        esp = ESP32(port, ESP32_BAUD)
        esp.send("OPEN")
    except RuntimeError as e:
        print(f"[ESP32] {e} — continuing without ESP32")

    # Initialize MediaPipe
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

    # Webcam
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    # State tracking
    state = IDLE
    prev_state = None
    gaze_start = None
    state_enter = time.time()
    no_face_count = 0
    frame_fail_count = 0
    NO_FACE_THRESHOLD = 30
    FRAME_FAIL_MAX = 30
    frame_ts_ms = 0

    while True:
        cap.grab()
        ret, frame = cap.read()
        if not ret:
            frame_fail_count += 1
            if frame_fail_count >= FRAME_FAIL_MAX:
                cap.release()
                time.sleep(1)
                cap = cv2.VideoCapture(CAMERA_INDEX)
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                frame_fail_count = 0
            continue
        frame_fail_count = 0

        now = time.time()
        if esp:
            esp.drain()
        h, w, _ = frame.shape

        # Downscale for detection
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
            if result and result.face_landmarks:
                face_detected = True
                face = result.face_landmarks[0]
                yaw, pitch, looking = compute_gaze(face, sw, sh)

                if yaw is not None:
                    # Scale bounding box back to full resolution
                    xs = [lm.x * w for lm in face]
                    ys = [lm.y * h for lm in face]
                    pad = 20
                    x1, y1 = int(min(xs)) - pad, int(min(ys)) - pad
                    x2, y2 = int(max(xs)) + pad, int(max(ys)) + pad
                    box_color = (0, 0, 255) if looking else (0, 255, 0)
                    cv2.rectangle(frame, (x1, y1), (x2, y2), box_color, 2)
                    cv2.putText(frame, f"yaw:{yaw:+.0f} pitch:{pitch:+.0f} {'LOOKING' if looking else ''}",
                                (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        except Exception as e:
            pass

        # State transitions
        if state == IDLE and looking:
            if gaze_start is None:
                gaze_start = now
            elif now - gaze_start >= DWELL_SECONDS:
                if esp:
                    esp.send("CLOSE")
                state, state_enter, gaze_start = CLOSING, now, None
        elif state == IDLE:
            gaze_start = None
            if now - state_enter >= IDLE_FLAP_SECONDS:
                if esp:
                    esp.send("FLAP")
                state, state_enter = FLAPPING, now

        elif state == FLAPPING:
            if looking:
                if gaze_start is None:
                    gaze_start = now
                elif now - gaze_start >= DWELL_SECONDS:
                    if esp:
                        esp.send("CLOSE")
                    state, state_enter, gaze_start = CLOSING, now, None
            else:
                gaze_start = None
                if now - state_enter >= FLAP_DURATION:
                    state, state_enter = IDLE, now

        elif state == CLOSING:
            if not face_detected:
                no_face_count += 1
            else:
                no_face_count = 0
            if no_face_count >= NO_FACE_THRESHOLD:
                if esp:
                    esp.send("OPEN")
                state, state_enter = OPENING, now
                no_face_count = 0
            elif now - state_enter >= CLOSING_DURATION:
                state, state_enter = HIDDEN, now

        elif state == HIDDEN:
            if not face_detected:
                no_face_count += 1
            else:
                no_face_count = 0
            if no_face_count >= NO_FACE_THRESHOLD:
                if esp:
                    esp.send("OPEN")
                state, state_enter = OPENING, now
                no_face_count = 0
            elif now - state_enter >= HIDDEN_DURATION:
                if esp:
                    esp.send("OPEN")
                state, state_enter = OPENING, now

        elif state == OPENING and now - state_enter >= OPENING_DURATION:
            state, state_enter = IDLE, now

        # Draw state
        color = (0, 0, 255) if state != IDLE else (0, 255, 0)
        cv2.putText(frame, state, (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)

        # Update shared state
        with frame_lock:
            latest_frame = frame
        with state_lock:
            gaze_data = {
                "yaw": float(yaw) if yaw is not None else None,
                "pitch": float(pitch) if pitch is not None else None,
                "looking": looking,
                "state": state
            }

        prev_state = state


def generate_frames():
    """MJPEG generator for streaming"""
    while True:
        with frame_lock:
            if latest_frame is None:
                time.sleep(0.01)
                continue
            frame = latest_frame.copy()

        ret, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n'
               b'Content-Length: ' + str(len(frame_bytes)).encode() + b'\r\n\r\n'
               + frame_bytes + b'\r\n')


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/video_feed')
def video_feed():
    return Response(
        generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


@app.route('/gaze_data')
def get_gaze_data():
    with state_lock:
        return jsonify(gaze_data)


if __name__ == '__main__':
    # Start gaze detection thread
    detection_thread = threading.Thread(target=gaze_detection_thread, daemon=True)
    detection_thread.start()

    # Start Flask server (port 5000 used by AirPlay, using 8000 instead)
    app.run(host='0.0.0.0', port=8000, debug=False, threaded=True)
