# /// script
# requires-python = ">=3.12"
# dependencies = ["opencv-python==4.12.0.88"]
# ///
"""Shows a ChArUco board full-screen and saves webcam photos of it.

Run:   uv run --script scripts/capture_board.py
Keys:  F = refocus and lock (only before the first photo), SPACE = save, Q = quit
"""

import subprocess
import time
from pathlib import Path

import cv2
import numpy as np

CAMERA = "/dev/video0"
OUTPUT = Path(__file__).parent.parent / "data/calibration/webcam"
MIN_CORNERS = 12

DICTIONARY = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_5X5_100)
BOARD = cv2.aruco.CharucoBoard((7, 5), 0.04, 0.03, DICTIONARY)


def set_autofocus(on):
    setting = f"focus_automatic_continuous={int(on)}"
    subprocess.run(["v4l2-ctl", "-d", CAMERA, f"--set-ctrl={setting}"], check=True)


def draw_screen(photo, corners, ids, lines):
    """Board on the left, camera preview and text on the right."""
    screen = np.full((1080, 1920, 3), 255, np.uint8)
    board = BOARD.generateImage((1340, 980), marginSize=40)  # squares are 180 pixels
    screen[50:1030, 20:1360] = cv2.cvtColor(board, cv2.COLOR_GRAY2BGR)

    # The camera can see this preview. Blur it, or the detector finds two copies of each marker.
    preview = cv2.GaussianBlur(photo, (0, 0), 12)
    if ids is not None:
        for x, y in corners.reshape(-1, 2):
            cv2.circle(preview, (int(x), int(y)), 9, (0, 0, 255), -1)
    screen[50:331, 1390:1890] = cv2.resize(preview, (500, 281))

    for row, line in enumerate(lines):
        cv2.putText(screen, line, (1390, 390 + 45 * row), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2)
    return screen


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    detector = cv2.aruco.CharucoDetector(BOARD)

    camera = cv2.VideoCapture(CAMERA, cv2.CAP_V4L2)
    camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    set_autofocus(False)

    cv2.namedWindow("capture", cv2.WINDOW_NORMAL)
    cv2.setWindowProperty("capture", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    message = ""

    while True:
        ok, photo = camera.read()
        if not ok:
            raise SystemExit("Could not read from the webcam")

        corners, ids, _, _ = detector.detectBoard(photo)
        found = 0 if ids is None else len(ids)
        saved = len(list(OUTPUT.glob("*.png")))
        lines = [f"Corners: {found} of 24", f"Photos: {saved} (aim for 25)", message,
                 "", "SPACE  save photo", "F  refocus and lock", "Q  quit"]
        cv2.imshow("capture", draw_screen(photo, corners, ids, lines))
        key = cv2.waitKey(1) & 0xFF

        if key == ord("q"):
            break
        if key == ord("f"):
            if saved:
                message = "Focus stays locked now"
            else:
                set_autofocus(True)
                end = time.time() + 3
                while time.time() < end:  # keep reading so the camera can focus
                    camera.read()
                set_autofocus(False)
                message = "Focus locked"
        if key == ord(" "):
            if found < MIN_CORNERS:
                message = "Not saved: too few corners"
            else:
                cv2.imwrite(str(OUTPUT / f"{saved + 1:02d}.png"), photo)
                message = f"Saved photo {saved + 1}"

    camera.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
