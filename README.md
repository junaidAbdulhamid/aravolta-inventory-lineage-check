# Inventory Lineage Check

A matching inventory total can hide a bad handoff. This independent offline Python prototype checks whether each reported quantity points to the correct item and status column in a source snapshot.

Aravolta describes asset inventory and exportable reports in its [data center management platform](https://www.aravolta.com/dc-management). This demo explores a generic safeguard for an inventory handoff, not a claim about how Aravolta works or a missing feature. The fixtures model a fictional audiovisual classroom stockroom. They have no connection to any actual facility, account, inventory, network, hardware, or company. It does not collect, change, or send any data; it only reads local JSON.

## Run the demo

Requires Python 3.9 or later, no packages and no network.

```sh
python3 inventory_check.py source.json claims.json
python3 -m unittest -v
```

Both totals equal 22. The camera-kit counts for available and reserved were swapped, so the checker marks both cells REVIEW even though each reported count matches the number in its cited cell. The two lighting-kit cells match. [Expected CLI output](demo-output.json).

## What it checks

- The source is a list of uniquely identified rows with an item and integer quantities for `available` and `reserved`.
- The handoff is a list of claims, each with an item, status bucket, quantity, unit, and cited row and column. Only `items` is valid for an otherwise matching claim.
- It checks the cited row's item, the column's meaning, and both the cited and expected counts. Unknown source cells, unexpected items, and missing claims require review. Duplicates or malformed schema invalidate the input.
- Counts, row identities, and source structure are supplied by the demo. The script does not parse reports, authenticate provenance, or establish that the source itself is correct.
- Exit status `0` means every expected cell matched; `1` means the report contains review findings; `2` means invalid inputs. JSON goes to stdout; malformed data returns no partial report.
