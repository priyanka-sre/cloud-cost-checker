"""Usage: python -m cost_checker inventory.csv"""
import argparse
import csv
import sys

from .rules import check


def report(rows):
    findings = sorted(filter(None, map(check, rows)), key=lambda f: -f.monthly_saving)
    lines = [f"{f.resource_id:<14}{f.problem:<32}{f.action:<24}{f.monthly_saving:>9.2f}"
             for f in findings]
    total = sum(f.monthly_saving for f in findings)
    lines.append(f"{len(findings)} findings, estimated monthly saving: {total:.2f}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Flag idle or oversized cloud resources.")
    parser.add_argument("inventory", help="CSV file, see sample/inventory.csv")
    path = parser.parse_args(argv).inventory
    try:
        with open(path, newline="", encoding="utf-8") as file:
            print(report(csv.DictReader(file)))
    except (OSError, KeyError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
