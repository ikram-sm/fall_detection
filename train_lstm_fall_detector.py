import argparse
import os

import numpy as np


def build_model(seq_len: int, n_features: int):
    import tensorflow as tf

    inputs = tf.keras.Input(shape=(seq_len, n_features))
    x = tf.keras.layers.Masking(mask_value=0.0)(inputs)
    x = tf.keras.layers.LSTM(128, return_sequences=True)(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    x = tf.keras.layers.LSTM(64)(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    outputs = tf.keras.layers.Dense(1, activation="sigmoid")(x)

    model = tf.keras.Model(inputs, outputs)
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
        loss="binary_crossentropy",
        metrics=["accuracy", tf.keras.metrics.AUC(name="auc"), tf.keras.metrics.Recall(name="recall"), tf.keras.metrics.Precision(name="precision")],
    )
    return model


def confusion(y_true: np.ndarray, y_pred: np.ndarray):
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    return tn, fp, fn, tp


def main() -> None:
    parser = argparse.ArgumentParser(description="Train an LSTM fall detector from pose_sequences.npz")
    parser.add_argument(
        "--data-npz",
        default=r"C:\Users\p\Pictures\data_organised_images_224\pose_sequences.npz",
        help="Produced by prepare_pose_sequences.py",
    )
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--out-model", default=r"C:\Users\p\Pictures\data_organised_images_224\lstm_fall_model.keras")
    parser.add_argument(
        "--use-class-weight",
        action="store_true",
        default=True,
        help="Use class_weight computed from y_train to reduce bias toward majority class.",
    )
    args = parser.parse_args()

    try:
        import tensorflow as tf  # noqa: F401
    except Exception as e:
        raise RuntimeError(
            "TensorFlow is not installed. Install it with: python -m pip install tensorflow\n"
            f"Original error: {e}"
        )

    data = np.load(args.data_npz, allow_pickle=True)
    X_train = data["X_train"].astype(np.float32)
    y_train = data["y_train"].astype(np.int32)
    X_test = data["X_test"].astype(np.float32)
    y_test = data["y_test"].astype(np.int32)

    # Class distribution and optional weighting
    unique, counts = np.unique(y_train, return_counts=True)
    train_counts = {int(k): int(v) for k, v in zip(unique, counts)}
    print(f"Train label counts: {train_counts} (0=normal, 1=fall)")

    class_weight = None
    if bool(args.use_class_weight):
        n0 = float(train_counts.get(0, 0))
        n1 = float(train_counts.get(1, 0))
        if n0 > 0 and n1 > 0:
            total = n0 + n1
            # Balanced weights: total/(2*count)
            class_weight = {0: total / (2.0 * n0), 1: total / (2.0 * n1)}
            print(f"Using class_weight: {class_weight}")
        else:
            print("Skipping class_weight (missing one class in y_train)")

    seq_len = int(X_train.shape[1])
    n_features = int(X_train.shape[2])

    model = build_model(seq_len, n_features)

    callbacks = [
        tf.keras.callbacks.EarlyStopping(monitor="val_auc", mode="max", patience=5, restore_best_weights=True),
        tf.keras.callbacks.ModelCheckpoint(args.out_model, monitor="val_auc", mode="max", save_best_only=True),
    ]

    model.fit(
        X_train,
        y_train,
        validation_split=0.2,
        epochs=int(args.epochs),
        batch_size=int(args.batch_size),
        callbacks=callbacks,
        class_weight=class_weight,
        verbose=2,
    )

    print("\nTest evaluation:")
    metrics = model.evaluate(X_test, y_test, verbose=2)
    print(dict(zip(model.metrics_names, metrics)))

    y_prob = model.predict(X_test, verbose=0).reshape(-1)
    y_pred = (y_prob >= 0.5).astype(np.int32)

    tn, fp, fn, tp = confusion(y_test, y_pred)
    print("\nConfusion matrix (0=normal, 1=fall)")
    print(f"TN={tn}  FP={fp}")
    print(f"FN={fn}  TP={tp}")

    # Save final model as well (checkpoint already saved best)
    out_final = os.path.splitext(args.out_model)[0] + "_final.keras"
    model.save(out_final)
    print(f"\nSaved best checkpoint: {args.out_model}")
    print(f"Saved final model: {out_final}")


if __name__ == "__main__":
    main()
