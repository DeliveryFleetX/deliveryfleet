import time
from arduino.app_utils import App

print("Open Serial Monitor. Send CHECK first. No automatic motion.", flush=True)


def loop():
    time.sleep(1)


App.run(user_loop=loop)
