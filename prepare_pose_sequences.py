import argparse
import os
import re
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


_FRAME_RE = re.compile(r"(\d+)(?=\.[a-zA-Z0-9]+$)")


def infer_feature_columns(df: pd.DataFrame) -> list[str]:
    # kp0_x ... kp32_z / kp32_v
    kp_cols = [c for c in df.columns if c.startswith("kp")]
    if not kp_cols:
        raise ValueError("No keypoint columns found. Expected columns like kp0_x, kp0_y, ...")
    return kp_cols


def parse_frame_index(filename: str) -> Optional[int]:
    # e.g. adl-01-cam0-rgb_adl-01-cam0-rgb-001.png -> 1
    m = _FRAME_RE.search(filename)
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


@dataclass(frozen=True)
class SequenceBuildConfig:
    seq_len: int
    stride: int
    require_consistent_labels: bool


def build_windows_for_video(
    video_df: pd.DataFrame,
    *,
    feature_cols: list[str],
    cfg: SequenceBuildConfig,
) -> tuple[np.ndarray, np.ndarray]:
    video_df = video_df.sort_values(["frame_idx", "filename"], kind="mergesort")

    feats = video_df[feature_cols].to_numpy(dtype=np.float32)
    labels = video_df["label"].to_numpy(dtype=np.int64)

    n = len(video_df)
    if n < cfg.seq_len:
        return np.empty((0, cfg.seq_len, feats.shape[1]), dtype=np.float32), np.empty((0,), dtype=np.int64)

    xs: list[np.ndarray] = []
    ys: list[int] = []

    for start in range(0, n - cfg.seq_len + 1, cfg.stride):
        end = start + cfg.seq_len
        win_x = feats[start:end]
        win_y = labels[start:end]

        if cfg.require_consistent_labels and (win_y.min() != win_y.max()):
            continue

        # label the window by the last frame (good for fall-onset detection)
        xs.append(win_x)
        ys.append(int(win_y[-1]))

    if not xs:
        return np.empty((0, cfg.seq_len, feats.shape[1]), dtype=np.float32), np.empty((0,), dtype=np.int64)

    return np.stack(xs, axis=0), np.asarray(ys, dtype=np.int64)


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert keypoints.csv into LSTM-ready sequences and save to NPZ")
    parser.add_argument(
        "--keypoints-csv",
        default=r"C:\Users\p\Pictures\data_organised_images_224\keypoints.csv",
        help="CSV produced by extract_keypoints_to_csv.py",
    )
    parser.add_argument(
        "--out-npz",
        default=r"C:\Users\p\Pictures\data_organised_images_224\pose_sequences.npz",
        help="Output .npz file containing X_train, y_train, X_test, y_test",
    )
    parser.add_argument("--seq-len", type=int, default=30)
    parser.add_argument("--stride", type=int, default=5)
    parser.add_argument(
        "--require-consistent-labels",
        action="store_true",
        help="Only keep windows where all frames have the same label (reduces noisy transitions)",
    )
    parser.add_argument("--test-ratio", type=float, default=0.30)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--stratify-by-video-label",
        action="store_true",
        default=True,
        help="Stratify the train/test split by video-level label to reduce class imbalance in test set.",
    )
    parser.add_argument(
        "--video-label-mode",
        choices=["max", "majority"],
        default="max",
        help="How to derive a single label per video_id (used for stratification). 'max' means any fall frame => fall video.",
    )
    args = parser.parse_args()

    df = pd.read_csv(args.keypoints_csv)
    needed = {"filename", "video_id", "label"}
    missing = needed - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing columns: {sorted(missing)}")

    # frame index for correct chronological ordering
    df["frame_idx"] = df["filename"].astype(str).map(parse_frame_index)
    df["frame_idx"] = df["frame_idx"].fillna(-1).astype(int)

    feature_cols = infer_feature_columns(df)

    # split by video_id to avoid leakage
    rng = np.random.default_rng(int(args.seed))

    video_ids = df["video_id"].dropna().unique().tolist()
    video_ids = sorted(video_ids)

    def video_label(vid_df: pd.DataFrame) -> int:
        y = vid_df["label"].to_numpy(dtype=np.int64)
        if y.size == 0:
            return 0
        if args.video_label_mode == "max":
            return int(y.max())
        # majority
        vals, cnts = np.unique(y, return_counts=True)
        return int(vals[int(np.argmax(cnts))])

    if bool(args.stratify_by_video_label):
        # Build (video_id -> label) table
        vid_to_label: dict[str, int] = {}
        for vid, vid_df in df.groupby("video_id", sort=False):
            if pd.isna(vid):
                continue
            vid_to_label[str(vid)] = int(video_label(vid_df))

        fall_videos = [vid for vid, lab in vid_to_label.items() if lab == 1]
        normal_videos = [vid for vid, lab in vid_to_label.items() if lab == 0]
        rng.shuffle(fall_videos)
        rng.shuffle(normal_videos)

        n_total = len(fall_videos) + len(normal_videos)
        n_test = int(round(n_total * float(args.test_ratio)))
        n_test = max(1, n_test) if n_total >= 2 else n_total

        # allocate test count proportionally (ensure >=1 from each group if possible)
        n_test_fall = int(round(n_test * (len(fall_videos) / max(1, n_total))))
        n_test_normal = n_test - n_test_fall

        if len(fall_videos) > 0:
            n_test_fall = max(1, n_test_fall) if n_test >= 2 else min(1, len(fall_videos))
            n_test_fall = min(n_test_fall, len(fall_videos))
        else:
            n_test_fall = 0

        if len(normal_videos) > 0:
            n_test_normal = max(1, n_test_normal) if n_test >= 2 else min(1, len(normal_videos))
            n_test_normal = min(n_test_normal, len(normal_videos))
        else:
            n_test_normal = 0

        # adjust to match n_test exactly
        while n_test_fall + n_test_normal > n_test and n_test_normal > 0:
            n_test_normal -= 1
        while n_test_fall + n_test_normal > n_test and n_test_fall > 0:
            n_test_fall -= 1
        while n_test_fall + n_test_normal < n_test and n_test_normal < len(normal_videos):
            n_test_normal += 1
        while n_test_fall + n_test_normal < n_test and n_test_fall < len(fall_videos):
            n_test_fall += 1

        test_videos = set(fall_videos[:n_test_fall] + normal_videos[:n_test_normal])
    else:
        video_ids = sorted(df["video_id"].dropna().unique().tolist())
        rng.shuffle(video_ids)
        n_test = int(round(len(video_ids) * float(args.test_ratio)))
        n_test = max(1, n_test) if len(video_ids) >= 2 else len(video_ids)
        test_videos = set(video_ids[:n_test])

    cfg = SequenceBuildConfig(
        seq_len=int(args.seq_len),
        stride=int(args.stride),
        require_consistent_labels=bool(args.require_consistent_labels),
    )

    X_train_list: list[np.ndarray] = []
    y_train_list: list[np.ndarray] = []
    X_test_list: list[np.ndarray] = []
    y_test_list: list[np.ndarray] = []

    for vid, vid_df in df.groupby("video_id", sort=False):
        if pd.isna(vid):
            continue
        Xv, yv = build_windows_for_video(vid_df, feature_cols=feature_cols, cfg=cfg)
        if len(yv) == 0:
            continue
        if vid in test_videos:
            X_test_list.append(Xv)
            y_test_list.append(yv)
        else:
            X_train_list.append(Xv)
            y_train_list.append(yv)

    if not X_train_list or not X_test_list:
        raise RuntimeError(
            "Not enough sequences were built for train/test. "
            "Try smaller --seq-len, smaller --stride, or disable --require-consistent-labels."
        )

    X_train = np.concatenate(X_train_list, axis=0)
    y_train = np.concatenate(y_train_list, axis=0)
    X_test = np.concatenate(X_test_list, axis=0)
    y_test = np.concatenate(y_test_list, axis=0)

    # simple normalization: per-feature z-score from training set
    mu = X_train.reshape(-1, X_train.shape[-1]).mean(axis=0)
    sigma = X_train.reshape(-1, X_train.shape[-1]).std(axis=0)
    sigma = np.where(sigma == 0, 1.0, sigma)

    X_train = (X_train - mu) / sigma
    X_test = (X_test - mu) / sigma

    os.makedirs(os.path.dirname(args.out_npz), exist_ok=True)
    np.savez_compressed(
        args.out_npz,
        X_train=X_train,
        y_train=y_train,
        X_test=X_test,
        y_test=y_test,
        feature_cols=np.asarray(feature_cols),
        mu=mu,
        sigma=sigma,
        seq_len=np.asarray([cfg.seq_len], dtype=np.int32),
    )

    def counts(y: np.ndarray) -> dict[int, int]:
        u, c = np.unique(y, return_counts=True)
        return {int(k): int(v) for k, v in zip(u, c)}

    print("Done")
    print(f"Wrote: {args.out_npz}")
    print(f"X_train: {X_train.shape} y_train: {y_train.shape} counts: {counts(y_train)}")
    print(f"X_test : {X_test.shape} y_test : {y_test.shape} counts: {counts(y_test)}")
    print("Label mapping: 0=normal, 1=fall")


if __name__ == "__main__":
    main()
