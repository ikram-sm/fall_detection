import argparse
import collections
import time

import cv2
import mediapipe as mp
import numpy as np


def extract_pose_features(result, *, include_visibility: bool) -> np.ndarray:
    if not result.pose_landmarks:
        return np.zeros((33 * (4 if include_visibility else 3),), dtype=np.float32)

    feats = []
    for lm in result.pose_landmarks.landmark:
        if include_visibility:
            feats.extend([lm.x, lm.y, lm.z, lm.visibility])
        else:
            feats.extend([lm.x, lm.y, lm.z])
    return np.asarray(feats, dtype=np.float32)


def pose_detected(result) -> bool:
    return bool(getattr(result, "pose_landmarks", None))


def main() -> None:
    parser = argparse.ArgumentParser(description="Real-time fall demo: MediaPipe Pose -> LSTM")
    parser.add_argument(
        "--model",
        default=r"C:\Users\p\Pictures\data_organised_images_224\lstm_fall_model.keras",
        help="Trained Keras model (.keras)",
    )
    parser.add_argument("--seq-len", type=int, default=30)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--include-visibility", action="store_true")
    parser.add_argument("--camera", type=int, default=0)
    args = parser.parse_args()

    import tensorflow as tf

    model = tf.keras.models.load_model(args.model)

    mp_pose = mp.solutions.pose
    pose = mp_pose.Pose(static_image_mode=False, model_complexity=1, min_detection_confidence=0.5, min_tracking_confidence=0.5)

    cap = cv2.VideoCapture(int(args.camera))
    if not cap.isOpened():
        raise RuntimeError("Could not open camera")

    buf = collections.deque(maxlen=int(args.seq_len))

    last_time = time.time()
    fps = 0.0

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose.process(rgb)
            person_ok = pose_detected(result)
            feats = extract_pose_features(result, include_visibility=bool(args.include_visibility))
            buf.append(feats)

            prob = None
            if len(buf) == buf.maxlen:
                x = np.stack(list(buf), axis=0).astype(np.float32)  # (T, F)
                x = x[None, :, :]  # (1, T, F)
                prob = float(model.predict(x, verbose=0).reshape(-1)[0])

            now = time.time()
            dt = now - last_time
            if dt > 0:
                fps = 0.9 * fps + 0.1 * (1.0 / dt)
            last_time = now

            if not person_ok:
                label = "NO PERSON"
                text = f"{label}  fps={fps:.1f}"
            else:
                label = "WARMUP" if prob is None else ("FALL" if prob >= float(args.threshold) else "NORMAL")
                prefix = "DETECTED"
                text = f"{prefix} {label}  fps={fps:.1f}" if prob is None else f"{prefix} {label}  p={prob:.2f}  fps={fps:.1f}"

            cv2.putText(
                frame,
                text,
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (0, 0, 255) if label == "FALL" else ((0, 255, 0) if label != "NO PERSON" else (0, 255, 255)),
                2,
            )

            cv2.imshow("Fall Detection", frame)
            if cv2.waitKey(1) & 0xFF == 27:  # ESC
                break

    finally:
        cap.release()
        pose.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
