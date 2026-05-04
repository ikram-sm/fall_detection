import os
import argparse
import numpy as np

# Optional dependency (install if missing):
#   python -m pip install tensorflow
import tensorflow as tf

DEFAULT_DATASET_DIR = r"C:\Users\p\Pictures\data_ready_224"

IMAGE_SIZE = (224, 224)
BATCH_SIZE = 32
SEED = 42
EPOCHS = 10
VAL_SPLIT = 0.2  # taken from TRAIN split only


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train a simple CNN fall-vs-normal classifier")
    p.add_argument(
        "--dataset-dir",
        default=DEFAULT_DATASET_DIR,
        help="Folder containing train/val/test (from prepare_data.py). Example: C:\\Users\\p\\Pictures\\data_ready_224",
    )
    p.add_argument("--epochs", type=int, default=EPOCHS)
    p.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    return p.parse_args()


def make_datasets(train_dir: str, test_dir: str, *, batch_size: int):
    train_ds = tf.keras.utils.image_dataset_from_directory(
        train_dir,
        labels="inferred",
        label_mode="binary",
        image_size=IMAGE_SIZE,
        batch_size=batch_size,
        shuffle=True,
        seed=SEED,
        validation_split=VAL_SPLIT,
        subset="training",
    )
    val_ds = tf.keras.utils.image_dataset_from_directory(
        train_dir,
        labels="inferred",
        label_mode="binary",
        image_size=IMAGE_SIZE,
        batch_size=batch_size,
        shuffle=True,
        seed=SEED,
        validation_split=VAL_SPLIT,
        subset="validation",
    )
    test_ds = tf.keras.utils.image_dataset_from_directory(
        test_dir,
        labels="inferred",
        label_mode="binary",
        image_size=IMAGE_SIZE,
        batch_size=batch_size,
        shuffle=False,
    )

    class_names = train_ds.class_names
    if set(class_names) != {"fall", "normal"}:
        raise ValueError(f"Expected classes {{'fall','normal'}}, got: {class_names}")

    autotune = tf.data.AUTOTUNE
    train_ds = train_ds.cache().prefetch(autotune)
    val_ds = val_ds.cache().prefetch(autotune)
    test_ds = test_ds.cache().prefetch(autotune)
    return train_ds, val_ds, test_ds, class_names


def compute_class_weight_from_folders(train_dir: str, class_names: list[str]) -> dict[int, float] | None:
    # For label_mode='binary', labels follow class_names order.
    # We compute weights based on the number of training images per class folder.
    counts: dict[str, int] = {}
    total = 0
    for cls in class_names:
        cls_dir = os.path.join(train_dir, cls)
        if not os.path.isdir(cls_dir):
            continue
        n = sum(
            1
            for root, _, files in os.walk(cls_dir)
            for f in files
            if os.path.splitext(f)[1].lower() in (".jpg", ".jpeg", ".png", ".bmp", ".webp")
        )
        counts[cls] = int(n)
        total += int(n)

    if total == 0 or any(counts.get(cls, 0) == 0 for cls in class_names):
        return None

    weights: dict[int, float] = {}
    for idx, cls in enumerate(class_names):
        weights[idx] = float(total) / (2.0 * float(counts[cls]))
    print(f"Train folder counts: {counts} => class_weight(label_index): {weights}")
    return weights


def build_model():
    inputs = tf.keras.Input(shape=(*IMAGE_SIZE, 3))

    x = tf.keras.layers.Rescaling(1.0 / 255)(inputs)
    x = tf.keras.layers.RandomFlip("horizontal")(x)
    x = tf.keras.layers.RandomRotation(0.05)(x)
    x = tf.keras.layers.RandomZoom(0.1)(x)

    x = tf.keras.layers.Conv2D(32, 3, padding="same", activation="relu")(x)
    x = tf.keras.layers.MaxPooling2D()(x)
    x = tf.keras.layers.Conv2D(64, 3, padding="same", activation="relu")(x)
    x = tf.keras.layers.MaxPooling2D()(x)
    x = tf.keras.layers.Conv2D(128, 3, padding="same", activation="relu")(x)
    x = tf.keras.layers.MaxPooling2D()(x)

    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(0.3)(x)
    outputs = tf.keras.layers.Dense(1, activation="sigmoid")(x)

    model = tf.keras.Model(inputs, outputs)
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
        loss="binary_crossentropy",
        metrics=["accuracy", tf.keras.metrics.AUC(name="auc")],
    )
    return model


def confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray):
    # y_true/y_pred are 0/1
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    return tn, fp, fn, tp


def main():
    args = parse_args()

    dataset_dir = str(args.dataset_dir)
    train_dir = os.path.join(dataset_dir, "train")
    test_dir = os.path.join(dataset_dir, "test")

    if not os.path.isdir(train_dir):
        raise FileNotFoundError(
            f"Train folder not found: {train_dir}. "
            "Run prepare_data.py to generate train/val/test, or pass --dataset-dir."
        )
    if not os.path.isdir(test_dir):
        raise FileNotFoundError(
            f"Test folder not found: {test_dir}. "
            "Run prepare_data.py to generate train/val/test, or pass --dataset-dir."
        )

    train_ds, val_ds, test_ds, class_names = make_datasets(train_dir, test_dir, batch_size=int(args.batch_size))
    # For label_mode='binary': labels are floats 0.0/1.0 in the order of class_names.
    # With classes ['fall','normal'], label 0 => fall, label 1 => normal.
    print(f"Classes: {class_names} (0={class_names[0]}, 1={class_names[1]})")

    class_weight = compute_class_weight_from_folders(train_dir, class_names)

    model = build_model()
    callbacks = [
        tf.keras.callbacks.EarlyStopping(monitor="val_auc", patience=3, mode="max", restore_best_weights=True),
        tf.keras.callbacks.ModelCheckpoint("best_model.keras", monitor="val_auc", mode="max", save_best_only=True),
    ]

    model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=int(args.epochs),
        callbacks=callbacks,
        class_weight=class_weight,
    )

    print("\nTest evaluation:")
    model.evaluate(test_ds, verbose=2)

    # Predictions + confusion matrix
    y_true = np.concatenate([y.numpy().astype(np.int32) for _, y in test_ds], axis=0)
    y_prob = model.predict(test_ds, verbose=0).reshape(-1)
    y_pred = (y_prob >= 0.5).astype(np.int32)

    tn, fp, fn, tp = confusion_matrix(y_true, y_pred)
    print("\nConfusion matrix (labels: 0=fall, 1=normal)")
    print(f"TN={tn}  FP={fp}")
    print(f"FN={fn}  TP={tp}")

    model.save("final_model.keras")
    print("\nSaved: best_model.keras (checkpoint), final_model.keras (last)")


if __name__ == "__main__":
    main()
