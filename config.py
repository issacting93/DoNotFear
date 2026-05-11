"""
Shared configuration for the bloom sculpture project.
Update these values with your actual credentials and hardware details.
"""

# === Webcam (OBSBOT Meet SE) ===
CAMERA_INDEX = 0 # USB webcam device index

# === ESP32 ===
ESP32_PORT = "/dev/tty.usbserial-10"  # Update after `ls /dev/tty.*`
ESP32_BAUD = 115200

# === Gaze detection ===
YAW_THRESHOLD_DEG = 30
PITCH_THRESHOLD_DEG = 30

# === Face detection ===
FACE_DETECTION_CONFIDENCE = 0.4
FACE_PRESENCE_CONFIDENCE = 0.4
FACE_TRACKING_CONFIDENCE = 0.4

# === State machine ===
DWELL_SECONDS = 0.1       # How long you must look before trigger
HIDDEN_DURATION = 5        # How long the sculpture stays closed
CLOSING_DURATION = 0.75    # Match ESP32 servo motion duration (600ms + 150ms stagger)
OPENING_DURATION = 0.75    # Match ESP32 servo motion duration (600ms + 150ms stagger)
IDLE_FLAP_SECONDS = 10     # How long idle before flapping starts

# === MediaPipe model ===
MODEL_PATH = "face_landmarker.task"

# === Idle Behaviors ===
IDLE_BEHAVIORS = {
    "NEUTRAL": 0,
    "CURIOSITY": 15,
    "PENSIVE": 30,
    "SKEPTICAL": 45,
    "SHY": 60,
}
IDLE_BEHAVIOR_CHANGE_SECONDS = 7  # How often to switch idle emotions
