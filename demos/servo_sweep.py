"""
Test servo sweep -- sends CLOSE, waits, sends OPEN.
Prints all ESP32 responses so you can see what's happening.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import serial
import time
from config import ESP32_PORT, ESP32_BAUD

ser = serial.Serial(ESP32_PORT, ESP32_BAUD, timeout=1)
time.sleep(2)  # wait for ESP32 reset

# Drain any startup messages
while ser.in_waiting:
    print("  ESP32:", ser.readline().decode().strip())

print("Sending CLOSE...")
ser.write(b"CLOSE\n")
time.sleep(0.1)
while ser.in_waiting:
    print("  ESP32:", ser.readline().decode().strip())

print("Waiting 4 seconds for servos to move...")
time.sleep(4)

print("Sending OPEN...")
ser.write(b"OPEN\n")
time.sleep(0.1)
while ser.in_waiting:
    print("  ESP32:", ser.readline().decode().strip())

print("Waiting 4 seconds for servos to return...")
time.sleep(4)

print("Done.")
ser.close()
