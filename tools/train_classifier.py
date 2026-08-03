"""
Automatic local training (no manual Colab upload/download step).

Takes whatever is in dataset/raw/<product_id>/*.jpg (produced by
capture_product_photos.py), splits it into train/val, fine-tunes a YOLOv8
classification model, and saves the result straight into
cv_service/models/product_classifier.pt -- ready for main.py to use.

Runs on CPU by default (no GPU needed), so it's slower than Colab but fully
automatic: one command, no manual steps.

Usage:
    cv_service\\venv\\Scripts\\python.exe tools\\train_classifier.py
"""

import os
import random
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(ROOT, "dataset", "raw")
SPLIT_DIR = os.path.join(ROOT, "dataset", "split")
MODEL_OUT = os.path.join(ROOT, "cv_service", "models", "product_classifier.pt")
VAL_FRACTION = 0.15
EPOCHS = 30
IMG_SIZE = 224


def split_dataset():
    if not os.path.isdir(RAW_DIR) or not os.listdir(RAW_DIR):
        sys.exit(
            f"No photos found in {RAW_DIR}. "
            f"Run tools/capture_product_photos.py for each product first."
        )

    if os.path.exists(SPLIT_DIR):
        shutil.rmtree(SPLIT_DIR)

    product_ids = sorted(os.listdir(RAW_DIR))
    random.seed(0)

    for split in ("train", "val"):
        for pid in product_ids:
            os.makedirs(os.path.join(SPLIT_DIR, split, pid), exist_ok=True)

    for pid in product_ids:
        photos = os.listdir(os.path.join(RAW_DIR, pid))
        random.shuffle(photos)
        n_val = max(1, int(len(photos) * VAL_FRACTION))
        val_photos, train_photos = photos[:n_val], photos[n_val:]
        for fname in train_photos:
            shutil.copy(
                os.path.join(RAW_DIR, pid, fname),
                os.path.join(SPLIT_DIR, "train", pid, fname),
            )
        for fname in val_photos:
            shutil.copy(
                os.path.join(RAW_DIR, pid, fname),
                os.path.join(SPLIT_DIR, "val", pid, fname),
            )

    print(f"Split {len(product_ids)} products into train/val at {SPLIT_DIR}")
    return product_ids


def train():
    from ultralytics import YOLO

    model = YOLO("yolov8n-cls.pt")
    model.train(data=SPLIT_DIR, epochs=EPOCHS, imgsz=IMG_SIZE, device="cpu")

    metrics = model.val()
    print(f"Validation top1 accuracy: {metrics.top1:.3f}")
    print(f"Validation top5 accuracy: {metrics.top5:.3f}")

    os.makedirs(os.path.dirname(MODEL_OUT), exist_ok=True)
    shutil.copy(model.trainer.best, MODEL_OUT)
    print(f"Model saved to {MODEL_OUT} -- cv_service/main.py will pick it up automatically.")


def main():
    split_dataset()
    train()


if __name__ == "__main__":
    main()
