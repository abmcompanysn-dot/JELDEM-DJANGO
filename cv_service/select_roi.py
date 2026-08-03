"""
One-time helper: pick the shelf region cam2 should watch for product pickups.

Opens a live cam2 frame, lets you drag a rectangle around the shelf area,
and saves it to roi.json for main.py to use.
"""

import json
import os

import cv2

CAM2_PRODUCT_SHELF = "http://localhost:5000/camera/PTZB363874RNRGH"
ROI_PATH = os.path.join(os.path.dirname(__file__), "roi.json")


def main():
    cam = cv2.VideoCapture(CAM2_PRODUCT_SHELF)
    ret, frame = None, None
    for _ in range(50):  # a network stream needs a few reads before frames arrive reliably
        ret, frame = cam.read()
        if ret and frame is not None:
            break
    cam.release()

    if not ret or frame is None:
        print("Could not get a frame from cam2. Is cam-reverse running and connected?")
        return

    print("Drag a rectangle around the shelf area, then press ENTER or SPACE.")
    x, y, w, h = cv2.selectROI("Select shelf ROI", frame, showCrosshair=True)
    cv2.destroyAllWindows()

    if w == 0 or h == 0:
        print("No region selected, aborting.")
        return

    with open(ROI_PATH, "w") as f:
        json.dump({"x": int(x), "y": int(y), "w": int(w), "h": int(h)}, f)
    print(f"Saved ROI {x},{y},{w},{h} to {ROI_PATH}")


if __name__ == "__main__":
    main()
