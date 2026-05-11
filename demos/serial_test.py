"""
Phase 3.3 -- Python talks to ESP32 over USB serial.
Sends PING, CLOSE, OPEN and prints responses.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import serial
import time
from config import ESP32_PORT, ESP32_BAUD

ser = serial.Serial(ESP32_PORT, ESP32_BAUD, timeout=1)
time.sleep(2)  # wait for ESP32 reset on connect


def send(cmd):
    ser.write((cmd + "\n").encode())
    time.sleep(0.05)
    while ser.in_waiting:
        print("  ESP32:", ser.readline().decode().strip())


send("PING")
time.sleep(0.5)

print("Closing...")
send("CLOSE")
time.sleep(2)

print("Opening...")
send("OPEN")
time.sleep(2)

ser.close()
