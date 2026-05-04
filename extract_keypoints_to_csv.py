import argparse
import glob
import os
from typing import Optional, Sequence

import cv2
import mediapipe as mp
import pandas as pd
from tqdm import tqdm


def extract_keypoints_bgr_image(image_bgr, pose: mp.solutions.pose.Pose, *, include_visibility: bool) -> Optional[list[float]]:
    image_rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    result = pose.process(image_rgb)

    if not result.pose_landmarks:
        return None

    keypoints: list[float] = []
    for lm in result.pose_landmarks.landmark:
        if include_visibility:
            keypoints.extend([lm.x, lm.y, lm.z, lm.visibility])
        else:
            keypoints.extend([lm.x, lm.y, lm.z])

    return keypoints


def keypoint_columns(*, include_visibility: bool) -> list[str]:
    cols: list[str] = []
    for i in range(33):
        cols.append(f"kp{i}_x")
        cols.append(f"kp{i}_y")
        cols.append(f"kp{i}_z")
        if include_visibility:
            cols.append(f"kp{i}_v")
    return cols


def iter_images(folder: str) -> Sequence[str]:
    patterns = ["*.png", "*.jpg", "*.jpeg", "*.bmp"]
    files: list[str] = []
    for pat in patterns:
        files.extend(glob.glob(os.path.join(folder, pat)))
    return sorted(files)


def video_id_from_filename(filename: str) -> str:
    # Expected: adl01_xxx.png / fall05_xxx.jpg
    return filename.split("_", 1)[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract MediaPipe Pose keypoints from images in fall/normal folders and write to CSV")
    parser.add_argument(
        "--dataset-dir",
        default=r"C:\Users\p\Pictures\data_organised_images_224",
        help="Folder that contains 'normal' and 'fall' subfolders",
    )
    parser.add_argument(
        "--out-csv",
        default=r"C:\Users\p\Pictures\data_organised_images_224\keypoints.csv",
        help="Output CSV path",
    )
    parser.add_argument(
        "--include-visibility",
        action="store_true",
        help="Include MediaPipe landmark visibility score (recommended; matches 132 values per frame)",
    )
    parser.add_argument(
        "--static-image-mode",
        action="store_true",
        help="Use static_image_mode=True (slower but sometimes more robust for single images)",
    )
    parser.add_argument(
        "--min-detection-confidence",
        type=float,
        default=0.5,
    )
    parser.add_argument(
        "--max-images",
        type=int,
        default=0,
        help="If > 0, process only the first N images (useful for quick tests)",
    )
    args = parser.parse_args()

    dataset_dir = args.dataset_dir
    normal_dir = os.path.join(dataset_dir, "normal")
    fall_dir = os.path.join(dataset_dir, "fall")

    if not os.path.isdir(normal_dir):
        raise FileNotFoundError(f"Missing folder: {normal_dir}")
    if not os.path.isdir(fall_dir):
        raise FileNotFoundError(f"Missing folder: {fall_dir}")

    include_visibility = bool(args.include_visibility)

    normal_files = iter_images(normal_dir)
    fall_files = iter_images(fall_dir)
    all_items: list[tuple[str, int]] = [(p, 0) for p in normal_files] + [(p, 1) for p in fall_files]

    if int(args.max_images) > 0:
        all_items = all_items[: int(args.max_images)]

    if not all_items:
        raise RuntimeError("No images found under normal/ and fall/")

    mp_pose = mp.solutions.pose
    rows: list[list[object]] = []

    with mp_pose.Pose(
        static_image_mode=bool(args.static_image_mode),
        model_complexity=1,
        enable_segmentation=False,
        min_detection_confidence=float(args.min_detection_confidence),
    ) as pose:
        for path, label in tqdm(all_items, desc="Extracting", unit="img"):
            img = cv2.imread(path)
            if img is None:
                continue

            kps = extract_keypoints_bgr_image(img, pose, include_visibility=include_visibility)
            if kps is None:
                continue

            base = os.path.basename(path)
            vid = video_id_from_filename(base)
            rows.append([path, base, vid, label, *kps])

    cols = ["path", "filename", "video_id", "label"] + keypoint_columns(include_visibility=include_visibility)
    df = pd.DataFrame(rows, columns=cols)
    os.makedirs(os.path.dirname(args.out_csv), exist_ok=True)
    df.to_csv(args.out_csv, index=False)

    print("\nDone")
    print(f"Wrote: {args.out_csv}")
    print(f"Rows: {len(df)}")
    print("Label mapping: 0=normal, 1=fall")
    print("Tip: use --include-visibility to get 132 values/frame (33*(x,y,z,v))")


if __name__ == "__main__":
    main()
