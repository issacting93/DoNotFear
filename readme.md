# Do Not Fear (Bloom) 🌸👁️

An interactive kinetic sculpture that responds to human gaze. When you look directly into the "eye" of the sculpture, it shyly closes its petals, only to reopen once you look away (or after a fixed duration).

This project combines high-fidelity facial tracking with embedded hardware control to create a responsive, biological-feeling interaction.

## 🏗️ Architecture

The system consists of two primary components:
1.  **Vision Engine (Python)**: Uses MediaPipe Face Landmarker and OpenCV to estimate head pose (yaw/pitch) in real-time.
2.  **Kinetic Controller (ESP32)**: A microcontroller that drives a multi-servo assembly (up to 12 servos) to actuate the sculpture's movement.

## 🚀 Getting Started

### 1. Prerequisites

-   **Hardware**: ESP32, Servos (e.g., SG90), and a USB Webcam (e.g., OBSBOT).
-   **Software**: Python 3.9+

### 2. Installation

Clone the repository and set up a virtual environment:

```bash
# Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install opencv-python mediapipe numpy pyserial
```

### 3. MediaPipe Model

Download the required `face_landmarker.task` file:

```bash
python3 download_model.py
```

### 4. Configuration

Edit `config.py` to match your hardware setup:

-   `CAMERA_INDEX`: Index of your USB webcam.
-   `ESP32_PORT`: The serial port for your ESP32 (e.g., `/dev/tty.usbserial-XXX`).
-   `DWELL_SECONDS`: Sensitivity of the gaze trigger.
-   `HIDDEN_DURATION`: How long the sculpture stays "closed".

## 🎮 Usage

### Full Integration
To run the complete system with webcam and ESP32:
```bash
python3 main.py
```

### Demo Scripts
Individual component demos are in the `demos/` directory:
-   **Webcam Feed**: `python3 demos/stream.py`
-   **Face Detection**: `python3 demos/face_detection.py`
-   **Gaze Detection**: `python3 demos/gaze_detection.py` (Visualizes gaze vector)
-   **ESP32 Serial**: `python3 demos/serial_test.py`
-   **Servo Sweep**: `python3 demos/servo_sweep.py` (Tests hardware range of motion)

## 🛠️ Hardware (ESP32)

Firmware for the ESP32 is located in the `esp32/` directory. 
-   `esp32/twelve_servos`: Firmware for controlling the full 12-servo array via serial commands.
-   Commands accepted over serial: `OPEN`, `CLOSE`.

## 📐 Gaze Logic

The system uses 6-point facial landmarking to solve the **Perspective-n-Point (PnP)** problem, estimating the 3D rotation of the head. 
-   **Yaw/Pitch Thresholds**: Configurable in `config.py`.
-   **Dwell Timer**: Prevents accidental triggers from fleeting glances.

---
*Created as part of the Bloom Sculpture project.*
