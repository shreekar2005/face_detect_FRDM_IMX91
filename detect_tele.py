import cv2
import os
import time
import asyncio
import threading
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, filters

GPIO_CHIP = "gpiochip0"
LED_PIN = "4"
SNAPSHOT_PATH = "snapshot.jpg"
COOLDOWN = 2

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
ALLOWED_IDS = [
    int(x) for x in os.getenv("ALLOWED_IDS", "").split(",")
    if x.strip().isdigit()
]

if not BOT_TOKEN or not ALLOWED_IDS:
    raise ValueError("Missing BOT_TOKEN or ALLOWED_IDS")

telegram_app = None
telegram_loop = None
active_users = {}
last_sent = 0
detection_running = False

# ================= TELEGRAM =================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global detection_running

    user = update.effective_user
    username = user.username or user.first_name

    active_users[user.id] = username

    print(f"[BOT] Activated by @{username} (ID: {user.id})")

    await update.message.reply_text("Detection started.")

    if not detection_running:
        detection_running = True
        threading.Thread(target=face_loop, daemon=True).start()
        print("[SYSTEM] Face detection thread started")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global detection_running

    user = update.effective_user
    username = user.username or user.first_name

    active_users.pop(user.id, None)

    print(f"[BOT] Stopped by @{username} (ID: {user.id})")

    await update.message.reply_text("Detection stopped.")

    if not active_users:
        detection_running = False
        print("[SYSTEM] No active users. Detection stopping.")

def send_snapshot():
    global last_sent

    if not active_users:
        return

    if time.time() - last_sent < COOLDOWN:
        return

    print("[INFO] Sending snapshot to active users...")

    for uid, username in active_users.items():
        try:
            future = asyncio.run_coroutine_threadsafe(
                telegram_app.bot.send_photo(
                    chat_id=uid,
                    photo=open(SNAPSHOT_PATH, "rb")
                ),
                telegram_loop
            )
            future.result(timeout=5)

            print(f"[TELEGRAM] Sent snapshot to @{username} (ID: {uid})")

        except Exception as e:
            print(f"[ERROR] Failed sending to @{username}: {e}")

    last_sent = time.time()

# ================= FACE LOOP =================
def face_loop():
    global detection_running

    face_cascade = cv2.CascadeClassifier(
        "haarcascade_frontalface_default.xml"
    )

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

    print("[SYSTEM] Face detection active...")

    try:
        while detection_running:
            ret, frame = cap.read()
            if not ret:
                break

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(gray, 1.3, 5)

            if len(faces) > 0:
                print(f"[DETECT] Face detected at {time.strftime('%H:%M:%S')}")

                os.system(f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=1")

                cv2.imwrite(SNAPSHOT_PATH, frame)
                send_snapshot()
            else:
                os.system(f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=0")

            time.sleep(0.05)

    finally:
        cap.release()
        os.system(f"timeout 0.1s gpioset -c {GPIO_CHIP} {LED_PIN}=0")
        print("[SYSTEM] Detection stopped")

# ================= MAIN =================
if __name__ == "__main__":

    print("[SYSTEM] Starting Telegram bot...")

    telegram_app = Application.builder().token(BOT_TOKEN).build()
    user_filter = filters.User(user_id=ALLOWED_IDS)

    telegram_app.add_handler(CommandHandler("start", start, filters=user_filter))
    telegram_app.add_handler(CommandHandler("stop", stop, filters=user_filter))

    async def post_init(app):
        global telegram_loop
        telegram_loop = asyncio.get_running_loop()
        print("[SYSTEM] Telegram event loop initialized")

    telegram_app.post_init = post_init

    telegram_app.run_polling()
