"""
JELdem product-detection service (Phase 5).

Three-stage pipeline watching cam2's shelf ROI:
  1. Hand detection    -- MediaPipe HandLandmarker finds hands in the frame
  2. Pose tracking      -- landmark positions tell us if a hand is inside the ROI
  3. Interaction event  -- a hand entering then leaving the ROI means "something
                            was picked up (or put back)"

When that fires, the ROI is cropped and classified with the model trained in
notebooks/train_product_classifier.ipynb (or tools/train_classifier.py). If
confidence clears the threshold, the result is POSTed to JELdem's
/api/cart/add/ for whoever the currently active Visit is.

Runs as its own long-lived process -- this kind of continuous video loop
doesn't belong inside a Django request/response cycle.
"""

import json
import os
import time

import cv2
import mediapipe as mp
import requests
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

def safe_imshow(window_name, img):
    """No display in a headless/Docker context -- don't crash, just skip the preview."""
    try:
        cv2.imshow(window_name, img)
    except cv2.error:
        pass


def safe_waitkey(delay_ms):
    try:
        return cv2.waitKey(delay_ms) & 0xFF
    except cv2.error:
        return 0xFF


def safe_destroy_windows():
    try:
        cv2.destroyAllWindows()
    except cv2.error:
        pass


# cam-reverse runs on the host (see camera_stream.py comment in the Django
# project for why); JELDEM_API_URL points at the Django service, which in
# docker-compose is reachable by its service name on the shared network.
CAM_BRIDGE_HOST = os.environ.get("CAM_BRIDGE_HOST", "localhost:5000")
JELDEM_HOST = os.environ.get("JELDEM_HOST", "localhost:8000")
CAM2_PRODUCT_SHELF = f"http://{CAM_BRIDGE_HOST}/camera/PTZB363874RNRGH"
JELDEM_API_URL = f"http://{JELDEM_HOST}/api/cart/add/"
ROI_PATH = os.path.join(os.path.dirname(__file__), "roi.json")
HAND_MODEL_PATH = os.path.join(os.path.dirname(__file__), "models", "hand_landmarker.task")
CLASSIFIER_PATH = os.path.join(os.path.dirname(__file__), "models", "product_classifier.pt")

CONFIDENCE_THRESHOLD = 0.6     # minimum classifier confidence to add to cart
COOLDOWN_SECONDS = 3.0         # ignore new events for a bit after firing, avoid double-counts


def load_roi():
    if not os.path.exists(ROI_PATH):
        raise SystemExit(f"No ROI configured at {ROI_PATH}. Run select_roi.py first.")
    with open(ROI_PATH) as f:
        return json.load(f)


def load_hand_detector():
    if not os.path.exists(HAND_MODEL_PATH):
        raise SystemExit(
            f"Missing hand landmark model at {HAND_MODEL_PATH}. "
            f"Download it from https://storage.googleapis.com/mediapipe-models/"
            f"hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
        )
    base_options = mp_python.BaseOptions(model_asset_path=HAND_MODEL_PATH)
    options = mp_vision.HandLandmarkerOptions(
        base_options=base_options,
        num_hands=2,
        min_hand_detection_confidence=0.5,
        min_hand_presence_confidence=0.5,
    )
    return mp_vision.HandLandmarker.create_from_options(options)


def load_classifier():
    if not os.path.exists(CLASSIFIER_PATH):
        print(f"[warn] No trained model at {CLASSIFIER_PATH} yet.")
        print("[warn] Running in hand-tracking-only mode: pickups will be logged but not added to cart.")
        print("[warn] Train one with tools/train_classifier.py (or the Colab notebook) and drop it here.")
        return None
    from ultralytics import YOLO
    return YOLO(CLASSIFIER_PATH)


def hand_in_roi(hand_landmarker_result, frame_w, frame_h, roi):
    """True if any detected hand has a landmark inside the ROI rectangle."""
    x, y, w, h = roi["x"], roi["y"], roi["w"], roi["h"]
    for hand_landmarks in hand_landmarker_result.hand_landmarks:
        for lm in hand_landmarks:
            px, py = lm.x * frame_w, lm.y * frame_h
            if x <= px <= x + w and y <= py <= y + h:
                return True
    return False


def classify_roi(model, roi_frame):
    results = model.predict(roi_frame, verbose=False)[0]
    top1 = results.probs.top1
    confidence = float(results.probs.top1conf)
    product_id = results.names[top1]
    return product_id, confidence


def add_to_cart(product_id):
    try:
        resp = requests.post(JELDEM_API_URL, json={"product_id": product_id}, timeout=5)
        print(f"[cart] POST product_id={product_id} -> {resp.status_code} {resp.text}")
    except requests.RequestException as e:
        print(f"[cart] Failed to reach JELdem API: {e}")


def main():
    roi = load_roi()
    x, y, w, h = roi["x"], roi["y"], roi["w"], roi["h"]
    hand_detector = load_hand_detector()
    classifier = load_classifier()

    cam = cv2.VideoCapture(CAM2_PRODUCT_SHELF)
    if not cam.isOpened():
        raise SystemExit(f"Could not open camera stream at {CAM2_PRODUCT_SHELF}")

    print(f"Watching shelf ROI ({x},{y},{w},{h}) for hand interactions... Ctrl+C to stop.")

    hand_was_in_roi = False
    last_fire_time = 0.0

    while True:
        ret, frame = cam.read()
        if not ret or frame is None:
            continue

        frame_h, frame_w = frame.shape[:2]
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = hand_detector.detect(mp_image)

        hand_now_in_roi = hand_in_roi(result, frame_w, frame_h, roi)
        now = time.time()
        in_cooldown = (now - last_fire_time) < COOLDOWN_SECONDS

        # Interaction event: a hand was in the ROI and just left it.
        if hand_was_in_roi and not hand_now_in_roi and not in_cooldown:
            last_fire_time = now
            roi_frame = frame[y:y + h, x:x + w]

            if classifier is None:
                print("[hand] Pickup detected (no classifier loaded, not adding to cart)")
            else:
                product_id, confidence = classify_roi(classifier, roi_frame)
                print(f"[detect] {product_id} (confidence={confidence:.2f})")
                if confidence >= CONFIDENCE_THRESHOLD:
                    add_to_cart(product_id)
                else:
                    print(f"[detect] Confidence below threshold ({CONFIDENCE_THRESHOLD}), ignoring")

        hand_was_in_roi = hand_now_in_roi

        cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
        safe_imshow("cv_service - shelf view", frame)
        if safe_waitkey(1) == 27:
            break

    cam.release()
    safe_destroy_windows()


if __name__ == "__main__":
    main()
