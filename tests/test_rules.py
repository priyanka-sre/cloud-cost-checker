from pathlib import Path

import pytest

from cost_checker.__main__ import main
from cost_checker.rules import check, settings

SAMPLE = Path(__file__).parent.parent / "sample" / "inventory.csv"


def instance(cpu, mem):
    return {"id": "i-1", "type": "instance", "monthly_cost": "100", "cpu_max": cpu, "mem_max": mem}


def test_idle_instance_saves_its_whole_cost():
    assert check(instance("2", "90")).monthly_saving == 100


def test_oversized_needs_low_cpu_and_low_memory():
    assert check(instance("20", "30")).monthly_saving == 50
    assert check(instance("20", "80")) is None
    assert check(instance("20", "")) is None


def test_missing_cpu_data_is_not_called_idle():
    assert check(instance("", "")) is None


def test_bad_input_is_rejected():
    with pytest.raises(ValueError):
        check(instance("-1", "10"))
    with pytest.raises(ValueError):
        check({"id": "x", "type": "queue", "monthly_cost": "1"})


def test_sample_report(capsys):
    assert main([str(SAMPLE)]) == 0
    assert "5 findings, estimated monthly saving: 327.00" in capsys.readouterr().out


def test_missing_file_fails(capsys):
    assert main(["no-such-file.csv"]) == 1
    assert "error:" in capsys.readouterr().err


def test_config_changes_the_result_and_rejects_mistakes():
    assert check(instance("4", "90"), settings({"idle_cpu_max": 3})) is None
    with pytest.raises(ValueError):
        settings({"idle_cpu": 3})
    with pytest.raises(ValueError):
        settings({"rightsize_saving": 2})
