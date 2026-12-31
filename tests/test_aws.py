"""Stubber checks each simulated reply against the AWS service model."""
from datetime import datetime, timedelta, timezone

import boto3
from botocore.stub import ANY, Stubber

from cost_checker.aws import collect
from cost_checker.rules import check

NOW = datetime(2026, 1, 31, tzinfo=timezone.utc)
OLD = NOW - timedelta(days=90)


def client(name):
    return boto3.client(name, region_name="eu-west-1",
                        aws_access_key_id="test", aws_secret_access_key="test")


def metric_request(namespace, metric, dimension, value, statistic):
    return {"Namespace": namespace, "MetricName": metric,
            "Dimensions": [{"Name": dimension, "Value": value}],
            "StartTime": ANY, "EndTime": ANY, "Period": 3600, "Statistics": [statistic]}


def test_collect_builds_rows_the_rules_understand():
    ec2, elbv2, cloudwatch = client("ec2"), client("elbv2"), client("cloudwatch")
    stubs = [Stubber(ec2), Stubber(elbv2), Stubber(cloudwatch)]
    ec2_stub, elb_stub, cw_stub = stubs
    running = {"Name": "running"}
    ec2_stub.add_response("describe_instances", {"Reservations": [{"Instances": [
        {"InstanceId": "i-idle", "InstanceType": "m5.large", "State": running, "LaunchTime": OLD},
        {"InstanceId": "i-new", "InstanceType": "m5.large", "State": running, "LaunchTime": NOW},
    ]}]})
    cw_stub.add_response(
        "get_metric_statistics", {"Datapoints": [{"Maximum": 1.5}, {"Maximum": 3.0}]},
        metric_request("AWS/EC2", "CPUUtilization", "InstanceId", "i-idle", "Maximum"))
    cw_stub.add_response(
        "get_metric_statistics", {"Datapoints": [{"Maximum": 20.0}]},
        metric_request("CWAgent", "mem_used_percent", "InstanceId", "i-idle", "Maximum"))
    ec2_stub.add_response("describe_volumes", {"Volumes": [
        {"VolumeId": "vol-1", "VolumeType": "gp3", "Size": 100, "State": "available"},
        {"VolumeId": "vol-2", "VolumeType": "unpriced", "Size": 10, "State": "in-use"},
    ]})
    ec2_stub.add_response("describe_addresses", {"Addresses": [
        {"AllocationId": "eipalloc-1", "PublicIp": "192.0.2.1"}]})
    elb_stub.add_response("describe_load_balancers", {"LoadBalancers": [{
        "LoadBalancerName": "old-lb", "Type": "application", "CreatedTime": OLD,
        "LoadBalancerArn": "arn:aws:elasticloadbalancing:eu-west-1:000000000000:loadbalancer/app/old-lb/abc"}]})
    cw_stub.add_response(
        "get_metric_statistics", {"Datapoints": []},
        metric_request("AWS/ApplicationELB", "RequestCount", "LoadBalancer", "app/old-lb/abc", "Sum"))
    for stub in stubs:
        stub.activate()

    prices = {"instance": {"m5.large": 80}, "volume_gb": {"gp3": 0.1}, "ip": 4, "load_balancer": 20}
    rows, skipped = collect(ec2, elbv2, cloudwatch, prices, 14, NOW)

    for stub in stubs:
        stub.assert_no_pending_responses()
    assert rows[0]["mem_max"] == 20.0
    text_rows = [{key: str(value) for key, value in row.items()} for row in rows]
    assert [check(row).resource_id for row in text_rows] == ["i-idle", "vol-1", "eipalloc-1", "old-lb"]
    assert skipped == ["i-new: started less than 14 days ago", "vol-2: no price"]
