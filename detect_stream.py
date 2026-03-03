import cv2
import os
import time
import threading
from flask import Flask, Response

GPIO_CHIP = "gpiochip0"
LED_PIN = "4"

app = Flask(__name__)
frame_lock = threading.Lock()
current_frame = None

def face_loop():
    global current_frame

    face_cascade = cv2.CascadeClassifier(
        "haarcascade_frontalface_default.xml"
    )

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

    print("Face detection + stream active...")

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

            with frame_lock:
                current_frame = frame.copy()

            time.sleep(0.05)

    finally:
        cap.release()
        os.system(f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=0")

def generate():
    global current_frame
    while True:
        with frame_lock:
            if current_frame is None:
                continue
            ret, buffer = cv2.imencode(".jpg", current_frame)
            frame_bytes = buffer.tobytes()

        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" +
               frame_bytes + b"\r\n")

@app.route("/")
def index():
    return "<img src='/video'>"

@app.route("/video")
def video():
    return Response(generate(),
        mimetype="multipart/x-mixed-replace; boundary=frame")

if __name__ == "__main__":
    threading.Thread(target=face_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=5000, threaded=True)
