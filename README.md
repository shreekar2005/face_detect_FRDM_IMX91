# face detection + gpio + telegram + stream

this project implements a face detection system using opencv. it can control a gpio led, send telegram alerts with snapshots, and stream live mjpeg video over http.

the project is written in python and uses threading + asyncio for concurrency.

---

### directory structure

```text
.
├── detect.py                    # face detection + gpio led only
├── detect_stream.py             # face detection + led + mjpeg web stream
├── detect_tele.py               # face detection + led + telegram alerts
├── detect_tele_stream.py        # combined: detection + telegram + stream
├── stream_cam.py                # standalone camera stream test
├── telebot.py                   # telegram bot experimentation file
├── haarcascade_frontalface_default.xml   # opencv haar model
├── snapshot.jpg                 # last captured frame (generated)
├── requirements.txt             # python dependencies
├── .env                         # telegram bot token + allowed ids
├── venv/                        # python virtual environment (ignored by git)
└── README.md
```

note:
`snapshot.jpg` is generated automatically during detection.
`venv/` is your local virtual environment and should not be committed.
---

### how it works

the system consists of three major components:

1. **face detection (opencv)**
2. **gpio control (libgpiod via gpioset)**
3. **telegram bot integration (async)**

---

### 1. face detection

implemented using:

* OpenCV
* haar cascade model (`haarcascade_frontalface_default.xml`)

logic:

* camera opened with `cv2.VideoCapture(0)`
* frame resized to 320x240
* converted to grayscale
* `detectMultiScale()` used for detection
* if face detected:

  * led turns on
  * snapshot saved
  * telegram alert (if enabled)

---

### 2. gpio control

uses linux character device gpio interface:

```bash
gpioset -c gpiochip0 4=1
```

requires:

* user added to gpio group
* proper udev rule

device used:

```
/dev/gpiochip*
```

---

### 3. telegram integration

uses:

* Telegram
* python-telegram-bot (v20+ async api)

features:

* `/start` → activates detection
* `/stop` → stops detection
* snapshot sent on face detection
* cooldown prevents spam

bot must be created via **@BotFather** inside telegram.

---

### program variants

| file                  | gpio | telegram | stream |
| --------------------- | ---- | -------- | ------ |
| detect.py             | ✓    | ✗        | ✗      |
| detect_stream.py      | ✓    | ✗        | ✓      |
| detect_tele.py        | ✓    | ✓        | ✗      |
| detect_tele_stream.py | ✓    | ✓        | ✓      |

---

### setup instructions

1. create virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

2. install dependencies

```bash
pip install -r requirements.txt
```

3. create `.env` file

```text
BOT_TOKEN=your_bot_token_here
ALLOWED_IDS=123456789
```

4. run any module

```bash
python detect.py
```

or

```bash
python detect_tele.py
```

or

```bash
python detect_stream.py
```

---

### mjpeg stream

for stream versions:

```
http://<your-device-ip>:5000
```

served using flask multipart boundary streaming.

---

### requirements

* python 3.10+
* opencv-python
* flask
* python-telegram-bot
* python-dotenv
* linux with libgpiod
* camera supported by v4l2

---

### typical workflow

1. start bot
2. send `/start`
3. detection thread begins
4. face detected → led on → snapshot saved → telegram alert
5. `/stop` to halt detection

---

### cleanup

remove virtual environment:

```bash
rm -rf venv
```

clear snapshot:

```bash
rm snapshot.jpg
```

---
