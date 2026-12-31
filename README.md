# cloud-cost-checker

A small Python tool that reads a list of cloud resources and flags the ones that look idle, unused or oversized. It is a learning project. It works from a CSV file, and can optionally build that file from an AWS account using read-only calls.

## Run it

Python 3.10 or newer. Checking a CSV needs no other packages.

```bash
python3 -m cost_checker sample/inventory.csv
```

Output for the sample file (all resources and prices are made up):

```
batch-old     idle instance                   stop or delete             140.00
api-2         oversized instance              move down one size         140.00
vol-orphan    unattached volume               snapshot, then delete       25.00
lb-legacy     load balancer with no requests  delete                      18.00
ip-spare      unattached IP address           release                      4.00
5 findings, estimated monthly saving: 327.00
```

## Collect from AWS

This part is tested with simulated AWS responses only. **It has not been run against a real account.**

```bash
pip install -r requirements-aws.txt
cp sample/prices.json prices.json   # replace the made-up numbers with your prices
python3 -m cost_checker.aws --region eu-west-1 us-east-1 --prices prices.json > inventory.csv
python3 -m cost_checker inventory.csv
```

Use credentials that are limited to [this read-only policy](iam-policy.json). The collector covers the regions you list (one price file applies to all of them): running instances, EBS volumes, Elastic IPs and application load balancers. EC2 does not report memory by default. Instances can be flagged as oversized only if the CloudWatch agent publishes `mem_used_percent` with just the `InstanceId` dimension.

## Thresholds

```bash
python3 -m cost_checker sample/inventory.csv --config sample/config.json
```

## Rules

The conditions below are the defaults.


| Finding | Condition | Estimated saving |
|---|---|---|
| Idle instance | peak CPU below 5% | full cost |
| Oversized instance | peak CPU and memory both below 40% | half the cost |
| Unattached volume or IP | not attached | full cost |
| Unused load balancer | zero requests | full cost |

## Limits

- The savings are rough estimates. "Half the cost" assumes one size down costs about half.
- A missing measurement is never treated as idle.
- Check how long the data covers: a monthly job can look idle for weeks.
- Nothing is changed or deleted; the tool only reports.

## Next steps

1. Run the collector against a real account.
2. Use a price file per region.

## Test

```bash
pip install -r requirements-aws.txt pytest
python -m pytest -q
```
