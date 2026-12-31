# cloud-cost-checker

A small Python tool that reads a list of cloud resources and flags the ones that look idle, unused or oversized. It is a learning project: it reads a CSV file and does not connect to any cloud account.

## Run it

Python 3.10 or newer, no other packages.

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

## Rules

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

1. Read inventory and metrics from AWS with read-only access.
2. Let thresholds be set in a config file.

## Test

```bash
pip install pytest
python -m pytest -q
```
