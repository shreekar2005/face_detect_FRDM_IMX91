import cv2
import os
import time

GPIO_CHIP = "gpiochip0"
LED_PIN = "4"

face_cascade = cv2.CascadeClassifier(
    "haarcascade_frontalface_default.xml"
)

cap = cv2.VideoCapture(0)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

print("Face detection active...")

try:
    while True:
        ret, frame = cap.read()
        if not ret:
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.3, 5)

        if len(faces) > 0:
            os.system(f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=1")
        else:
            os.system(f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=0")

        time.sleep(0.05)

finally:
    cap.release()
    os.system(f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=0")
