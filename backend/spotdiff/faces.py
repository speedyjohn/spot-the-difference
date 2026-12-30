from pathlib import Path

import cv2
import numpy as np

MODEL = Path(__file__).with_name("face_detection_yunet_2023mar.onnx")
SIDE = 640
MIN_SCORE = 0.6

# OpenCV 5 warns about every model it loads.
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)


def face_mask(pixels: np.ndarray) -> np.ndarray:
    """True on faces and a little around them. A puzzle should not disfigure anybody."""
    height, width = pixels.shape[:2]
    scale = SIDE / max(height, width)
    small = cv2.resize(pixels, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    detector = cv2.FaceDetectorYN.create(str(MODEL), "", (small.shape[1], small.shape[0]), MIN_SCORE)
    _, faces = detector.detect(cv2.cvtColor(small, cv2.COLOR_RGB2BGR))

    mask = np.zeros((height, width), np.uint8)
    for x, y, w, h in [] if faces is None else faces[:, :4] / scale:
        centre = (round(float(x + w / 2)), round(float(y + h / 2)))
        cv2.ellipse(mask, centre, (round(float(w * 0.7)), round(float(h * 0.75))), 0, 0, 360, 1, -1)
    return mask.astype(bool)
