/*
 * Full sculpture: 3 servos + WiFi AP.
 * ESP32 creates a WiFi network that the Mac and Tapo camera join.
 * Receives CLOSE/OPEN/PING over serial from Python.
 *
 * WiFi network: "bloom-sculpture" / password: "bloom2026"
 * ESP32 IP: 192.168.4.1 (default AP address)
 *
 * Wiring:
 *   Servo signal wires -> GPIO 0, 22, 23
 *   Servo power (red)  -> 5V
 *   Servo ground        -> GND
 */
#include <ESP32Servo.h>
#include <WiFi.h>
#include <esp_wifi.h>

// ===== WiFi AP config =====
const char* AP_SSID = "bloom-sculpture";
const char* AP_PASS = "bloom2026";

// ===== Servo config =====
const int NUM_SERVOS = 3;
const int SERVO_PINS[NUM_SERVOS] = {0, 22, 23};

Servo servos[NUM_SERVOS];

int openAngles[NUM_SERVOS]   = { 0,  0,  0};
int closedAngles[NUM_SERVOS] = {90, 90, 90};

int startAngles[NUM_SERVOS];
int targetAngles[NUM_SERVOS];
int currentAngles[NUM_SERVOS];

// Stagger offsets (ms) — each servo starts slightly after the last
int startOffsets[NUM_SERVOS] = {0, 50, 100};

// Duration of each servo's motion in ms
const unsigned long MOVE_DURATION = 400;

unsigned long commandTime = 0;
bool moving = false;

// Smooth ease-in/ease-out: 3t^2 - 2t^3
float smoothstep(float t) {
  if (t <= 0.0) return 0.0;
  if (t >= 1.0) return 1.0;
  return t * t * (3.0 - 2.0 * t);
}

void startMove(int* targets) {
  for (int i = 0; i < NUM_SERVOS; i++) {
    startAngles[i] = currentAngles[i];
    targetAngles[i] = targets[i];
  }
  commandTime = millis();
  moving = true;
}

void updateServos() {
  if (!moving) return;
  unsigned long elapsed = millis() - commandTime;
  bool anyMoving = false;

  for (int i = 0; i < NUM_SERVOS; i++) {
    if (elapsed < (unsigned long)startOffsets[i]) { anyMoving = true; continue; }
    if (currentAngles[i] == targetAngles[i]) continue;

    unsigned long servoElapsed = elapsed - startOffsets[i];
    float t = (float)servoElapsed / (float)MOVE_DURATION;
    float eased = smoothstep(t);

    int newAngle = startAngles[i] + (int)((targetAngles[i] - startAngles[i]) * eased);
    if (newAngle != currentAngles[i]) {
      currentAngles[i] = newAngle;
      servos[i].write(currentAngles[i]);
    }

    if (t < 1.0) {
      anyMoving = true;
    } else {
      currentAngles[i] = targetAngles[i];
      servos[i].write(currentAngles[i]);
    }
  }
  if (!anyMoving) moving = false;
}

void setup() {
  Serial.begin(115200);

  // Start WiFi AP
  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASS, 1, 0, 4);  // channel 1, not hidden, max 4 clients
  Serial.print("WiFi AP started: ");
  Serial.println(AP_SSID);
  Serial.print("AP IP: ");
  Serial.println(WiFi.softAPIP());

  // Attach servos
  for (int i = 0; i < NUM_SERVOS; i++) {
    servos[i].attach(SERVO_PINS[i]);
    currentAngles[i] = openAngles[i];
    startAngles[i] = openAngles[i];
    targetAngles[i] = openAngles[i];
    servos[i].write(currentAngles[i]);
  }

  Serial.println("Full sculpture ready");
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "CLOSE") {
      startMove(closedAngles);
      Serial.println("STATE:CLOSING");
    } else if (cmd == "OPEN") {
      startMove(openAngles);
      Serial.println("STATE:OPENING");
    } else if (cmd.startsWith("MOVE:")) {
      int angle = constrain(cmd.substring(5).toInt(), 0, 180);
      int targets[NUM_SERVOS];
      for (int i = 0; i < NUM_SERVOS; i++) targets[i] = angle;
      startMove(targets);
      Serial.print("STATE:MOVE:");
      Serial.println(angle);
    } else if (cmd == "PING") {
      Serial.println("PONG");
    } else if (cmd == "STATUS") {
      Serial.print("CLIENTS:");
      Serial.println(WiFi.softAPgetStationNum());
    }
  }
  updateServos();
  delay(10);
}
