"""Score a Market Scout CSV from a file or stdin, preserving ties."""
import csv
import sys

# Keep the column order aligned with the published rubric for reproducible scans.
WEIGHTS = dict(spend=20, pain=15, reach=15, feasibility=15, gap=10,
               margin=10, maintenance=5, advantage=5, transfer=5)


def rank(rows):
    seen = set()
    results = []
    for row in rows:
        name = row["opportunity"].strip()
        if not name or name.casefold() in seen:
            raise ValueError(f"Blank or duplicate opportunity: {name}")
        seen.add(name.casefold())
        scores = [int(row[key]) for key in WEIGHTS]
        if any(value not in range(6) for value in scores):
            raise ValueError(f"Expected ratings 0 through 5 for {name}")
        total = sum(v * w for v, w in zip(scores, WEIGHTS.values())) // 5
        band = next(b for minimum, b in [(80, "validate"), (70, "investigate"),
                    (60, "watch"), (0, "archive")] if total >= minimum)
        results.append([name, *scores, total, band])
    if not results:
        raise ValueError("No opportunities supplied")
    return sorted(results, key=lambda row: -row[-2])


if __name__ == "__main__":
    with (open(sys.argv[1], encoding="utf-8-sig", newline="")
          if len(sys.argv) > 1 else sys.stdin) as source:
        ranked = rank(csv.DictReader(source))
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["opportunity", *WEIGHTS, "score", "band"])
    writer.writerows(ranked)
