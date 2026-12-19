"""Plot RTT samples collected by main.py.

Usage:
    uv run visualize.py                 # latency.db -> latency.png
    uv run visualize.py --db run.db --out run.png --window 50
    uv run visualize.py --show          # also open an interactive window
"""

import argparse
import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # save a PNG even on headless machines
import matplotlib.pyplot as plt
import pandas as pd


def load(db_path: Path) -> pd.DataFrame:
    if not db_path.exists():
        sys.exit(f"No database at {db_path} — run main.py first to collect samples.")
    with sqlite3.connect(db_path) as conn:
        try:
            df = pd.read_sql_query(
                "SELECT id, received_at, value FROM latency_log ORDER BY received_at",
                conn,
            )
        except pd.errors.DatabaseError:
            sys.exit(f"{db_path} has no latency_log table — run main.py first.")
    if df.empty:
        sys.exit(f"{db_path} contains no samples yet.")
    df["received_at"] = pd.to_datetime(df["received_at"])
    # inject.js reports performance.now() deltas and main.py stores them
    # as-is, so `value` is already in milliseconds.
    df["latency_ms"] = df["value"]
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("latency.db"))
    parser.add_argument("--out", type=Path, default=Path("latency.png"))
    parser.add_argument(
        "--window",
        type=int,
        default=300,
        help="moving-average window in samples (default: 300)",
    )
    parser.add_argument("--show", action="store_true", help="also open the plot window")
    args = parser.parse_args()

    df = load(args.db)
    window = max(1, min(args.window, len(df)))
    df["ma_ms"] = df["latency_ms"].rolling(window=window, min_periods=1).mean()

    start, end = df["received_at"].iloc[0], df["received_at"].iloc[-1]
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.scatter(df["received_at"], df["latency_ms"], s=2, label="RTT sample")
    ax.plot(
        df["received_at"],
        df["ma_ms"],
        linewidth=2,
        color="red",
        label=f"Moving average ({window} samples)",
    )
    ax.set_xlabel("Timestamp")
    ax.set_ylabel("Latency (ms)")
    ax.set_title(f"Latency from {start:%Y-%m-%d %H:%M} to {end:%Y-%m-%d %H:%M}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(args.out, dpi=150)
    print(
        f"{len(df)} samples, median {df['latency_ms'].median():.1f} ms, "
        f"p95 {df['latency_ms'].quantile(0.95):.1f} ms -> {args.out}"
    )
    if args.show:
        plt.show()


if __name__ == "__main__":
    main()
