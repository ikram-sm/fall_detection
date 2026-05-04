# -*- coding: utf-8 -*-
"""Motion tracking (frame-diff) over an entire video.

- Reads the video frame-by-frame.
- Computes absdiff between consecutive frames.
- Thresholds + dilates to get motion blobs.
- Draws bounding boxes for blobs above a minimum area.

Default video file is expected to be alongside this script:
  "WhatsApp Video 2026-04-10 at 11.57.49.mp4"

Usage:
  python tracking.py
  python tracking.py --video "C:\\path\\to\\video.mp4"
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def parse_args() -> argparse.Namespace:
    default_video = Path(__file__).with_name(
        "WhatsApp Video 2026-04-10 at 11.57.49.mp4"
    )

    parser = argparse.ArgumentParser(description="Motion tracking via frame differencing")
    parser.add_argument(
        "--video",
        type=str,
        default=str(default_video),
        help="Path to input video",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=60,
        help="Binary threshold value (0-255)",
    )
    parser.add_argument(
        "--method",
        choices=["mog2", "diff"],
        default="mog2",
        help="Motion mask method: 'mog2' (background subtraction) or 'diff' (frame-to-frame)",
    )
    parser.add_argument(
        "--min-area",
        type=float,
        default=900.0,
        help="Minimum contour area to consider as motion",
    )
    parser.add_argument(
        "--dilate-iters",
        type=int,
        default=3,
        help="Dilation iterations",
    )
    parser.add_argument(
        "--warmup-frames",
        type=int,
        default=30,
        help="Number of initial frames to let MOG2 learn the background",
    )
    parser.add_argument(
        "--learning-rate",
        type=float,
        default=None,
        help="Override MOG2 learning rate (e.g. 0.001). Default: auto, with faster warmup",
    )
    parser.add_argument(
        "--blur-ksize",
        type=int,
        default=5,
        help="Gaussian blur kernel size (odd number)",
    )
    parser.add_argument(
        "--show-mask",
        action="store_true",
        default=True,
        help="Show motion mask window (recommended)",
    )
    parser.add_argument(
        "--show-moving-only",
        action="store_true",
        default=True,
        help="Show masked frame containing only moving pixels",
    )
    return parser.parse_args()


def find_contours(binary_img: np.ndarray):
    # OpenCV 4: returns (contours, hierarchy)
    # OpenCV 3: returns (image, contours, hierarchy)
    result = cv2.findContours(binary_img, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if len(result) == 2:
        contours, hierarchy = result
    else:
        _, contours, hierarchy = result
    return contours, hierarchy


def main() -> int:
    args = parse_args()

    video_path = Path(args.video)
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise SystemExit(f"Could not open video: {video_path}")

    ret, prev_frame = cap.read()
    if not ret or prev_frame is None:
        raise SystemExit("Could not read first frame from video")

    blur_ksize = args.blur_ksize
    if blur_ksize % 2 == 0:
        blur_ksize += 1

    window_name = "Tracking"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)

    mask_window = "Motion Mask"
    moving_only_window = "Moving Only"
    if args.show_mask:
        cv2.namedWindow(mask_window, cv2.WINDOW_NORMAL)
    if args.show_moving_only:
        cv2.namedWindow(moving_only_window, cv2.WINDOW_NORMAL)

    backsub = None
    if args.method == "mog2":
        # detectShadows=True outputs shadows as 127; we remove them later.
        backsub = cv2.createBackgroundSubtractorMOG2(
            history=500,
            varThreshold=16,
            detectShadows=True,
        )

    morph_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    frame_index = 0

    while True:
        ret, frame = cap.read()
        if not ret or frame is None:
            break

        if args.method == "diff":
            diff = cv2.absdiff(prev_frame, frame)
            gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
            blur = cv2.GaussianBlur(gray, (blur_ksize, blur_ksize), 0)
            _, motion_mask = cv2.threshold(blur, args.threshold, 255, cv2.THRESH_BINARY)
        else:
            # Background subtraction generally gives a better person mask than 2-frame diff.
            if args.learning_rate is not None:
                lr = args.learning_rate
            else:
                lr = 0.5 if frame_index < args.warmup_frames else -1

            fgmask = backsub.apply(frame, learningRate=lr)
            # Remove shadows (127) and binarize.
            _, motion_mask = cv2.threshold(fgmask, 200, 255, cv2.THRESH_BINARY)

        # Clean mask
        motion_mask = cv2.GaussianBlur(motion_mask, (blur_ksize, blur_ksize), 0)
        _, motion_mask = cv2.threshold(motion_mask, 127, 255, cv2.THRESH_BINARY)
        motion_mask = cv2.morphologyEx(motion_mask, cv2.MORPH_OPEN, morph_kernel, iterations=1)
        motion_mask = cv2.morphologyEx(motion_mask, cv2.MORPH_CLOSE, morph_kernel, iterations=1)
        motion_mask = cv2.dilate(motion_mask, None, iterations=args.dilate_iters)

        if args.show_mask:
            cv2.imshow(mask_window, motion_mask)

        contours, _ = find_contours(motion_mask)

        status = "No movement"
        for contour in contours:
            if cv2.contourArea(contour) < args.min_area:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
            status = "Movement"

        if args.show_moving_only:
            moving_only = cv2.bitwise_and(frame, frame, mask=motion_mask)
            cv2.imshow(moving_only_window, moving_only)

        cv2.putText(
            frame,
            f"Status: {status}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 0, 255),
            2,
        )

        if args.method == "mog2" and frame_index < args.warmup_frames:
            cv2.putText(
                frame,
                "Calibrating background...",
                (10, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 0, 255),
                2,
            )

        cv2.imshow(window_name, frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q") or key == 27:  # q or ESC
            break

        prev_frame = frame
        frame_index += 1

    cap.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
