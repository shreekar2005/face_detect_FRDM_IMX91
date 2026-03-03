import cv2
import os
import time
import threading
import asyncio
from flask import Flask, Response
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, filters

# ================== CONFIG ==================
GPIO_CHIP = "gpiochip0"
LED_PIN = "4"
SNAPSHOT_PATH = "snapshot.jpg"
DETECTION_COOLDOWN = 2

# ================== ENV ==================
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_IDS = [
    int(x) for x in os.getenv("ALLOWED_IDS", "").split(",")
    if x.strip().isdigit()
]

if not BOT_TOKEN or not ALLOWED_IDS:
    raise ValueError("Missing BOT_TOKEN or ALLOWED_IDS")

# ================== GLOBAL STATE ==================
active_users = {}
last_sent_time = 0
telegram_app = None
telegram_loop = None
detection_running = False

frame_lock = threading.Lock()
current_frame = None

# ================== TELEGRAM ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global detection_running

    user = update.effective_user
    username = user.username or user.first_name
    active_users[user.id] = username

    print(f"[BOT] Activated by @{username}")

    await update.message.reply_text("Bot session activated.")

    if not detection_running:
        detection_running = True
        threading.Thread(target=face_loop, daemon=True).start()
        print("[SYSTEM] Detection started.")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global detection_running

    user = update.effective_user
    username = user.username or user.first_name

    if user.id in active_users:
        del active_users[user.id]
        print(f"[BOT] Stopped by @{username}")

    await update.message.reply_text("Bot session stopped.")

    if len(active_users) == 0:
        detection_running = False
        print("[SYSTEM] No active users. Detection stopping.")

def send_snapshot():
    global last_sent_time

    if len(active_users) == 0:
        return

    if time.time() - last_sent_time < DETECTION_COOLDOWN:
        return

    print("[INFO] Sending snapshot...")

    for user_id, username in active_users.items():
        try:
            future = asyncio.run_coroutine_threadsafe(
                telegram_app.bot.send_photo(
                    chat_id=user_id,
                    photo=open(SNAPSHOT_PATH, "rb")
                ),
                telegram_loop
            )
            future.result(timeout=5)
            print(f"[TELEGRAM] Sent to @{username}")

        except Exception as e:
            print(f"[ERROR] @{username}: {e}")

    last_sent_time = time.time()

# ================== FACE LOOP ==================
def face_loop():
    global detection_running, current_frame

    face_cascade = cv2.CascadeClassifier(
        'haarcascade_frontalface_default.xml'
    )

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

    print("Face detection active...")

    try:
        while detection_running:

            ret, frame = cap.read()
            if not ret:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.3, 5)

            if len(faces) > 0:
                print(f"[{time.strftime('%H:%M:%S')}] Face detected")

                os.system(
                    f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=1"
                )

                for (x, y, w, h) in faces:
                    cv2.rectangle(frame, (x, y),
                                  (x+w, y+h), (0, 255, 0), 2)

                cv2.imwrite(SNAPSHOT_PATH, frame)
                send_snapshot()
            else:
                os.system(
                    f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=0"
                )

            with frame_lock:
                current_frame = frame.copy()

            time.sleep(0.05)

    finally:
        cap.release()
        os.system(
            f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=0"
        )
        print("[SYSTEM] Detection stopped.")

# ================== FLASK STREAM ==================
app = Flask(__name__)

def generate_stream():
    global current_frame
    while True:
        with frame_lock:
            if current_frame is None:
                continue
            ret, buffer = cv2.imencode('.jpg', current_frame)
            frame_bytes = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' +
               frame_bytes + b'\r\n')

@app.route('/')
def index():
    return '''
    <html>
        <body>
            <h2>Live Stream</h2>
            <img src="/video">
        </body>
    </html>
    '''

@app.route('/video')
def video():
    return Response(generate_stream(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# ================== MAIN ==================
if __name__ == "__main__":

    telegram_app = Application.builder().token(BOT_TOKEN).build()
    user_filter = filters.User(user_id=ALLOWED_IDS)

    telegram_app.add_handler(CommandHandler("start", start, filters=user_filter))
    telegram_app.add_handler(CommandHandler("stop", stop, filters=user_filter))

    # Proper loop capture (NO WARNING)
    async def post_init(app):
        global telegram_loop
        telegram_loop = asyncio.get_running_loop()

    telegram_app.post_init = post_init

    threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=5000, threaded=True),
        daemon=True
    ).start()

    telegram_app.run_polling()