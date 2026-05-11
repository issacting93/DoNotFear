"""
Downloads the MediaPipe Face Landmarker model required by all gaze detection scripts.
Run this once before starting Phase 1.

Usage:
    python download_model.py
"""
import urllib.request
import os

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
MODEL_PATH = "face_landmarker.task"

if os.path.exists(MODEL_PATH):
    print(f"Model already exists at {MODEL_PATH}")
else:
    print(f"Downloading face_landmarker.task ...")
    urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
    print(f"Saved to {MODEL_PATH} ({os.path.getsize(MODEL_PATH) / 1e6:.1f} MB)")
