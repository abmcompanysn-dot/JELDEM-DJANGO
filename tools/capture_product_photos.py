"""
Product photo capture tool (Phase 3).

Connects to cam2 (the product-shelf camera, bridged locally by cam-reverse),
and saves a burst of photos for one product into dataset/raw/<product_id>/.
Run once per product in the catalog -- rotate the item slowly in front of
the camera while it captures, so the later-trained classifier sees it from
many angles.

Usage:
    venv\\Scripts\\python.exe tools\\capture_product_photos.py
"""

import os
import time

import cv2

CAM2_PRODUCT_SHELF = "http://localhost:5000/camera/PTZB363874RNRGH"
DATASET_DIR = os.path.join(os.path.dirname(__file__), "..", "dataset", "raw")
PHOTOS_PER_PRODUCT = 40
CAPTURE_INTERVAL_SECONDS = 0.5


def capture_product(product_id):
    out_dir = os.path.join(DATASET_DIR, str(product_id))
    os.makedirs(out_dir, exist_ok=True)

    cam = cv2.VideoCapture(CAM2_PRODUCT_SHELF)
    if not cam.isOpened():
        print(f"Could not open camera stream at {CAM2_PRODUCT_SHELF}")
        return

    print(f"Capturing {PHOTOS_PER_PRODUCT} photos for product '{product_id}'.")
    print("Hold the product in front of cam2 and rotate it slowly...")

    saved = 0
    last_capture = 0.0
    while saved < PHOTOS_PER_PRODUCT:
        ret, frame = cam.read()
        if not ret or frame is None:
            continue

        now = time.time()
        if now - last_capture < CAPTURE_INTERVAL_SECONDS:
            cv2.imshow("Product capture (press ESC to abort)", frame)
            if cv2.waitKey(1) & 0xFF == 27:
                break
            continue

        path = os.path.join(out_dir, f"{product_id}_{saved:03d}.jpg")
        cv2.imwrite(path, frame)
        saved += 1
        last_capture = now
        print(f"  saved {path} ({saved}/{PHOTOS_PER_PRODUCT})")

        cv2.imshow("Product capture (press ESC to abort)", frame)
        if cv2.waitKey(1) & 0xFF == 27:
            break

    cam.release()
    cv2.destroyAllWindows()
    print(f"Done: {saved} photos saved to {out_dir}")


def main():
    print("=== JELdem product photo capture ===")
    print(f"Dataset root: {os.path.abspath(DATASET_DIR)}")
    while True:
        product_id = input("\nProduct ID to capture (blank to quit): ").strip()
        if not product_id:
            break
        capture_product(product_id)


if __name__ == "__main__":
    main()
