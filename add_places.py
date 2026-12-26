"""Import IndiaPlaces.csv into the user's existing Django project.

Run from project root. Add --dry-run first to preview without writing.
"""
import argparse
import csv
import os
import re
import sys
import unicodedata
from pathlib import Path

CSV_DEFAULT = Path(__file__).with_name("IndiaPlaces.csv")
ALLOWED_CATEGORIES = {
    "family", "friends", "solo", "business", "hackathon", "internship",
    "adventure", "relax", "food", "hidden", "couples", "cafe", "restaurant",
    "evening", "nature", "shopping", "work", "beach", "heritage", "entertainment",
}
EXPECTED_FIELDS = {
    "name", "city", "state", "category", "description", "map_url", "image_url",
    "video_url", "latitude", "longitude", "budget", "visit_minutes",
    "round_trip_minutes", "is_hidden_gem", "is_recommended", "famous_for",
    "best_time_to_visit", "travel_tips",
}

def clean_key(value):
    text = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode().casefold()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()

def as_bool(value):
    return (value or "").strip().casefold() in {"1", "true", "yes", "y"}

def main():
    parser = argparse.ArgumentParser(description="Import the India open-data CSV into your local Django Place table.")
    parser.add_argument("--csv", type=Path, default=CSV_DEFAULT, help="CSV path; defaults to the file beside this script.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and count changes without saving.")
    args = parser.parse_args()
    project_root = Path.cwd()
    if not (project_root / "config" / "settings.py").is_file():
        parser.error("Run from your Django project root (the folder containing config/settings.py).")
    if not args.csv.is_file():
        parser.error(f"CSV file not found: {args.csv}")
    sys.path.insert(0, str(project_root))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    from django.db import transaction
    from plans.models import Place
    model_fields = {field.name: field for field in Place._meta.concrete_fields}
    missing = sorted(EXPECTED_FIELDS - set(model_fields))
    if missing:
        parser.error("Place model is missing expected fields: " + ", ".join(missing))
    for name, minimum in (("name", 200), ("city", 100), ("state", 100), ("map_url", 1000)):
        field = model_fields[name]
        if getattr(field, "max_length", None) and field.max_length < minimum:
            parser.error(f"Place.{name} max_length is {field.max_length}; expected at least {minimum}.")
    existing_rows = list(Place.objects.only("id", "name", "city", "state").iterator())
    keys = {(clean_key(p.name), clean_key(p.city), clean_key(p.state)) for p in existing_rows}
    lonar_already_exists = any(
        clean_key(p.name) == "lonar crater lake" and clean_key(p.state) == "maharashtra"
        for p in existing_rows
    )
    added = skipped = lonar_updated = 0
    pending = []
    with args.csv.open("r", encoding="utf-8-sig", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if not reader.fieldnames or not EXPECTED_FIELDS.issubset(reader.fieldnames):
            parser.error("CSV is missing one or more required model columns.")
        for line_number, row in enumerate(reader, start=2):
            name, city, state = (row.get(k, "").strip() for k in ("name", "city", "state"))
            category = row.get("category", "").strip().casefold()
            if not name or not city or not state or category not in ALLOWED_CATEGORIES:
                raise ValueError(f"Invalid name, city, state, or category at CSV line {line_number}.")
            key = (clean_key(name), clean_key(city), clean_key(state))
            is_lonar = clean_key(name) == "lonar crater lake" and clean_key(state) == "maharashtra"
            if key in keys or (is_lonar and lonar_already_exists):
                skipped += 1
                continue
            data = {
                "name": name, "city": city, "state": state, "category": category,
                "description": row.get("description", "").strip(),
                "map_url": row.get("map_url", "").strip(),
                "image_url": row.get("image_url", "").strip(),
                "video_url": row.get("video_url", "").strip(),
                "latitude": float(row["latitude"]) if row.get("latitude", "").strip() else 0,
                "longitude": float(row["longitude"]) if row.get("longitude", "").strip() else 0,
                # Zero means unknown; the dataset does not invent a visit duration or price.
                "budget": int(row.get("budget") or 0),
                "visit_minutes": int(row.get("visit_minutes") or 0),
                "round_trip_minutes": int(row.get("round_trip_minutes") or 0),
                "is_hidden_gem": as_bool(row.get("is_hidden_gem")),
                "is_recommended": as_bool(row.get("is_recommended")),
                "famous_for": row.get("famous_for", "").strip(),
                "best_time_to_visit": row.get("best_time_to_visit", "").strip(),
                "travel_tips": row.get("travel_tips", "").strip(),
            }
            for field_name, field in model_fields.items():
                if field_name in data and getattr(field, "max_length", None) and len(str(data[field_name])) > field.max_length:
                    raise ValueError(f"{field_name} exceeds max_length at CSV line {line_number}.")
            keys.add(key)
            pending.append(data)
            added += 1
    if args.dry_run:
        print(f"Dry run: would add {added} places; skip {skipped} existing duplicates.")
        print("The Lonar coordinates-only update is checked only for a matching existing record.")
        return
    with transaction.atomic():
        Place.objects.bulk_create([Place(**data) for data in pending], batch_size=200)
        # Modify only missing Lonar coordinates on a matching existing row.
        for place in Place.objects.filter(name__iexact="Lonar Crater Lake", state__iexact="Maharashtra"):
            changes = []
            if place.latitude in (None, 0, 0.0):
                place.latitude = 19.97500
                changes.append("latitude")
            if place.longitude in (None, 0, 0.0):
                place.longitude = 76.50750
                changes.append("longitude")
            if changes:
                place.save(update_fields=changes)
                lonar_updated += 1
    print(f"Done: added {added}; skipped existing duplicates {skipped}; filled missing Lonar coordinates on {lonar_updated} existing row(s).")

if __name__ == "__main__":
    main()
