/*
 * Test: Sweep 3 servos directly on ESP32 GPIO pins.
 * Signal wires on GPIO 0, 22, 23.
 * Servo power (red) should go to 5V, ground (brown) to GND.
 */
#include <ESP32Servo.h>

Servo servo0;
Servo servo22;
Servo servo23;

void setup() {
  Serial.begin(115200);
  servo0.attach(0);
  servo22.attach(22);
  servo23.attach(23);
  delay(500);
  Serial.println("Servo sweep test on GPIO 0, 22, 23");
}

void loop() {
  Serial.println("-> 0 degrees");
  servo0.write(0);
  servo22.write(0);
  servo23.write(0);
  delay(1500);

  Serial.println("-> 90 degrees");
  servo0.write(90);
  servo22.write(90);
  servo23.write(90);
  delay(1500);

  Serial.println("-> 180 degrees");
  servo0.write(180);
  servo22.write(180);
  servo23.write(180);
  delay(1500);

  Serial.println("-> 90 degrees");
  servo0.write(90);
  servo22.write(90);
  servo23.write(90);
  delay(1500);
}
