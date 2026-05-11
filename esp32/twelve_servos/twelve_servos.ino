/*
 * Phase 5.4 -- 12 servos on PCA9685 with choreographed close/open
 *
 * Wiring:
 *   ESP32 3.3V  -> PCA9685 VCC (logic)
 *   ESP32 GND   -> PCA9685 GND -> External supply GND
 *   ESP32 GPIO 21 (SDA) -> PCA9685 SDA
 *   ESP32 GPIO 22 (SCL) -> PCA9685 SCL
 *   External 5V 10A     -> PCA9685 V+ (servo power)
 *   1000uF cap across V+ and GND on PCA9685
 *   Servos on channels 0-11
 */
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver();

const int NUM_SERVOS = 12;
const int SERVO_MIN_PULSE = 150;  // ~0 deg (tune per servo)
const int SERVO_MAX_PULSE = 600;  // ~180 deg

// Angles per channel -- tune for your mechanism
int openAngles[NUM_SERVOS]   = { 0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0,  0};
int closedAngles[NUM_SERVOS] = {90, 90, 90, 90, 90, 90, 90, 90, 90, 90, 90, 90};

int startAngles[NUM_SERVOS];
int targetAngles[NUM_SERVOS];
int currentAngles[NUM_SERVOS];

// Choreography delays (ms offset from command) -- this is where the feel lives
int startOffsets[NUM_SERVOS] = {0, 80, 160, 240, 320, 400, 0, 80, 160, 240, 320, 400};

// Duration of each servo's motion in ms (tune for feel)
const unsigned long MOVE_DURATION = 1200;

unsigned long commandTime = 0;
bool moving = false;

int angleToPulse(int angle) {
  return map(angle, 0, 180, SERVO_MIN_PULSE, SERVO_MAX_PULSE);
}

// Smooth ease-in/ease-out: 3t^2 - 2t^3
float smoothstep(float t) {
  if (t <= 0.0) return 0.0;
  if (t >= 1.0) return 1.0;
  return t * t * (3.0 - 2.0 * t);
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  pwm.begin();
  pwm.setPWMFreq(50);  // 50 Hz for servos

  for (int i = 0; i < NUM_SERVOS; i++) {
    currentAngles[i] = openAngles[i];
    startAngles[i] = openAngles[i];
    targetAngles[i] = openAngles[i];
    pwm.setPWM(i, 0, angleToPulse(currentAngles[i]));
  }
  Serial.println("12 servos ready");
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
      pwm.setPWM(i, 0, angleToPulse(currentAngles[i]));
    }

    if (t < 1.0) {
      anyMoving = true;
    } else {
      currentAngles[i] = targetAngles[i];
      pwm.setPWM(i, 0, angleToPulse(currentAngles[i]));
    }
  }
  if (!anyMoving) moving = false;
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd == "CLOSE") { startMove(closedAngles); Serial.println("STATE:CLOSING"); }
    else if (cmd == "OPEN") { startMove(openAngles); Serial.println("STATE:OPENING"); }
    else if (cmd == "PING") Serial.println("PONG");
  }
  updateServos();
  delay(15);  // ~66 Hz update rate
}
