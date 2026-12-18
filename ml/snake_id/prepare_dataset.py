"""Dataset cleaning, deduplication, license logging, and observation-level splitting for SnakeSense Phase 2.

Supports:
1. SnakeCLEF metadata filtered to Indian species (scientific_name in INDIAN_SNAKE_CATALOG)
2. Indian Snakes Dataset (Zenodo)
3. Optional Roboflow export manifests
4. Clearly labelled synthetic fixture generation for CI/end-to-end pipeline verification
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from ml.snake_id.species_catalog import INDIAN_SNAKE_CATALOG, SCIENTIFIC_TO_ID, SPECIES_BY_ID


@dataclass
class CleanedSample:
    sample_id: str
    observation_id: str
    species_id: str
    venom_label: int  # 1 = venomous, 0 = non_venomous
    image_path: str
    source_dataset: str
    license: str
    sha256: str
    dhash: str
    split: str = "unassigned"


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_dhash(path: Path, hash_size: int = 8) -> str:
    """Compute perceptual difference hash (dHash) to catch near-duplicate photos across splits."""
    with Image.open(path) as img:
        gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        pixels = list(gray.getdata())
    bits: list[str] = []
    for row in range(hash_size):
        offset = row * (hash_size + 1)
        for col in range(hash_size):
            bits.append("1" if pixels[offset + col] > pixels[offset + col + 1] else "0")
    return f"{int(''.join(bits), 2):016x}"


def _hamming_hex(h1: str, h2: str) -> int:
    return bin(int(h1, 16) ^ int(h2, 16)).count("1")


def normalize_species(raw_species: str) -> str | None:
    cleaned = raw_species.strip().lower().replace("_", " ")
    if cleaned.replace(" ", "_") in SPECIES_BY_ID:
        return cleaned.replace(" ", "_")
    return SCIENTIFIC_TO_ID.get(cleaned)


def clean_and_split_manifest(
    raw_records: list[dict],
    output_dir: Path,
    val_size: float = 0.15,
    test_size: float = 0.15,
    near_dup_hamming: int = 4,
    seed: int = 42,
) -> dict:
    """
    Validate images, deduplicate exact + perceptual near-duplicates, log licenses,
    and create observation-level train/val/test splits to prevent data leakage.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    seen_sha: set[str] = set()
    seen_dhashes: list[str] = []
    cleaned: list[CleanedSample] = []
    rejected: list[dict] = []

    for idx, rec in enumerate(raw_records):
        species_id = normalize_species(str(rec.get("species", "")))
        if not species_id:
            rejected.append({"row": idx, "reason": "non_indian_or_unknown_species"})
            continue

        img_path = Path(str(rec.get("image_path", "")))
        if not img_path.exists():
            rejected.append({"row": idx, "reason": "missing_image_file"})
            continue

        try:
            with Image.open(img_path) as im:
                im.verify()
        except Exception:
            rejected.append({"row": idx, "reason": "corrupt_image"})
            continue

        sha = compute_sha256(img_path)
        if sha in seen_sha:
            rejected.append({"row": idx, "reason": "exact_duplicate_sha256"})
            continue

        dhash = compute_dhash(img_path)
        if any(_hamming_hex(dhash, prev) <= near_dup_hamming for prev in seen_dhashes):
            rejected.append({"row": idx, "reason": "near_duplicate_dhash"})
            continue

        seen_sha.add(sha)
        seen_dhashes.append(dhash)

        obs_id = str(rec.get("observation_id") or f"obs_{sha[:12]}")
        meta = SPECIES_BY_ID[species_id]
        cleaned.append(
            CleanedSample(
                sample_id=f"smp_{idx:06d}",
                observation_id=obs_id,
                species_id=species_id,
                venom_label=1 if meta.venom_status == "venomous" else 0,
                image_path=str(img_path.resolve()),
                source_dataset=str(rec.get("source_dataset", "unknown")),
                license=str(rec.get("license", "unspecified")),
                sha256=sha,
                dhash=dhash,
            )
        )

    if len(cleaned) >= 3:
        # Stratified-by-species observation-level split so every species is represented in train/val/test
        # while strictly keeping all images of an observation_id in the exact same split.
        by_species_obs: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
        for idx, sample in enumerate(cleaned):
            by_species_obs[sample.species_id][sample.observation_id].append(idx)

        rng = random.Random(seed)
        for _sp_id, obs_map in sorted(by_species_obs.items()):
            obs_ids = sorted(obs_map.keys())
            rng.shuffle(obs_ids)
            n_obs = len(obs_ids)
            if n_obs >= 3:
                n_test = max(1, round(n_obs * test_size))
                n_val = max(1, round(n_obs * val_size))
                if n_test + n_val >= n_obs:
                    n_test = 1
                    n_val = 1
                test_obs = set(obs_ids[:n_test])
                val_obs = set(obs_ids[n_test : n_test + n_val])
                for oid, idxs in obs_map.items():
                    split_name = "test" if oid in test_obs else ("val" if oid in val_obs else "train")
                    for i in idxs:
                        cleaned[i].split = split_name
            elif n_obs == 2:
                for i in obs_map[obs_ids[0]]:
                    cleaned[i].split = "train"
                for i in obs_map[obs_ids[1]]:
                    cleaned[i].split = "test"
            else:
                for i in obs_map[obs_ids[0]]:
                    cleaned[i].split = "train"
    else:
        for s in cleaned:
            s.split = "train"

    # Write cleaned CSV manifest
    manifest_csv = output_dir / "cleaned_manifest.csv"
    with manifest_csv.open("w", newline="", encoding="utf-8") as fh:
        fieldnames = list(asdict(cleaned[0]).keys()) if cleaned else [
            "sample_id", "observation_id", "species_id", "venom_label",
            "image_path", "source_dataset", "license", "sha256", "dhash", "split",
        ]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for s in cleaned:
            writer.writerow(asdict(s))

    # License summary manifest
    license_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for s in cleaned:
        license_counts[s.source_dataset][s.license] += 1

    license_report = {
        "total_input_records": len(raw_records),
        "total_cleaned_samples": len(cleaned),
        "rejected_count": len(rejected),
        "rejected_breakdown": dict(
            sorted(
                ((r, sum(1 for x in rejected if x["reason"] == r)) for r in {x["reason"] for x in rejected}),
                key=lambda kv: -kv[1],
            )
        ),
        "splits": {
            sp: sum(1 for s in cleaned if s.split == sp) for sp in ("train", "val", "test")
        },
        "licenses_by_source": {k: dict(v) for k, v in license_counts.items()},
    }
    (output_dir / "license_manifest.json").write_text(
        json.dumps(license_report, indent=2), encoding="utf-8"
    )
    return license_report


def generate_synthetic_snake_dataset(output_dir: Path, samples_per_species: int = 8, seed: int = 42) -> Path:
    """
    Generate a clearly labelled SYNTHETIC dataset of visual patterns for Indian snake classes
    so the Phase 2 cleaning, observation-grouped splitting, training, calibration, and ONNX export
    can be tested end-to-end without external multi-GB downloads.
    """
    rng = random.Random(seed)
    img_dir = output_dir / "synthetic_images"
    img_dir.mkdir(parents=True, exist_ok=True)
    raw_csv = output_dir / "raw_synthetic_manifest.csv"

    palette = {
        "naja_naja": ((175, 120, 62), "rings"),
        "daboia_russelii": ((150, 95, 50), "ovals"),
        "bungarus_caeruleus": ((22, 30, 72), "thin_bands"),
        "echis_carinatus": ((195, 145, 85), "zigzag"),
        "naja_kaouthia": ((75, 65, 52), "monocle"),
        "ophiophagus_hannah": ((95, 112, 48), "chevrons"),
        "bungarus_fasciatus": ((235, 200, 30), "wide_bands"),
        "hypnale_hypnale": ((110, 58, 42), "triangles"),
        "trimeresurus_gramineus": ((35, 155, 62), "dots"),
        "ahaetulla_nasuta": ((78, 210, 95), "stripes"),
        "boiga_trigonata": ((178, 162, 132), "diamonds"),
        "ptyas_mucosa": ((160, 165, 78), "net"),
        "lycodon_aulicus": ((82, 55, 92), "white_bars"),
        "fowlea_piscator": ((72, 128, 115), "checker"),
        "python_molurus": ((142, 118, 92), "blotches"),
        "eryx_conicus": ((125, 80, 60), "irregular"),
        "naja_oxiana": ((45, 42, 40), "rings"),
        "bungarus_niger": ((18, 20, 28), "thin_bands"),
        "trimeresurus_malabaricus": ((65, 130, 58), "blotches"),
        "trimeresurus_albolabris": ((50, 175, 70), "stripes"),
        "calliophis_melanurus": ((185, 65, 55), "thin_bands"),
        "rhabdophis_subminiatus": ((165, 52, 48), "checker"),
        "cerberus_rynchops": ((92, 95, 82), "checker"),
        "eryx_johnii": ((145, 62, 42), "irregular"),
        "coelognathus_helena": ((165, 138, 92), "stripes"),
        "oligodon_arnensis": ((155, 115, 85), "wide_bands"),
        "dendrelaphis_tristis": ((120, 102, 58), "stripes"),
        "amphiesma_stolatum": ((118, 128, 95), "stripes"),
    }

    rows: list[dict] = []
    for sp_idx, meta in enumerate(INDIAN_SNAKE_CATALOG):
        base_color, motif = palette.get(meta.species_id, ((100, 100, 100), "ovals"))
        for k in range(samples_per_species):
            obs_num = k // 2  # 2 photos per observation to test observation-level grouping!
            obs_id = f"SYNTH-OBS-{meta.species_id}-{obs_num}"
            img_path = img_dir / f"{meta.species_id}_{k:03d}.png"

            bg = tuple(max(0, min(255, ch + rng.randint(-12, 12))) for ch in base_color)
            img = Image.new("RGB", (128, 128), color=bg)
            draw = ImageDraw.Draw(img)
            if motif in ("thin_bands", "wide_bands", "white_bars"):
                step = 14 + (k % 9) if motif in ("thin_bands", "white_bars") else 20 + (k % 10)
                bar_col = (240, 240, 240) if motif != "wide_bands" else (25, 25, 25)
                for y in range(rng.randint(2, 18), 122, step):
                    x_start = rng.randint(2, 24)
                    x_end = rng.randint(96, 126)
                    draw.rectangle([x_start, y, x_end, y + rng.randint(4, 11)], fill=bar_col)
            elif motif in ("checker", "net"):
                sq = rng.randint(10, 18)
                ox = rng.randint(2, 20)
                oy = rng.randint(2, 20)
                for gx in range(ox, 120, sq + 6):
                    for gy in range(oy, 120, sq + 6):
                        if rng.random() > 0.35:
                            draw.rectangle([gx, gy, gx + sq, gy + sq], fill=(30, 45, 40))
            elif motif in ("rings", "monocle"):
                cx = 64 + rng.randint(-12, 12)
                cy = 64 + rng.randint(-12, 12)
                draw.ellipse([cx - 36, cy - 40, cx + 36, cy + 40], outline=(245, 235, 200), width=4)
                if motif == "rings":
                    draw.ellipse([cx - 22, cy - 20, cx - 4, cy], outline=(20, 20, 20), width=3)
                    draw.ellipse([cx + 4, cy - 20, cx + 22, cy], outline=(20, 20, 20), width=3)
                else:
                    draw.ellipse([cx - 12, cy - 18, cx + 12, cy + 6], outline=(20, 20, 20), width=4)
                for _spot in range(3):
                    sx = rng.randint(6, 110)
                    sy = rng.randint(6, 110)
                    draw.rectangle([sx, sy, sx + 10, sy + 10], fill=(90, 60, 35))
            elif motif in ("stripes", "chevrons", "zigzag"):
                phase = rng.randint(0, 14)
                for offset in range(10 + phase, 120, 20):
                    peak = offset - rng.randint(6, 16)
                    draw.line([(8, offset), (64, peak), (120, offset)], fill=(235, 225, 190), width=3)
            else:
                for _p in range(6):
                    x0 = rng.randint(6, 84)
                    y0 = rng.randint(6, 84)
                    w = rng.randint(16, 34)
                    h = rng.randint(14, 30)
                    c = tuple(max(0, min(255, ch + rng.randint(-45, 45))) for ch in base_color)
                    draw.ellipse([x0, y0, x0 + w, y0 + h], fill=c, outline=(40, 30, 20), width=2)

            # Unique subtle pixel tweak so each synthetic observation image has distinct dhash
            img.putpixel((k % 120, (sp_idx * 13 + k) % 120), (255, (k * 17) % 255, (sp_idx * 29) % 255))
            img.save(img_path)

            rows.append(
                {
                    "species": meta.scientific_name,
                    "observation_id": obs_id,
                    "image_path": str(img_path),
                    "source_dataset": "synthetic_snakesense_fixture",
                    "license": "CC0-1.0-SYNTHETIC-TEST-ONLY",
                }
            )

    with raw_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["species", "observation_id", "image_path", "source_dataset", "license"])
        writer.writeheader()
        writer.writerows(rows)
    return raw_csv


def load_snakeclef_csv(csv_path: Path, image_root: Path) -> list[dict]:
    """Load SnakeCLEF metadata CSV and map columns to SnakeSense's normalized record schema."""
    records: list[dict] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            raw_species = row.get("binomial") or row.get("species") or row.get("scientific_name") or ""
            rel_path = row.get("image_path") or row.get("file_name") or ""
            obs_id = row.get("observation_id") or row.get("obs_id") or ""
            country = (row.get("country") or "").strip().lower()
            # Keep records matching India or blank country (species catalog filter applies downstream)
            if country and country not in ("india", "in", "ind"):
                continue
            records.append(
                {
                    "species": raw_species,
                    "observation_id": obs_id,
                    "image_path": str((image_root / rel_path).resolve()),
                    "source_dataset": "snakeclef_india_filtered",
                    "license": row.get("license") or "CC-BY-NC-4.0-SnakeCLEF",
                }
            )
    return records


def load_zenodo_indian_snakes_dir(root_dir: Path, license_str: str = "CC-BY-4.0-Zenodo-IndianSnakes") -> list[dict]:
    """Load class-subfolder layout (e.g. root/Naja_naja/img01.jpg) from Indian Snakes Dataset (Zenodo)."""
    records: list[dict] = []
    for class_dir in sorted(p for p in root_dir.iterdir() if p.is_dir()):
        for img_path in sorted(class_dir.glob("*")):
            if img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            obs_id = f"ZENODO-{class_dir.name}-{img_path.stem.split('_')[0]}"
            records.append(
                {
                    "species": class_dir.name,
                    "observation_id": obs_id,
                    "image_path": str(img_path.resolve()),
                    "source_dataset": "indian_snakes_zenodo",
                    "license": license_str,
                }
            )
    return records


def load_roboflow_dir(root_dir: Path, license_str: str = "CC-BY-4.0-Roboflow") -> list[dict]:
    """Load Roboflow folder-per-class export (train/valid/test/<species>/*.jpg) with source license tracking."""
    records: list[dict] = []
    for img_path in sorted(root_dir.rglob("*")):
        if not img_path.is_file() or img_path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
            continue
        species_name = img_path.parent.name
        obs_id = f"ROBOFLOW-{species_name}-{img_path.stem.split('.rf.')[0]}"
        records.append(
            {
                "species": species_name,
                "observation_id": obs_id,
                "image_path": str(img_path.resolve()),
                "source_dataset": "roboflow_optional",
                "license": license_str,
            }
        )
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean and split Indian snake image manifests.")
    parser.add_argument(
        "--input-csv",
        type=Path,
        help="Input CSV with columns: species,observation_id,image_path,source_dataset,license",
    )
    parser.add_argument("--snakeclef-csv", type=Path, help="Optional SnakeCLEF metadata CSV")
    parser.add_argument("--snakeclef-image-root", type=Path, default=Path("."))
    parser.add_argument("--zenodo-dir", type=Path, help="Optional Indian Snakes (Zenodo) root folder")
    parser.add_argument("--roboflow-dir", type=Path, help="Optional Roboflow folder-per-class root")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--generate-synthetic", action="store_true", help="Generate synthetic test dataset first")
    parser.add_argument("--samples-per-species", type=int, default=8)
    args = parser.parse_args()

    records: list[dict] = []
    if args.generate_synthetic:
        syn_csv = generate_synthetic_snake_dataset(args.output_dir, samples_per_species=args.samples_per_species)
        with syn_csv.open("r", encoding="utf-8") as fh:
            records.extend(csv.DictReader(fh))
    if args.input_csv and args.input_csv.exists():
        with args.input_csv.open("r", encoding="utf-8") as fh:
            records.extend(csv.DictReader(fh))
    if args.snakeclef_csv and args.snakeclef_csv.exists():
        records.extend(load_snakeclef_csv(args.snakeclef_csv, args.snakeclef_image_root))
    if args.zenodo_dir and args.zenodo_dir.exists():
        records.extend(load_zenodo_indian_snakes_dir(args.zenodo_dir))
    if args.roboflow_dir and args.roboflow_dir.exists():
        records.extend(load_roboflow_dir(args.roboflow_dir))

    if not records:
        raise SystemExit("Provide --input-csv, --snakeclef-csv, --zenodo-dir, --roboflow-dir, or --generate-synthetic")

    report = clean_and_split_manifest(records, args.output_dir)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
