"""Usage: python -m cost_checker inventory.csv [--config config.json]"""
import argparse
import csv
import json
import sys

from .rules import DEFAULTS, check, settings


def report(rows, limits=DEFAULTS):
    found = (check(row, limits) for row in rows)
    findings = sorted(filter(None, found), key=lambda f: -f.monthly_saving)
    width = max([14] + [len(f.resource_id) + 2 for f in findings])
    lines = [f"{f.resource_id:<{width}}{f.problem:<32}{f.action:<24}{f.monthly_saving:>9.2f}"
             for f in findings]
    total = sum(f.monthly_saving for f in findings)
    lines.append(f"{len(findings)} findings, estimated monthly saving: {total:.2f}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Flag idle or oversized cloud resources.")
    parser.add_argument("inventory", help="CSV file, see sample/inventory.csv")
    parser.add_argument("--config", help="JSON file that overrides the thresholds")
    args = parser.parse_args(argv)
    try:
        overrides = None
        if args.config:
            with open(args.config, encoding="utf-8") as file:
                overrides = json.load(file)
        limits = settings(overrides)
        with open(args.inventory, newline="", encoding="utf-8") as file:
            print(report(csv.DictReader(file), limits))
    except (OSError, KeyError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
