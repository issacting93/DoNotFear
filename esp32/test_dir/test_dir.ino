/*
 * Gaze-reactive sculpture with round display
 *
 * TEST VERSION WITHOUT LARGE IMAGE ARRAY
 */

#include <Arduino_GFX_Library.h>
#include <ESP32Servo.h>

// ---- Colors (RGB565) ----
#define BLACK    0x0000
#define WHITE    0xFFFF
#define RED      0xF800
#define GREEN    0x07E0
#define BLUE     0x001F

// ---- Display ----
Arduino_DataBus *bus = new Arduino_ESP32SPI(2, 15, 18, 23, -1);
Arduino_GFX *gfx = new Arduino_GC9A01(bus, 4, 0, true);

// ---- Servos ----
Servo sCW1, sCW2, sCCW1, sCCW2;

void setup() {
  Serial.begin(115200);
  if (!gfx->begin()) {
    Serial.println("Display init failed!");
    while (1) delay(100);
  }
  gfx->fillScreen(RED);
  delay(1000);
  Serial.println("READY");
}

void loop() {
  gfx->fillScreen(BLUE);
  delay(500);
  gfx->fillScreen(GREEN);
  delay(500);
}
