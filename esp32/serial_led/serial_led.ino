/*
 * Phase 3.2 -- ESP32 serial command receiver
 *
 * Listens for commands over USB serial:
 *   CLOSE   -> turn on onboard LED
 *   OPEN    -> turn off onboard LED
 *   PING    -> respond with "PONG"
 *
 * Sends STATE changes back as "STATE:OPEN" / "STATE:CLOSED"
 */

#ifndef LED_BUILTIN
#define LED_BUILTIN 2  // most ESP32 boards; adjust if yours differs
#endif

String currentState = "OPEN";

void setup() {
  Serial.begin(115200);
  pinMode(LED_BUILTIN, OUTPUT);
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
  Serial.println("ESP32 ready");
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd == "CLOSE") {
      digitalWrite(LED_BUILTIN, HIGH);
      currentState = "CLOSED";
      Serial.println("STATE:CLOSED");
    } else if (cmd == "OPEN") {
      digitalWrite(LED_BUILTIN, LOW);
      currentState = "OPEN";
      Serial.println("STATE:OPEN");
    } else if (cmd == "PING") {
      Serial.println("PONG");
    } else if (cmd.length() > 0) {
      Serial.print("UNKNOWN:");
      Serial.println(cmd);
    }
  }
}
