/*
 * Gaze-reactive sculpture with round display
 *
 * Receives CLOSE/OPEN/PING over serial from Python gaze detector.
 * CW pair (GPIO 13, 14): 0° open, 45° closed
 * CCW pair (GPIO 21, 22): 45° open, 0° closed
 * Display: GC9A01 round LCD (SPI on GPIO 23/18/15/2/4)
 *
 * Animations stored as JPEGs on LittleFS, decoded with JPEGDEC.
 *   e1_xxx.jpg = eye morphing     (31 frames)
 *   e2_xxx.jpg = eye looking      (31 frames)  → IDLE
 *   e3_xxx.jpg = eye rolling      (31 frames)  → FLAPPING
 */

#include "closed_eye.h"
#include <Arduino_GFX_Library.h>
#include <ESP32Servo.h>
#include <JPEGDEC.h>
#include <LittleFS.h>

// Servo updates run on core 0 so JPEG decoding on core 1 can't block them
void servoTask(void *param) {
  for (;;) {
    updateFlap();
    updateServos();
    vTaskDelay(pdMS_TO_TICKS(5)); // 200Hz servo updates
  }
}
TaskHandle_t servoTaskHandle = NULL;

// ---- Display ----
Arduino_DataBus *bus = new Arduino_ESP32SPI(2, 15, 18, 23, -1);
Arduino_GFX *gfx = new Arduino_GC9A01(bus, 4, 0, true);

// ---- JPEG decoder ----
JPEGDEC jpeg;
#define MAX_JPEG_SIZE 16384
uint8_t jpegBuf[MAX_JPEG_SIZE];

// ---- Servos (positions in microseconds for smooth interpolation) ----
Servo sCW1, sCW2, sCCW1, sCCW2;

// 0° = 500µs, 60° = 1133µs  (with 500–2400µs range over 180°)
// ~10.55µs per degree: 60° * 10.55 = 633µs
const int CW_OPEN = 500, CW_CLOSED = 1133;
const int CCW_OPEN = 975, CCW_CLOSED = 342;

int cwCurrent, cwStart, cwTarget;
int ccwCurrent, ccwStart, ccwTarget;

// ---- Motion ----
const unsigned long MOVE_DURATION =
    600; // slower overall to reduce current spike
const unsigned long STAGGER_DELAY = 150; // wider gap between groups
unsigned long moveStartTime = 0;
volatile bool moving = false;
volatile bool moveJustFinished = false;

// ---- State ----
enum State { IDLE, CLOSING, HIDDEN, OPENING, FLAPPING };
State currentState = IDLE;

// ---- Flapping ----
const unsigned long FLAP_DURATION = 1200;
unsigned long flapStartTime = 0;
bool flapClosing = true;

// ---- Animation ----
const int IDLE_FRAMES = 61;
const int FLAP_FRAMES = 31;
const int CLOSE_FRAMES = 30;
const unsigned long FRAME_INTERVAL = 40; // ms per frame (~25fps)
int animFrame = 0;
unsigned long lastFrameTime = 0;

// ---- Autonomous idle (runs when main.py is not connected) ----
// After NO_CMD_TIMEOUT_MS without a command, the sculpture cycles
// through idle emotion angles and occasional flaps on its own.
// Any incoming command instantly cancels autonomous mode.
const unsigned long NO_CMD_TIMEOUT_MS = 5000; // 5 s silence → auto idle
unsigned long lastCommandTime = 0;
bool autonomousIdle = false;

// Emotion angles match config.py IDLE_BEHAVIORS
const int IDLE_EMOTION_ANGLES[] = {0, 15, 30, 45, 60}; // neutral→shy
const int NUM_IDLE_EMOTIONS = 5;

// Timing (ms). Move takes MOVE_DURATION(600) + STAGGER_DELAY(150) = 750 ms.
const unsigned long IDLE_MOVE_MS = 750;
const unsigned long IDLE_EMOTION_HOLD =
    7000; // total time per emotion (includes move)
const unsigned long FLAP_CLOSE_MS = IDLE_MOVE_MS + 300; // close + short hold
const unsigned long FLAP_OPEN_MS = IDLE_MOVE_MS + 500;  // open + settle

enum IdlePhase { EMOTION_HOLD, FLAP_CLOSING, FLAP_OPENING };
IdlePhase idlePhase = EMOTION_HOLD;
unsigned long idlePhaseStart = 0;
int idleEmotionIdx = 0;

// Simple LCG — seeded from millis() in setup() so each boot differs
uint32_t lcgState = 1;
int lcgRand(int mod) {
  lcgState = lcgState * 1664525UL + 1013904223UL;
  return (int)((lcgState >> 16) & 0x7FFF) % mod;
}

// ---- JPEG draw callback ----
int jpegDraw(JPEGDRAW *pDraw) {
  gfx->draw16bitRGBBitmap(pDraw->x, pDraw->y, pDraw->pPixels, pDraw->iWidth,
                          pDraw->iHeight);
  return 1;
}

void showJpeg(const char *path) {
  File f = LittleFS.open(path, "r");
  if (!f)
    return;

  size_t sz = f.size();
  if (sz > MAX_JPEG_SIZE) {
    f.close();
    return;
  }

  f.read(jpegBuf, sz);
  f.close();

  if (jpeg.openRAM(jpegBuf, sz, jpegDraw)) {
    jpeg.decode(0, 0, 0);
    jpeg.close();
  }
}

void showFrame(const char *prefix, int frame) {
  char path[24];
  snprintf(path, sizeof(path), "/%s_%03d.jpg", prefix, frame);
  showJpeg(path);
}

// Returns the animation prefix and frame count for the current state
const char *animForState(int &frames) {
  switch (currentState) {
  case IDLE:
    frames = IDLE_FRAMES;
    return "e2";
  case CLOSING:
    frames = CLOSE_FRAMES;
    return "c";
  case FLAPPING:
    frames = FLAP_FRAMES;
    return "e3";
  default:
    frames = 0;
    return NULL;
  }
}

void updateAnimation() {
  int totalFrames;
  const char *prefix = animForState(totalFrames);
  if (!prefix)
    return;

  unsigned long now = millis();
  if (now - lastFrameTime >= FRAME_INTERVAL) {
    showFrame(prefix, animFrame);
    animFrame = (animFrame + 1) % totalFrames;
    lastFrameTime = now;
  }
}

// ---- Easing ----
// Ease-in-out with very gentle start (cubic ease-in, linear ease-out)
// This reduces the initial current spike from standstill
float smoothstep(float t) {
  if (t <= 0.0)
    return 0.0;
  if (t >= 1.0)
    return 1.0;
  // Cubic ease-in for first half (very slow start), smooth out for second half
  if (t < 0.5)
    return 4.0 * t * t * t;
  float p = 2.0 * t - 2.0;
  return 0.5 * p * p * p + 1.0;
}

float easeIn(float t) {
  if (t <= 0.0)
    return 0.0;
  if (t >= 1.0)
    return 1.0;
  return t * t;
}

// ---- Servo helpers ----
// Group A: GPIO 13 (sCW1) + GPIO 21 (sCCW1) — moves first
// Group B: GPIO 14 (sCW2) + GPIO 22 (sCCW2) — moves after stagger

void writeCW(int angle) { cwCurrent = angle; }

void writeCCW(int angle) { ccwCurrent = angle; }

void writeGroupA(int cwUs, int ccwUs) {
  sCW1.writeMicroseconds(cwUs);
  sCCW1.writeMicroseconds(ccwUs);
}

void writeGroupB(int cwUs, int ccwUs) {
  sCW2.writeMicroseconds(CW_OPEN + CW_CLOSED - cwUs);
  sCCW2.writeMicroseconds(CCW_OPEN + CCW_CLOSED - ccwUs);
}

void startMove(int cwGoal, int ccwGoal) {
  cwStart = cwCurrent;
  cwTarget = cwGoal;
  ccwStart = ccwCurrent;
  ccwTarget = ccwGoal;
  moveStartTime = millis();
  moving = true;
}

void updateServos() {
  if (!moving)
    return;
  unsigned long elapsed = millis() - moveStartTime;

  // Group A (GPIO 13 + 21) starts immediately
  float tA = (float)elapsed / (float)MOVE_DURATION;
  float easedA = smoothstep(tA);
  int cwA = cwStart + (int)((cwTarget - cwStart) * easedA);
  int ccwA = ccwStart + (int)((ccwTarget - ccwStart) * easedA);
  writeGroupA(cwA, ccwA);

  // Group B (GPIO 14 + 22) starts after stagger delay
  bool groupBDone = false;
  if (elapsed >= STAGGER_DELAY) {
    float tB = (float)(elapsed - STAGGER_DELAY) / (float)MOVE_DURATION;
    float easedB = smoothstep(tB);
    int cwB = cwStart + (int)((cwTarget - cwStart) * easedB);
    int ccwB = ccwStart + (int)((ccwTarget - ccwStart) * easedB);
    writeGroupB(cwB, ccwB);
    groupBDone = (tB >= 1.0);
  }

  if (tA >= 1.0 && groupBDone) {
    cwCurrent = cwTarget;
    ccwCurrent = ccwTarget;
    writeGroupA(cwTarget, ccwTarget);
    writeGroupB(cwTarget, ccwTarget);
    moving = false;
    moveJustFinished = true;
  }
}

void updateFlap() {
  if (currentState != FLAPPING)
    return;
  unsigned long elapsed = millis() - flapStartTime;

  // Group A
  float tA = (float)elapsed / (float)FLAP_DURATION;
  float easedA = easeIn(min(tA, 1.0f));
  int cwA, ccwA;
  if (flapClosing) {
    cwA = CW_OPEN + (int)((CW_CLOSED - CW_OPEN) * easedA);
    ccwA = CCW_OPEN + (int)((CCW_CLOSED - CCW_OPEN) * easedA);
  } else {
    cwA = CW_CLOSED + (int)((CW_OPEN - CW_CLOSED) * easedA);
    ccwA = CCW_CLOSED + (int)((CCW_OPEN - CCW_CLOSED) * easedA);
  }
  writeGroupA(cwA, ccwA);

  // Group B follows after stagger
  if (elapsed >= STAGGER_DELAY) {
    float tB = (float)(elapsed - STAGGER_DELAY) / (float)FLAP_DURATION;
    float easedB = easeIn(min(tB, 1.0f));
    int cwB, ccwB;
    if (flapClosing) {
      cwB = CW_OPEN + (int)((CW_CLOSED - CW_OPEN) * easedB);
      ccwB = CCW_OPEN + (int)((CCW_CLOSED - CCW_OPEN) * easedB);
    } else {
      cwB = CW_CLOSED + (int)((CW_OPEN - CW_CLOSED) * easedB);
      ccwB = CCW_CLOSED + (int)((CCW_OPEN - CCW_CLOSED) * easedB);
    }
    writeGroupB(cwB, ccwB);
  }

  if (tA >= 1.0) {
    flapClosing = !flapClosing;
    flapStartTime = millis();
  }
}

// ---- Autonomous idle helpers ----

int degToCw(int deg) { return 500 + (int)(deg * 10.55f); }

int degToCcw(int deg) {
  int ccw = 975 - (int)(deg * 10.55f);
  return constrain(ccw, 500, 2400);
}

void moveToIdleAngle(int deg) {
  startMove(degToCw(deg), degToCcw(deg));
  // Keep display in IDLE animation; don't touch currentState so
  // the normal CLOSING/OPENING/HIDDEN transitions still work if
  // main.py takes over mid-cycle.
  if (currentState != CLOSING && currentState != HIDDEN &&
      currentState != OPENING)
    currentState = IDLE;
}

void updateAutonomousIdle() {
  unsigned long now = millis();
  unsigned long elapsed = now - idlePhaseStart;

  switch (idlePhase) {
  case EMOTION_HOLD:
    if (elapsed >= IDLE_EMOTION_HOLD) {
      if (lcgRand(100) < 20) {
        // Flap: close then open
        idlePhase = FLAP_CLOSING;
        idlePhaseStart = now;
        startMove(CW_CLOSED, CCW_CLOSED);
        Serial.println("IDLE:FLAP");
      } else {
        idleEmotionIdx = lcgRand(NUM_IDLE_EMOTIONS);
        idlePhase = EMOTION_HOLD;
        idlePhaseStart = now;
        moveToIdleAngle(IDLE_EMOTION_ANGLES[idleEmotionIdx]);
        Serial.print("IDLE:EMOTION:");
        Serial.println(IDLE_EMOTION_ANGLES[idleEmotionIdx]);
      }
    }
    break;

  case FLAP_CLOSING:
    if (elapsed >= FLAP_CLOSE_MS) {
      idlePhase = FLAP_OPENING;
      idlePhaseStart = now;
      startMove(CW_OPEN, CCW_OPEN);
    }
    break;

  case FLAP_OPENING:
    if (elapsed >= FLAP_OPEN_MS) {
      idleEmotionIdx = lcgRand(NUM_IDLE_EMOTIONS);
      idlePhase = EMOTION_HOLD;
      idlePhaseStart = now;
      moveToIdleAngle(IDLE_EMOTION_ANGLES[idleEmotionIdx]);
      Serial.print("IDLE:EMOTION:");
      Serial.println(IDLE_EMOTION_ANGLES[idleEmotionIdx]);
    }
    break;
  }
}

// ================================================================

void setup() {
  Serial.begin(115200);

  // Display
  if (!gfx->begin()) {
    Serial.println("Display init failed!");
    while (1)
      delay(100);
  }
  gfx->fillScreen(0x0000);

  // Filesystem
  if (!LittleFS.begin(true)) {
    Serial.println("LittleFS mount failed!");
    while (1)
      delay(100);
  }
  Serial.println("LittleFS mounted");

  // Show first frame
  showFrame("e2", 0);
  delay(500);

  // Servos
  ESP32PWM::allocateTimer(0);
  ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2);
  ESP32PWM::allocateTimer(3);

  sCW1.setPeriodHertz(50);
  sCW1.attach(13, 500, 2400);
  sCW2.setPeriodHertz(50);
  sCW2.attach(14, 500, 2400);
  sCCW1.setPeriodHertz(50);
  sCCW1.attach(21, 500, 2400);
  sCCW2.setPeriodHertz(50);
  sCCW2.attach(22, 500, 2400);

  cwCurrent = CW_OPEN;
  ccwCurrent = CCW_OPEN;
  writeGroupA(CW_OPEN, CCW_OPEN);
  delay(80);
  writeGroupB(CW_OPEN, CCW_OPEN);
  currentState = IDLE;

  // Start servo updates on core 0 (main loop runs on core 1)
  xTaskCreatePinnedToCore(servoTask, "servos", 2048, NULL, 2, &servoTaskHandle,
                          0);

  lastCommandTime = millis();
  lcgState = millis() ^ 0xDEADBEEFUL; // different sequence each boot

  Serial.println("READY");
}

void loop() {
  // Serial commands
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    // Any real command cancels autonomous idle and resets the timeout
    if (cmd.length() > 0 && cmd != "\n") {
      lastCommandTime = millis();
      if (autonomousIdle) {
        autonomousIdle = false;
        Serial.println("IDLE:AUTO_END");
      }
    }

    if (cmd == "CLOSE") {
      startMove(CW_CLOSED, CCW_CLOSED);
      currentState = CLOSING;
      animFrame = 0;
      lastFrameTime = 0;
      Serial.println("STATE:CLOSING");

    } else if (cmd == "OPEN") {
      startMove(CW_OPEN, CCW_OPEN);
      currentState = OPENING;
      animFrame = 0;
      lastFrameTime = 0;
      Serial.println("STATE:OPENING");

    } else if (cmd == "FLAP") {
      currentState = FLAPPING;
      flapClosing = true;
      flapStartTime = millis();
      animFrame = 0;
      lastFrameTime = 0;
      Serial.println("STATE:FLAPPING");

    } else if (cmd.startsWith("MOVE:")) {
      int deg = cmd.substring(5).toInt();
      deg = constrain(deg, 0, 75);
      int cwGoal = 500 + (int)(deg * 10.55f);
      int ccwGoal = 975 - (int)(deg * 10.55f);
      startMove(cwGoal, ccwGoal);
      Serial.print("STATE:MOVE:");
      Serial.println(deg);

    } else if (cmd == "PING") {
      Serial.println("PONG");
    }
  }

  // Autonomous idle: engage after NO_CMD_TIMEOUT_MS of silence
  unsigned long now = millis();
  if (!autonomousIdle && (now - lastCommandTime >= NO_CMD_TIMEOUT_MS)) {
    autonomousIdle = true;
    idlePhase = EMOTION_HOLD;
    idleEmotionIdx = 0;
    idlePhaseStart = now;
    moveToIdleAngle(IDLE_EMOTION_ANGLES[idleEmotionIdx]);
    Serial.println("IDLE:AUTO_START");
  }
  if (autonomousIdle) {
    updateAutonomousIdle();
  }

  // State transitions (servo updates run on core 0)
  if (moveJustFinished) {
    moveJustFinished = false;
    if (currentState == CLOSING) {
      currentState = HIDDEN;
      gfx->fillScreen(0x0000); // blank screen while hidden
      Serial.println("STATE:HIDDEN");
    } else if (currentState == OPENING) {
      currentState = IDLE;
      animFrame = 0;
      lastFrameTime = 0;
      Serial.println("STATE:IDLE");
    }
  }

  // Animate display
  updateAnimation();

  delay(1); // feed watchdog — prevents reset in idle states
}
