"""Download UCI SECOM and convert it to the CSV used by the data-check example.

Dataset: SECOM, McCann & Johnston (2008), UCI Machine Learning Repository,
https://doi.org/10.24432/C54305, licensed CC BY 4.0. The raw data is not stored
in this repository.

Usage: python download_secom.py <output-dir>
Then:  tech-review data-check --csv <output-dir>/secom.csv --target fail --time timestamp \
         --claim "센서 데이터로 불량을 92% 정확도로 예측할 수 있고, 가장 상관이 높은 센서가 불량 원인이다." \
         --output <output-dir>/secom-check.json
"""

import csv
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = "https://archive.ics.uci.edu/ml/machine-learning-databases/secom/"


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    text = {}
    for name in ("secom.data", "secom_labels.data"):
        with urllib.request.urlopen(BASE + name, timeout=60) as response:
            text[name] = response.read().decode("ascii")
    rows = [line.split() for line in text["secom.data"].splitlines() if line.strip()]
    labels = []
    for line in text["secom_labels.data"].splitlines():
        if line.strip():
            label, stamp = line.strip().split(" ", 1)
            when = datetime.strptime(stamp.strip('"'), "%d/%m/%Y %H:%M:%S")
            labels.append((int(label == "1"), when.isoformat()))
    if len(rows) != len(labels):
        raise SystemExit(f"row mismatch: {len(rows)} sensors vs {len(labels)} labels")
    with (out / "secom.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["timestamp", "fail"] + [f"s{i:03d}" for i in range(len(rows[0]))])
        for values, (fail, when) in zip(rows, labels):
            writer.writerow([when, fail] + ["" if v == "NaN" else v for v in values])
    print(f"wrote {out / 'secom.csv'}: {len(rows)} rows, {sum(f for f, _ in labels)} failures")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
