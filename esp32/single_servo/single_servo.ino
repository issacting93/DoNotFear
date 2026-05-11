/*
 * Phase 4.3 -- One servo on CLOSE/OPEN with eased motion
 *
 * Wiring:
 *   GPIO 13  -> Servo signal (orange/yellow)
 *   GND      -> Servo GND (brown/black) + external supply GND
 *   External 5V -> Servo V+ (red)
 *
 * Do NOT power the servo from the ESP32's 5V pin.
 */
#include <ESP32Servo.h>

const int SERVO_PIN = 13;
const int POS_OPEN = 0;
const int POS_CLOSED = 90;
const int STEP_DELAY_MS = 15;  // controls ease speed

Servo servo;
int currentAngle = POS_OPEN;

void setup() {
  Serial.begin(115200);
  servo.attach(SERVO_PIN);
  servo.write(currentAngle);
  Serial.println("Servo ready");
}

void easeTo(int target) {
  int step = (target > currentAngle) ? 1 : -1;
  while (currentAngle != target) {
    currentAngle += step;
    servo.write(currentAngle);
    delay(STEP_DELAY_MS);
  }
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd == "CLOSE") {
      easeTo(POS_CLOSED);
      Serial.println("STATE:CLOSED");
    } else if (cmd == "OPEN") {
      easeTo(POS_OPEN);
      Serial.println("STATE:OPEN");
    } else if (cmd == "PING") {
      Serial.println("PONG");
    }
  }
}
