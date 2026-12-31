"""Build an inventory CSV from one or more AWS regions, using read-only calls.

Usage: python -m cost_checker.aws --region eu-west-1 us-east-1 --prices prices.json > inventory.csv

AWS does not return prices from these calls, so you supply them in a JSON file
(see sample/prices.json). Resources without a price are skipped and reported.
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timedelta, timezone

FIELDS = ["id", "type", "monthly_cost", "cpu_max", "mem_max", "attached", "requests"]


def _pages(client, operation, key):
    for page in client.get_paginator(operation).paginate():
        yield from page[key]


def _metric(cloudwatch, namespace, name, dimension, value, statistic, start, end):
    reply = cloudwatch.get_metric_statistics(
        Namespace=namespace, MetricName=name,
        Dimensions=[{"Name": dimension, "Value": value}],
        StartTime=start, EndTime=end, Period=3600, Statistics=[statistic])
    return [point[statistic] for point in reply["Datapoints"]]


def collect(ec2, elbv2, cloudwatch, prices, days, now):
    """Return (rows, skipped). Resources younger than the window are skipped."""
    start = now - timedelta(days=days)
    rows, skipped = [], []

    def add(resource_id, kind, price, **values):
        if price is None:
            skipped.append(f"{resource_id}: no price")
        else:
            rows.append({"id": resource_id, "type": kind, "monthly_cost": price, **values})

    for reservation in _pages(ec2, "describe_instances", "Reservations"):
        for instance in reservation["Instances"]:
            resource_id = instance["InstanceId"]
            if instance["State"]["Name"] != "running":
                continue
            if instance["LaunchTime"] > start:
                skipped.append(f"{resource_id}: started less than {days} days ago")
                continue
            cpu = _metric(cloudwatch, "AWS/EC2", "CPUUtilization", "InstanceId",
                          resource_id, "Maximum", start, now)
            # Memory is not a built-in EC2 metric. It exists only where the CloudWatch
            # agent publishes it with just the InstanceId dimension.
            memory = _metric(cloudwatch, "CWAgent", "mem_used_percent", "InstanceId",
                             resource_id, "Maximum", start, now)
            add(resource_id, "instance", prices.get("instance", {}).get(instance["InstanceType"]),
                cpu_max=max(cpu) if cpu else "",
                mem_max=max(memory) if memory else "")

    for volume in _pages(ec2, "describe_volumes", "Volumes"):
        per_gb = prices.get("volume_gb", {}).get(volume["VolumeType"])
        add(volume["VolumeId"], "volume", None if per_gb is None else per_gb * volume["Size"],
            attached="no" if volume["State"] == "available" else "yes")

    for address in ec2.describe_addresses()["Addresses"]:
        add(address.get("AllocationId") or address["PublicIp"], "ip", prices.get("ip"),
            attached="yes" if address.get("AssociationId") else "no")

    for balancer in _pages(elbv2, "describe_load_balancers", "LoadBalancers"):
        name = balancer["LoadBalancerName"]
        if balancer["Type"] != "application":
            skipped.append(f"{name}: only application load balancers are checked")
            continue
        if balancer["CreatedTime"] > start:
            skipped.append(f"{name}: created less than {days} days ago")
            continue
        dimension = balancer["LoadBalancerArn"].split(":loadbalancer/")[1]
        # RequestCount has no datapoints when there were no requests.
        requests = _metric(cloudwatch, "AWS/ApplicationELB", "RequestCount",
                           "LoadBalancer", dimension, "Sum", start, now)
        add(name, "load_balancer", prices.get("load_balancer"), requests=int(sum(requests)))

    return rows, skipped


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--region", required=True, nargs="+", help="one or more regions")
    parser.add_argument("--prices", required=True, help="JSON file of your monthly prices")
    parser.add_argument("--days", type=int, default=14, choices=range(1, 60), metavar="1-59")
    args = parser.parse_args(argv)

    try:
        import boto3  # only needed for this command
    except ImportError:
        print("error: install boto3 with: pip install -r requirements-aws.txt", file=sys.stderr)
        return 1
    from botocore.exceptions import BotoCoreError, ClientError

    try:
        with open(args.prices, encoding="utf-8") as file:
            prices = json.load(file)
        rows, skipped, now = [], [], datetime.now(timezone.utc)
        for region in args.region:
            session = boto3.Session(region_name=region)
            found, missed = collect(
                session.client("ec2"), session.client("elbv2"), session.client("cloudwatch"),
                prices, args.days, now)
            rows += found
            skipped += [f"{region} {line}" for line in missed]
    except (OSError, ValueError, BotoCoreError, ClientError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    writer = csv.DictWriter(sys.stdout, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    for line in skipped:
        print(f"skipped {line}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
