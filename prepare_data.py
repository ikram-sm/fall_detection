import json
import math
import os
import random
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageEnhance


@dataclass(frozen=True)
class Config:
    # Entrée: dataset déjà trié et redimensionné (224x224) par votre script `traitem`
    input_root: Path = Path(r"C:\Users\p\Pictures\data_organised_images_224")

    # Sortie: dataset prêt pour entraînement (split + équilibrage)
    output_root: Path = Path(r"C:\Users\p\Pictures\data_ready_224")

    # Splits (doivent sommer à 1.0)
    train_ratio: float = 0.80
    val_ratio: float = 0.10
    test_ratio: float = 0.10

    # Reproductibilité
    seed: int = 42

    # Équilibrage: augmenter uniquement la classe minoritaire du TRAIN
    balance_train_by_augmentation: bool = True

    # Augmentations légères (conservatrices)
    max_rotation_deg: float = 10.0
    zoom_min: float = 0.80  # crop 80%..100% puis resize
    zoom_max: float = 1.00
    brightness_min: float = 0.85
    brightness_max: float = 1.15
    contrast_min: float = 0.85
    contrast_max: float = 1.15
    hflip_prob: float = 0.50

    # Stats (optionnel): calcule moyenne/écart-type sur un échantillon du TRAIN
    compute_stats: bool = False
    max_stats_images: int = 1500

    # Extensions acceptées
    exts: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


CLASSES = ("fall", "normal")


def _list_images(class_dir: Path, exts: tuple[str, ...]) -> list[Path]:
    paths: list[Path] = []
    for p in class_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts:
            paths.append(p)
    paths.sort()
    return paths


def _safe_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def _copy_image(src: Path, dst: Path) -> None:
    _safe_mkdir(dst.parent)
    shutil.copy2(src, dst)


def _random_zoom_crop(img: Image.Image, rng: random.Random, zoom_min: float, zoom_max: float) -> Image.Image:
    w, h = img.size
    scale = rng.uniform(zoom_min, zoom_max)
    crop_w = max(1, int(w * scale))
    crop_h = max(1, int(h * scale))
    left = rng.randint(0, w - crop_w) if w > crop_w else 0
    top = rng.randint(0, h - crop_h) if h > crop_h else 0
    cropped = img.crop((left, top, left + crop_w, top + crop_h))
    return cropped.resize((w, h), resample=Image.Resampling.BILINEAR)


def augment_image(img: Image.Image, cfg: Config, rng: random.Random) -> Image.Image:
    # Toujours en RGB
    if img.mode != "RGB":
        img = img.convert("RGB")

    # Flip horizontal
    if rng.random() < cfg.hflip_prob:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # Rotation légère
    angle = rng.uniform(-cfg.max_rotation_deg, cfg.max_rotation_deg)
    img = img.rotate(angle, resample=Image.Resampling.BILINEAR, expand=False)

    # Zoom (crop+resize)
    img = _random_zoom_crop(img, rng=rng, zoom_min=cfg.zoom_min, zoom_max=cfg.zoom_max)

    # Luminosité / contraste
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(cfg.brightness_min, cfg.brightness_max))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(cfg.contrast_min, cfg.contrast_max))
    return img


def _split_counts(n: int, train_ratio: float, val_ratio: float, test_ratio: float) -> tuple[int, int, int]:
    train_n = int(round(n * train_ratio))
    val_n = int(round(n * val_ratio))
    test_n = n - train_n - val_n
    # Ajustement si arrondis négatifs
    if test_n < 0:
        test_n = max(0, test_n)
        # Réduire val puis train si besoin
        while train_n + val_n + test_n > n and val_n > 0:
            val_n -= 1
        while train_n + val_n + test_n > n and train_n > 0:
            train_n -= 1
        test_n = n - train_n - val_n
    return train_n, val_n, test_n


def _rel_dst_name(src: Path) -> str:
    # Pour éviter collisions, on garde le nom de fichier tel quel.
    # Dans votre dataset, vos fichiers ont déjà un prefix de dossier, donc c'est unique.
    return src.name


def prepare_splits(cfg: Config) -> dict:
    if not cfg.input_root.exists():
        raise FileNotFoundError(f"Input root introuvable: {cfg.input_root}")

    if not math.isclose(cfg.train_ratio + cfg.val_ratio + cfg.test_ratio, 1.0, rel_tol=1e-6, abs_tol=1e-6):
        raise ValueError("train_ratio + val_ratio + test_ratio doit faire 1.0")

    rng = random.Random(cfg.seed)

    # Créer l'arborescence
    for split in ("train", "val", "test"):
        for cls in CLASSES:
            _safe_mkdir(cfg.output_root / split / cls)

    info: dict = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "input_root": str(cfg.input_root),
        "output_root": str(cfg.output_root),
        "ratios": {"train": cfg.train_ratio, "val": cfg.val_ratio, "test": cfg.test_ratio},
        "seed": cfg.seed,
        "counts": {"train": {}, "val": {}, "test": {}},
        "balanced_train": False,
    }

    # Split par classe
    for cls in CLASSES:
        src_class_dir = cfg.input_root / cls
        if not src_class_dir.exists():
            raise FileNotFoundError(f"Classe introuvable: {src_class_dir}")

        images = _list_images(src_class_dir, cfg.exts)
        rng.shuffle(images)

        train_n, val_n, test_n = _split_counts(len(images), cfg.train_ratio, cfg.val_ratio, cfg.test_ratio)

        train_imgs = images[:train_n]
        val_imgs = images[train_n:train_n + val_n]
        test_imgs = images[train_n + val_n:train_n + val_n + test_n]

        for split_name, split_imgs in (("train", train_imgs), ("val", val_imgs), ("test", test_imgs)):
            dst_dir = cfg.output_root / split_name / cls
            for src in split_imgs:
                dst = dst_dir / _rel_dst_name(src)
                _copy_image(src, dst)

        info["counts"]["train"][cls] = len(train_imgs)
        info["counts"]["val"][cls] = len(val_imgs)
        info["counts"]["test"][cls] = len(test_imgs)

    return info


def balance_train(cfg: Config, info: dict) -> None:
    if not cfg.balance_train_by_augmentation:
        return

    train_fall = int(info["counts"]["train"]["fall"])
    train_normal = int(info["counts"]["train"]["normal"])

    if train_fall == train_normal:
        info["balanced_train"] = True
        return

    minority = "fall" if train_fall < train_normal else "normal"
    majority_count = max(train_fall, train_normal)
    minority_dir = cfg.output_root / "train" / minority

    src_images = _list_images(minority_dir, cfg.exts)
    if not src_images:
        raise RuntimeError(f"Aucune image dans la classe minoritaire du train: {minority_dir}")

    rng = random.Random(cfg.seed + 1337)

    current_count = len(src_images)
    to_generate = majority_count - current_count
    if to_generate <= 0:
        info["balanced_train"] = True
        return

    print(f"⚖️  Équilibrage TRAIN: classe minoritaire='{minority}' +{to_generate} images (augmentations légères)")

    for i in range(to_generate):
        base = rng.choice(src_images)
        with Image.open(base) as im:
            aug = augment_image(im, cfg=cfg, rng=rng)

        out_name = f"{base.stem}_aug{i:06d}.jpg"
        out_path = minority_dir / out_name
        aug.save(out_path, format="JPEG", quality=92, optimize=True)

    # Mettre à jour les comptes
    info["counts"]["train"][minority] = majority_count
    info["balanced_train"] = True


def compute_train_stats(cfg: Config, info: dict) -> None:
    if not cfg.compute_stats:
        return

    train_paths: list[Path] = []
    for cls in CLASSES:
        train_paths.extend(_list_images(cfg.output_root / "train" / cls, cfg.exts))

    if not train_paths:
        return

    rng = random.Random(cfg.seed + 999)
    rng.shuffle(train_paths)
    train_paths = train_paths[: cfg.max_stats_images]

    # Calcul simple (et plus rapide) via numpy si dispo
    try:
        import numpy as np  # type: ignore
    except Exception:
        info["normalization"] = {
            "recommended": "rescale_0_1",
            "rescale": 0.00392156862745098,
            "note": "numpy non disponible: stats mean/std non calculées",
        }
        return

    sums = np.zeros((3,), dtype=np.float64)
    sq_sums = np.zeros((3,), dtype=np.float64)
    n_pixels = 0

    for p in train_paths:
        with Image.open(p) as im:
            arr = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0  # (H,W,3)
        sums += arr.reshape(-1, 3).sum(axis=0)
        sq_sums += (arr.reshape(-1, 3) ** 2).sum(axis=0)
        n_pixels += arr.shape[0] * arr.shape[1]

    mean = (sums / max(1, n_pixels)).tolist()
    var = (sq_sums / max(1, n_pixels) - (sums / max(1, n_pixels)) ** 2)
    std = np.sqrt(np.maximum(var, 0.0)).tolist()

    info["normalization"] = {
        "recommended": "rescale_0_1",
        "rescale": 0.00392156862745098,  # 1/255
        "train_mean_rgb": mean,
        "train_std_rgb": std,
        "stats_images_used": len(train_paths),
    }


def main() -> None:
    cfg = Config()

    print("📦 Préparation dataset: split train/val/test + équilibrage par augmentation")
    print(f"- Input : {cfg.input_root}")
    print(f"- Output: {cfg.output_root}")

    # Nettoyage sortie pour repartir propre (optionnel, ici on repart propre à chaque fois)
    if cfg.output_root.exists():
        shutil.rmtree(cfg.output_root)

    info = prepare_splits(cfg)
    balance_train(cfg, info)
    compute_train_stats(cfg, info)

    _safe_mkdir(cfg.output_root)
    with open(cfg.output_root / "dataset_info.json", "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)

    print("\n✅ Terminé")
    print(f"- Train fall/normal: {info['counts']['train']['fall']} / {info['counts']['train']['normal']}")
    print(f"- Val   fall/normal: {info['counts']['val']['fall']} / {info['counts']['val']['normal']}")
    print(f"- Test  fall/normal: {info['counts']['test']['fall']} / {info['counts']['test']['normal']}")
    print(f"\n📄 Détails: {cfg.output_root / 'dataset_info.json'}")


if __name__ == "__main__":
    main()
