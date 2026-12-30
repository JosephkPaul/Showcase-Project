"""Runs in the Databricks terminal: how alike are two failures that mean the same?

Two ways to investigate wrote about the same warning. These pairs should be alike. Pairs of
different warnings about different parts should not.
Input: one line of JSON for each failure, with warning, part and failure.
"""

import json
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

from app.meaning import embed


def main(path: str):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines() if line[:1] == "{"]
    vectors = np.array([embed(row["failure"]) for row in rows])
    likeness, found = vectors @ vectors.T, defaultdict(list)
    for a, b in combinations(range(len(rows)), 2):
        if rows[a]["warning"] == rows[b]["warning"]:
            kind = "same warning"
        else:
            kind = "same part" if rows[a]["part"] == rows[b]["part"] else "other part"
        found[kind].append((likeness[a, b], a, b))
    for border in np.arange(0.70, 0.96, 0.02):
        shares = {
            k: round(float(np.mean([p[0] >= border for p in v])), 3) for k, v in found.items()
        }
        print(round(float(border), 2), shares)
    print({kind: len(pairs) for kind, pairs in found.items()})
    # Pairs around the possible borders, to read.
    for border in (0.80, 0.84, 0.88, 0.92):
        near = sorted(found["same part"] + found["other part"], key=lambda p: abs(p[0] - border))
        for value, a, b in near[:3]:
            print(round(float(value), 3), rows[a]["failure"][:110], "|", rows[b]["failure"][:110])


if __name__ == "__main__":
    main(sys.argv[1])
