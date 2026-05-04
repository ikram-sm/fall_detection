import argparse
import os
import shutil

import pandas as pd
from tqdm import tqdm


def main() -> None:
    parser = argparse.ArgumentParser(description="Export only images where MediaPipe detected pose (based on keypoints.csv)")
    parser.add_argument(
        "--keypoints-csv",
        default=r"C:\Users\p\Pictures\data_organised_images_224\keypoints.csv",
        help="CSV produced by extract_keypoints_to_csv.py (contains only detected images)",
    )
    parser.add_argument(
        "--out-dir",
        default=r"C:\Users\p\Pictures\data_organised_images_224\detected_images",
        help="Output directory to copy/move detected images into",
    )
    parser.add_argument(
        "--mode",
        choices=["copy", "move"],
        default="copy",
        help="copy (safe) or move (saves disk space)",
    )
    args = parser.parse_args()

    df = pd.read_csv(args.keypoints_csv, usecols=["path", "label"])
    # keypoints.csv already excludes non-detected frames; just dedupe in case.
    df = df.dropna(subset=["path"]).drop_duplicates(subset=["path"])

    out_normal = os.path.join(args.out_dir, "normal")
    out_fall = os.path.join(args.out_dir, "fall")
    os.makedirs(out_normal, exist_ok=True)
    os.makedirs(out_fall, exist_ok=True)

    op = shutil.copy2 if args.mode == "copy" else shutil.move

    copied = 0
    missing = 0

    for path, label in tqdm(df.itertuples(index=False, name=None), total=len(df), desc="Exporting", unit="img"):
        if not isinstance(path, str) or not path:
            continue
        if not os.path.exists(path):
            missing += 1
            continue

        dst_dir = out_fall if int(label) == 1 else out_normal
        dst_path = os.path.join(dst_dir, os.path.basename(path))

        # Avoid overwriting if already exported.
        if os.path.exists(dst_path):
            continue

        op(path, dst_path)
        copied += 1

    print("\nDone")
    print(f"Detected images in CSV: {len(df)}")
    print(f"Exported ({args.mode}): {copied}")
    print(f"Missing source files: {missing}")
    print(f"Output: {args.out_dir}")


if __name__ == "__main__":
    main()
