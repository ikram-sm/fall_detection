import argparse
import os
import re
from dataclasses import dataclass
from typing import Optional

import numpy as np
import pandas as pd


_FRAME_RE = re.compile(r"(\d+)(?=\.[a-zA-Z0-9]+$)")


def parse_frame_index(filename: str) -> Optional[int]:
    m = _FRAME_RE.search(str(filename))
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


def infer_joint_count(df: pd.DataFrame) -> int:
    # expects columns like kp0_x ... kp32_v
    idxs = set()
    for c in df.columns:
        if not c.startswith("kp"):
            continue
        m = re.match(r"kp(\d+)_", c)
        if m:
            idxs.add(int(m.group(1)))
    if not idxs:
        raise ValueError("No keypoint columns found (expected kp0_x, kp0_y, ...)")
    return max(idxs) + 1


def build_feature_tensor(df: pd.DataFrame, *, n_joints: int, channels: tuple[str, ...]) -> np.ndarray:
    # Output per-frame array: (N_frames, V, C)
    cols = []
    for j in range(n_joints):
        for ch in channels:
            col = f"kp{j}_{ch}"
            if col not in df.columns:
                raise ValueError(f"Missing column: {col}")
            cols.append(col)

    feats = df[cols].to_numpy(dtype=np.float32)
    feats = feats.reshape(len(df), n_joints, len(channels))
    return feats


@dataclass(frozen=True)
class SequenceBuildConfig:
    seq_len: int
    stride: int
    require_consistent_labels: bool
    label_by: str  # 'last' | 'majority'


def build_windows_for_video(
    video_df: pd.DataFrame,
    *,
    n_joints: int,
    channels: tuple[str, ...],
    cfg: SequenceBuildConfig,
) -> tuple[np.ndarray, np.ndarray]:
    video_df = video_df.sort_values(["frame_idx", "filename"], kind="mergesort")

    feats = build_feature_tensor(video_df, n_joints=n_joints, channels=channels)  # (T,V,C)
    labels = video_df["label"].to_numpy(dtype=np.int64)

    n = len(video_df)
    if n < cfg.seq_len:
        return np.empty((0, cfg.seq_len, n_joints, len(channels)), dtype=np.float32), np.empty((0,), dtype=np.int64)

    xs: list[np.ndarray] = []
    ys: list[int] = []

    for start in range(0, n - cfg.seq_len + 1, cfg.stride):
        end = start + cfg.seq_len
        win_x = feats[start:end]
        win_y = labels[start:end]

        if cfg.require_consistent_labels and (win_y.min() != win_y.max()):
            continue

        if cfg.label_by == "majority":
            vals, cnts = np.unique(win_y, return_counts=True)
            y = int(vals[int(np.argmax(cnts))])
        else:
            y = int(win_y[-1])

        xs.append(win_x)
        ys.append(y)

    if not xs:
        return np.empty((0, cfg.seq_len, n_joints, len(channels)), dtype=np.float32), np.empty((0,), dtype=np.int64)

    return np.stack(xs, axis=0), np.asarray(ys, dtype=np.int64)


def split_videos_stratified(
    df: pd.DataFrame,
    *,
    test_ratio: float,
    seed: int,
    video_label_mode: str,
) -> set[str]:
    rng = np.random.default_rng(int(seed))

    def video_label(vid_df: pd.DataFrame) -> int:
        y = vid_df["label"].to_numpy(dtype=np.int64)
        if y.size == 0:
            return 0
        if video_label_mode == "majority":
            vals, cnts = np.unique(y, return_counts=True)
            return int(vals[int(np.argmax(cnts))])
        return int(y.max())  # 'max'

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
    if n_total == 0:
        return set()

    n_test = int(round(n_total * float(test_ratio)))
    n_test = max(1, n_test) if n_total >= 2 else n_total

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

    while n_test_fall + n_test_normal > n_test and n_test_normal > 0:
        n_test_normal -= 1
    while n_test_fall + n_test_normal > n_test and n_test_fall > 0:
        n_test_fall -= 1
    while n_test_fall + n_test_normal < n_test and n_test_normal < len(normal_videos):
        n_test_normal += 1
    while n_test_fall + n_test_normal < n_test and n_test_fall < len(fall_videos):
        n_test_fall += 1

    return set(fall_videos[:n_test_fall] + normal_videos[:n_test_normal])


def main() -> None:
    p = argparse.ArgumentParser(description="Prepare (T,V,C) pose windows for ST-GCN training")
    p.add_argument(
        "--keypoints-csv",
        default=r"C:\Users\p\Pictures\data_organised_images_224\keypoints.csv",
        help="CSV produced by extract_keypoints_to_csv.py",
    )
    p.add_argument(
        "--out-npz",
        default=r"C:\Users\p\Pictures\data_organised_images_224\gcn_sequences.npz",
        help="Output npz containing X_train, y_train, X_test, y_test",
    )
    p.add_argument("--seq-len", type=int, default=30)
    p.add_argument("--stride", type=int, default=5)
    p.add_argument("--label-by", choices=["last", "majority"], default="last")
    p.add_argument("--require-consistent-labels", action="store_true")
    p.add_argument("--test-ratio", type=float, default=0.30)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--video-label-mode", choices=["max", "majority"], default="max")
    p.add_argument(
        "--channels",
        default="x,y,z,v",
        help="Keypoint channels to use, comma-separated. Default: x,y,z,v",
    )
    args = p.parse_args()

    df = pd.read_csv(args.keypoints_csv)
    needed = {"filename", "video_id", "label"}
    missing = needed - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing columns: {sorted(missing)}")

    df["frame_idx"] = df["filename"].astype(str).map(parse_frame_index)
    df["frame_idx"] = df["frame_idx"].fillna(-1).astype(int)

    channels = tuple([c.strip() for c in str(args.channels).split(",") if c.strip()])
    n_joints = infer_joint_count(df)

    test_videos = split_videos_stratified(df, test_ratio=float(args.test_ratio), seed=int(args.seed), video_label_mode=str(args.video_label_mode))

    cfg = SequenceBuildConfig(
        seq_len=int(args.seq_len),
        stride=int(args.stride),
        require_consistent_labels=bool(args.require_consistent_labels),
        label_by=str(args.label_by),
    )

    X_train_list: list[np.ndarray] = []
    y_train_list: list[np.ndarray] = []
    X_test_list: list[np.ndarray] = []
    y_test_list: list[np.ndarray] = []

    for vid, vid_df in df.groupby("video_id", sort=False):
        if pd.isna(vid):
            continue
        Xv, yv = build_windows_for_video(vid_df, n_joints=n_joints, channels=channels, cfg=cfg)
        if len(yv) == 0:
            continue
        if str(vid) in test_videos:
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

    X_train = np.concatenate(X_train_list, axis=0).astype(np.float32)  # (N,T,V,C)
    y_train = np.concatenate(y_train_list, axis=0).astype(np.int32)
    X_test = np.concatenate(X_test_list, axis=0).astype(np.float32)
    y_test = np.concatenate(y_test_list, axis=0).astype(np.int32)

    # Normalize per channel using training data (across all frames and joints)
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
        mu=mu,
        sigma=sigma,
        seq_len=np.asarray([cfg.seq_len], dtype=np.int32),
        n_joints=np.asarray([n_joints], dtype=np.int32),
        channels=np.asarray(channels),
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
