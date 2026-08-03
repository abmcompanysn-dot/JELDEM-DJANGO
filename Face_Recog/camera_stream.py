import os

import cv2

# MAHU Vision cameras, bridged locally by cam-reverse (http_server.ts) on port 5000.
# cam-reverse itself always runs natively on the host (not in Docker -- it needs
# raw UDP broadcast to find the cameras, which doesn't containerize cleanly on
# Windows). CAM_BRIDGE_HOST lets a containerized JELdem reach it via
# "host.docker.internal:5000" instead of "localhost:5000".
CAM_BRIDGE_HOST = os.environ.get("CAM_BRIDGE_HOST", "localhost:5000")
CAM1_ENTRY_EXIT = f"http://{CAM_BRIDGE_HOST}/camera/PTZB390866FSSFF"
CAM2_PRODUCT_SHELF = f"http://{CAM_BRIDGE_HOST}/camera/PTZB363874RNRGH"


def open_camera(url):
    """Open a cam-reverse MJPEG stream as an OpenCV VideoCapture source."""
    return cv2.VideoCapture(url)


def safe_imshow(window_name, img):
    """
    cv2.imshow() on this Windows desktop pops up a live preview window.
    In a headless environment (e.g. inside Docker) there's no display to
    draw to and it would raise -- swallow that instead of crashing.
    """
    try:
        cv2.imshow(window_name, img)
    except cv2.error:
        pass


def safe_waitkey(delay_ms):
    """Same headless-safety as safe_imshow(); returns a harmless key code on failure."""
    try:
        return cv2.waitKey(delay_ms) & 0xFF
    except cv2.error:
        return 0xFF


def safe_destroy_windows():
    try:
        cv2.destroyAllWindows()
    except cv2.error:
        pass
