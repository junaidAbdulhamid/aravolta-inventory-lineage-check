"""Check cell-level lineage in a fictional inventory handoff."""
import argparse
import json
import re
import sys
from pathlib import Path

BUCKETS = ("available", "reserved")
UNIT = "items"
ROW = re.compile(r"[A-Z][A-Z0-9]{0,11}\Z")
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}\Z")


def required(condition, message):
    if not condition:
        raise ValueError(message)


def keys(obj, expected, where):
    required(isinstance(obj, dict) and set(obj) == set(expected), f"{where}: invalid fields")


def array(obj, where):
    required(isinstance(obj, list), f"{where}: expected an array")
    return obj


def identifier(value, pattern, where):
    required(isinstance(value, str) and pattern.fullmatch(value), f"{where}: invalid identifier")
    return value


def integer(value, where):
    required(type(value) is int and 0 <= value <= 1_000_000, f"{where}: invalid item count")
    return value


def checked(source, claims):
    source_cells, expected = {}, {}
    for i, row in enumerate(array(source, "source")):
        where = f"source row {i + 1}"
        keys(row, ("row", "item", "buckets"), where)
        ref = identifier(row["row"], ROW, where)
        item = identifier(row["item"], ID, where)
        keys(row["buckets"], BUCKETS, where)
        for bucket in BUCKETS:
            link, target = (ref, bucket), (item, bucket)
            required(link not in source_cells and target not in expected, f"{where}: duplicate row or item")
            count = integer(row["buckets"][bucket], where)
            source_cells[link] = (item, count)
            expected[target] = (ref, count)
    required(expected, "source: at least one row is required")
    seen, results = set(), []
    for i, row in enumerate(array(claims, "claims")):
        where = f"claim {i + 1}"
        keys(row, ("item", "bucket", "unit", "count", "source"), where)
        item = identifier(row["item"], ID, where)
        bucket = row["bucket"]
        required(bucket in BUCKETS, f"{where}: invalid bucket")
        unit = identifier(row["unit"], ID, where)
        count = integer(row["count"], where)
        keys(row["source"], ("row", "column"), where)
        ref = identifier(row["source"]["row"], ROW, where)
        col = row["source"]["column"]
        required(col in BUCKETS, f"{where}: invalid source column")
        key = (item, bucket)
        required(key not in seen, f"{where}: duplicate claim")
        seen.add(key)
        reasons = []
        if unit != UNIT:
            reasons.append("unit_mismatch")
        cell = source_cells.get((ref, col))
        if key not in expected:
            reasons.append("unexpected_item")
        if cell is None:
            reasons.append("unknown_source_cell")
        else:
            src_item, src_count = cell
            if src_item != item:
                reasons.append("row_item_mismatch")
            if col != bucket:
                reasons.append("column_bucket_mismatch")
            if src_count != count:
                reasons.append("cited_cell_value_mismatch")
        if key in expected and expected[key][1] != count:
            reasons.append("expected_cell_value_mismatch")
        results.append({"item": item, "bucket": bucket, "status": "REVIEW" if reasons else "MATCH",
                        "reasons": reasons})
    for item, bucket in expected.keys() - seen:
        results.append({"item": item, "bucket": bucket, "status": "REVIEW", "reasons": ["missing_claim"]})
    results.sort(key=lambda item: (item["item"], item["bucket"]))
    claimed_total = sum(row["count"] for row in claims)
    source_total = sum(count for _, count in expected.values())
    matched = sum(row["status"] == "MATCH" for row in results)
    return {"status": "PASS" if matched == len(results) else "REVIEW",
            "source_total": source_total, "claimed_total": claimed_total,
            "totals_equal": source_total == claimed_total, "matched": matched,
            "review": len(results) - matched, "cells": results}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        required(key not in result, "duplicate JSON field")
        result[key] = value
    return result


def read(path):
    def reject_constant(_):
        raise ValueError("invalid JSON constant")
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="source inventory JSON")
    parser.add_argument("claims", help="extraction claims JSON")
    args = parser.parse_args()
    try:
        result = checked(read(args.source), read(args.claims))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    sys.exit(main())
