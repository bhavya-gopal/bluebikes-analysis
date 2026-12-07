"""Merge Bluebikes monthly trip CSVs (2023-2025) into one cleaned CSV.

Usage:
    python merge_bluebikes.py [data_dir] [output_csv]

Defaults: data_dir=BlueBikesData, output_csv=bluebikes_2023_2025.csv

What it does:
- Reads only the 2023*-2025* monthly CSVs (skips 2022 files and zips).
- Maps the legacy schema (Jan-Mar 2023) onto the current schema.
- Strips whitespace from station IDs/names; standardizes station names per ID.
- Maps legacy numeric station IDs to current IDs via station name.
- Dedupes on ride_id (141 rides appear in both 202405 and 202406).
- Drops rides with negative duration (DST "fall back" artifacts).
- Flags (does not drop) rides <60s or >24h with is_outlier, since Bluebikes
  started filtering those itself partway through the data.
"""

import glob
import os
import sys

import pandas as pd

DATA_DIR = sys.argv[1] if len(sys.argv) > 1 else "BlueBikesData"
OUT = sys.argv[2] if len(sys.argv) > 2 else "bluebikes_2023_2025.csv"
YEARS = ("2023", "2024", "2025")

COLS = [
    "ride_id", "rideable_type", "started_at", "ended_at",
    "start_station_name", "start_station_id", "end_station_name", "end_station_id",
    "start_lat", "start_lng", "end_lat", "end_lng", "member_casual",
]

LEGACY_MAP = {
    "starttime": "started_at",
    "stoptime": "ended_at",
    "start station id": "start_station_id",
    "start station name": "start_station_name",
    "start station latitude": "start_lat",
    "start station longitude": "start_lng",
    "end station id": "end_station_id",
    "end station name": "end_station_name",
    "end station latitude": "end_lat",
    "end station longitude": "end_lng",
    "usertype": "member_casual",
}

STR_COLS = ["start_station_name", "start_station_id", "end_station_name", "end_station_id"]
NUM_COLS = ["start_lat", "start_lng", "end_lat", "end_lng"]


def load_file(path):
    ym = os.path.basename(path)[:6]
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    legacy = "ride_id" not in df.columns
    if legacy:
        df = df.rename(columns=LEGACY_MAP)
        df["member_casual"] = df["member_casual"].map({"Subscriber": "member", "Customer": "casual"})
        df["ride_id"] = pd.NA
        df["rideable_type"] = pd.NA
    df = df[COLS].copy()

    for c in STR_COLS:
        df[c] = df[c].str.strip().replace({"": pd.NA, "NULL": pd.NA})
    for c in NUM_COLS:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ("started_at", "ended_at"):
        df[c] = pd.to_datetime(df[c], format="mixed")

    df["is_legacy"] = legacy
    df["source_file"] = ym
    print(f"  {ym}: {len(df):>9,} rows{' (legacy schema)' if legacy else ''}", flush=True)
    return df


def main():
    files = sorted(
        f for f in glob.glob(os.path.join(DATA_DIR, "*-bluebikes-tripdata.csv"))
        if os.path.basename(f)[:4] in YEARS
    )
    if not files:
        sys.exit(f"No 2023-2025 CSVs found in {DATA_DIR}")

    print(f"Loading {len(files)} files from {DATA_DIR}")
    df = pd.concat([load_file(f) for f in files], ignore_index=True)
    n_in = len(df)
    print(f"Loaded {n_in:,} rows")

    # 1. Dedupe on ride_id (legacy rows have no ride_id and are never dropped here).
    #    Keep the earlier file's copy.
    dup = df["ride_id"].notna() & df.duplicated("ride_id", keep="first")
    df = df[~dup]
    print(f"Removed {dup.sum():,} duplicate ride_ids")

    # 2. Duration; drop negatives.
    df["duration_min"] = (df["ended_at"] - df["started_at"]).dt.total_seconds() / 60
    neg = df["duration_min"] < 0
    df = df[~neg]
    print(f"Removed {neg.sum():,} rides with negative duration")

    # 3. Keep only rides that started in 2023-2025 (bucket by start, not file).
    in_range = df["started_at"].dt.year.astype(str).isin(YEARS)
    df = df[in_range]
    print(f"Removed {(~in_range).sum():,} rides starting outside 2023-2025")

    # 4. Flag outliers consistently across all months.
    df["is_outlier"] = (df["duration_min"] < 1) | (df["duration_min"] > 24 * 60)
    print(f"Flagged {df['is_outlier'].sum():,} rides <60s or >24h as is_outlier")

    # 5. Station IDs: map legacy numeric IDs to current IDs by station name.
    cur = df[~df["is_legacy"]]
    name_to_id = (
        pd.concat([
            cur[["start_station_name", "start_station_id"]].set_axis(["name", "id"], axis=1),
            cur[["end_station_name", "end_station_id"]].set_axis(["name", "id"], axis=1),
        ])
        .dropna()
        .groupby("name")["id"].agg(lambda s: s.mode().iat[0])
    )
    leg = df["is_legacy"]
    for side in ("start", "end"):
        mapped = df.loc[leg, f"{side}_station_name"].map(name_to_id)
        df.loc[leg, f"{side}_station_id"] = mapped
        print(f"Legacy {side} stations mapped to current IDs: {mapped.notna().mean():.1%} of legacy rows")

    # 6. Fill missing IDs from name where possible, then one canonical name per ID
    #    (the most recently used name).
    for side in ("start", "end"):
        idc, nmc = f"{side}_station_id", f"{side}_station_name"
        miss = df[idc].isna() & df[nmc].notna()
        df.loc[miss, idc] = df.loc[miss, nmc].map(name_to_id)
    latest = (
        pd.concat([
            df[["started_at", "start_station_id", "start_station_name"]].set_axis(["t", "id", "name"], axis=1),
            df[["started_at", "end_station_id", "end_station_name"]].set_axis(["t", "id", "name"], axis=1),
        ])
        .dropna()
        .sort_values("t")
        .drop_duplicates("id", keep="last")
        .set_index("id")["name"]
    )
    for side in ("start", "end"):
        idc, nmc = f"{side}_station_id", f"{side}_station_name"
        has = df[idc].notna()
        df.loc[has, nmc] = df.loc[has, idc].map(latest)

    df = df.sort_values("started_at").reset_index(drop=True)
    df["duration_min"] = df["duration_min"].round(2)

    # Sanity checks
    assert df["ride_id"].dropna().is_unique, "ride_id not unique after dedupe"
    assert (df["duration_min"] >= 0).all()

    print(f"\nFinal rows: {len(df):,} (from {n_in:,})")
    print("Rides per year:")
    print(df["started_at"].dt.year.value_counts().sort_index().to_string())

    print(f"\nWriting {OUT} ...")
    df.to_csv(OUT, index=False, date_format="%Y-%m-%d %H:%M:%S.%f")
    print(f"Done: {os.path.getsize(OUT) / 1e9:.2f} GB")


if __name__ == "__main__":
    main()
