"""
Standalone idle demo — runs without camera or main.py.
Cycles through idle emotions from config and occasional flap animations.
Press Ctrl+C to stop.
"""
import time
import random
from esp32_serial import ESP32, find_esp32_port
from config import ESP32_BAUD, IDLE_BEHAVIORS, IDLE_BEHAVIOR_CHANGE_SECONDS

# How often to do a flap instead of an emotion change (0.0 – 1.0)
FLAP_PROBABILITY = 0.2

# Seconds to hold closed during a flap before reopening
FLAP_CLOSE_HOLD = 0.8

# Seconds to wait after reopening before next emotion
FLAP_REOPEN_SETTLE = 1.2


def run_demo():
    port = find_esp32_port()
    print(f"Connecting to ESP32 on {port}...")
    esp = ESP32(port, ESP32_BAUD)

    print("Initializing to OPEN state...")
    esp.send("OPEN")
    time.sleep(1.5)

    print(f"\nIdle demo running — {len(IDLE_BEHAVIORS)} emotions, "
          f"{IDLE_BEHAVIOR_CHANGE_SECONDS}s each, "
          f"{int(FLAP_PROBABILITY * 100)}% flap chance.")
    print("Ctrl+C to stop.\n")

    emotions = list(IDLE_BEHAVIORS.items())  # [(name, angle), ...]

    try:
        while True:
            if random.random() < FLAP_PROBABILITY:
                print(">>> FLAP")
                esp.send("CLOSE")
                time.sleep(FLAP_CLOSE_HOLD)
                esp.send("OPEN")
                time.sleep(FLAP_REOPEN_SETTLE)
            else:
                name, angle = random.choice(emotions)
                print(f">>> {name}  ({angle}°)")
                esp.send(f"MOVE:{angle}")
                time.sleep(IDLE_BEHAVIOR_CHANGE_SECONDS)

    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        try:
            if esp.connected:
                esp.send("OPEN")
                time.sleep(0.5)
                esp.close()
        except Exception:
            pass


if __name__ == "__main__":
    run_demo()
