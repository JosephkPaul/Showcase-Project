"""Runs in Databricks: trains both ways on the same complaints and compares them."""

import argparse
import time

import numpy as np
from databricks.sdk.runtime import spark

from part_reader.examples import QUERY, one_known_part, split_by_time
from part_reader.judge import judge
from part_reader.network import NetworkModel
from part_reader.words import word_model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--network-examples", type=int, default=20_000)
    options = parser.parse_args()
    complaints = spark.sql(QUERY.format(catalog=options.catalog)).toPandas()
    examples = one_known_part(complaints)
    train, choose, test = split_by_time(examples, "2024-01-01", "2025-01-01")
    print(len(complaints), "complaints", len(train), len(choose), len(test))
    print(train.part.value_counts().to_string())
    common = train.part.value_counts(normalize=True)
    print("always the most common part:", (choose.part == common.index[0]).mean())

    few = train.sample(min(options.network_examples, len(train)), random_state=0)
    ways = {
        "words, all": (word_model(), train),
        "words, few": (word_model(), few),
        "network, few": (NetworkModel(), few),
    }
    sample = choose.sample(min(20_000, len(choose)), random_state=0)
    for name, (model, rows) in ways.items():
        begin = time.time()
        model.fit(rows.text, rows.part)
        minutes = (time.time() - begin) / 60
        scores = judge(model.predict_proba(sample.text), np.asarray(model.classes_), sample.part)
        print(name, len(rows), f"{minutes:.1f} min", {k: round(v, 3) for k, v in scores.items()})


if __name__ == "__main__":
    main()
