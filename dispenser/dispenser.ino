#include <Servo.h>

Servo servo1;
Servo servo2;

const int servo1Pin = 9;
const int servo2Pin = 10;

const int stepSize = 2;
const int delayTime = 20;

void setup() {
  Serial.begin(9600);

  servo1.attach(servo1Pin);
  servo2.attach(servo2Pin);

  // Both arms fully retracted
  servo1.write(180);
  servo2.write(0);

  Serial.println("System Ready!");
  Serial.println("Send 'S' to start the sequence.");
}

void loop() {

  if (Serial.available()) {
    char command = Serial.read();

    if (command == 'S' || command == 's') {

      Serial.println("Sequence Started!");

      // STEP 1: Arm 2 extends (0 -> 180)
      Serial.println("Arm 2 Extending");
      for (int angle = 0; angle <= 180; angle += stepSize) {
        servo2.write(angle);
        delay(delayTime);
      }

      delay(500);

      // STEP 2: Arm 2 retracts (180 -> 0)
      Serial.println("Arm 2 Retracting");
      for (int angle = 180; angle >= 0; angle -= stepSize) {
        servo2.write(angle);
        delay(delayTime);
      }

      delay(500);

      // STEP 3: Arm 1 extends (180 -> 0)
      Serial.println("Arm 1 Extending");
      for (int angle = 180; angle >= 0; angle -= stepSize) {
        servo1.write(angle);
        delay(delayTime);
      }

      delay(500);

      // STEP 4: Arm 1 retracts (0 -> 180)
      Serial.println("Arm 1 Retracting");
      for (int angle = 0; angle <= 180; angle += stepSize) {
        servo1.write(angle);
        delay(delayTime);
      }

      Serial.println("Sequence Completed!");
      Serial.println("Send 'S' to run again.");
    }
  }
}
