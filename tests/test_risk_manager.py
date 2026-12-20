"""Tests for core.risk_manager."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.risk_manager import calculate_position_size, check_exposure


def test_position_size_basic():
    qty, investment, risk = calculate_position_size(10000, 1.0, 100.0, 95.0)
    assert qty > 0
    assert investment > 0
    assert risk > 0


def test_position_size_invalid_entry():
    assert calculate_position_size(10000, 1.0, 0, 95.0) == (0, 0.0, 0.0)


def test_position_size_entry_below_stop_loss():
    assert calculate_position_size(10000, 1.0, 90.0, 95.0) == (0, 0.0, 0.0)


def test_position_size_no_cash():
    assert calculate_position_size(0, 1.0, 100.0, 95.0) == (0, 0.0, 0.0)


def test_position_size_zero_loss_per_share():
    # stop loss equal to entry
    assert calculate_position_size(10000, 1.0, 100.0, 100.0) == (0, 0.0, 0.0)


def test_check_exposure_under_limit():
    ok, exposure = check_exposure(100, 50, 1000, max_percent=20.0)
    assert ok is True
    assert exposure <= 20.0


def test_check_exposure_over_limit():
    ok, exposure = check_exposure(500, 600, 1000, max_percent=20.0)
    assert ok is False
    assert exposure > 20.0


def test_check_exposure_zero_portfolio():
    ok, exposure = check_exposure(500, 100, 0, max_percent=20.0)
    assert ok is False
    assert exposure == 0.0
