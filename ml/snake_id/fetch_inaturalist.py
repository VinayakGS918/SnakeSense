"""Fetch real, research-grade Creative Commons photographs of Indian snake species from iNaturalist API.

Records exact observation_id, license_code, and source metadata for downstream deduplication and
observation-level train/val/test splitting (zero observation leakage).
"""

from __future__ import annotations

import argparse
import csv
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

from ml.snake_id.species_catalog import INDIAN_SNAKE_CATALOG

INAT_OBS_URL = "https://api.inaturalist.org/v1/observations"
INDIA_PLACE_ID = 6681


def _download_photo(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 1000:
        return True
    try:
        resp = httpx.get(url, timeout=15.0, follow_redirects=True)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
        return dest.stat().st_size > 1000
    except Exception:
        return False


def fetch_species_observations(
    scientific_name: str,
    species_id: str,
    out_img_dir: Path,
    target_photos: int = 40,
) -> list[dict]:
    """Query iNaturalist for research-grade observations (India preferred, fallback to global taxon)."""
    species_dir = out_img_dir / species_id
    species_dir.mkdir(parents=True, exist_ok=True)

    collected_obs: list[dict] = []
    seen_obs_ids: set[int] = set()

    for place_filter in (INDIA_PLACE_ID, None):
        if len(collected_obs) >= target_photos:
            break
        params: dict[str, str | int] = {
            "taxon_name": scientific_name,
            "quality_grade": "research",
            "photos": "true",
            "per_page": min(100, target_photos + 20),
            "order_by": "votes",
        }
        if place_filter is not None:
            params["place_id"] = place_filter

        try:
            resp = httpx.get(INAT_OBS_URL, params=params, timeout=15.0)
            resp.raise_for_status()
            results = resp.json().get("results", [])
        except Exception as exc:
            print(f"[WARN] iNaturalist query failed for {scientific_name} (place={place_filter}): {exc}")
            continue

        for obs in results:
            obs_id = int(obs["id"])
            if obs_id in seen_obs_ids:
                continue
            # Require an explicit CC license on the observation or photo
            obs_license = obs.get("license_code")
            photos = obs.get("photos") or []
            if not photos:
                continue

            # Take up to 2 photos per observation to capture multiple angles while preserving obs grouping
            for p_idx, photo in enumerate(photos[:2]):
                lic = photo.get("license_code") or obs_license
                if not lic:
                    continue
                raw_url = photo.get("url") or ""
                if not raw_url:
                    continue
                med_url = raw_url.replace("square.", "medium.").replace("small.", "medium.")
                dest = species_dir / f"{species_id}_obs{obs_id}_{p_idx}.jpg"
                collected_obs.append(
                    {
                        "species": scientific_name,
                        "species_id": species_id,
                        "observation_id": f"INAT-{obs_id}",
                        "url": med_url,
                        "image_path": str(dest.resolve()),
                        "dest_path": dest,
                        "source_dataset": "inaturalist_research_grade",
                        "license": str(lic).upper(),
                    }
                )
                seen_obs_ids.add(obs_id)
                if len(collected_obs) >= target_photos:
                    break
            if len(collected_obs) >= target_photos:
                break
        time.sleep(0.35)

    # Download photos concurrently
    manifest_rows: list[dict] = []
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = {
            pool.submit(_download_photo, item["url"], item["dest_path"]): item
            for item in collected_obs
        }
        for fut in as_completed(futures):
            item = futures[fut]
            if fut.result():
                manifest_rows.append(
                    {
                        "species": item["species"],
                        "observation_id": item["observation_id"],
                        "image_path": item["image_path"],
                        "source_dataset": item["source_dataset"],
                        "license": item["license"],
                    }
                )

    print(f"[{species_id}] {scientific_name}: downloaded {len(manifest_rows)} real photos")
    return manifest_rows


def fetch_all_indian_snakes(output_dir: Path, photos_per_species: int = 36) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    img_dir = output_dir / "raw_images"
    all_rows: list[dict] = []

    for meta in INDIAN_SNAKE_CATALOG:
        rows = fetch_species_observations(
            scientific_name=meta.scientific_name,
            species_id=meta.species_id,
            out_img_dir=img_dir,
            target_photos=photos_per_species,
        )
        all_rows.extend(rows)

    raw_csv = output_dir / "raw_inaturalist_manifest.csv"
    with raw_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["species", "observation_id", "image_path", "source_dataset", "license"],
        )
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Saved {len(all_rows)} real image records -> {raw_csv}")
    return raw_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch research-grade Indian snake images from iNaturalist.")
    parser.add_argument("--output-dir", type=Path, default=Path("ml/snake_id/data_real"))
    parser.add_argument("--photos-per-species", type=int, default=36)
    args = parser.parse_args()
    fetch_all_indian_snakes(args.output_dir, photos_per_species=args.photos_per_species)


if __name__ == "__main__":
    main()
