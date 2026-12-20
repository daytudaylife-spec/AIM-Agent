"""Tests for core.notifications."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import json
import tempfile
import core.notifications as notifications


def test_format_signal_message():
    msg = notifications.format_signal_message(
        scan_results=[
            {"symbol": "RELIANCE.NS", "signal": "BUY CANDIDATE", "price": 150.0, "rsi": 28.5, "stop_loss": 140.0},
            {"symbol": "IDEA.NS", "signal": "WAIT", "price": 12.0, "rsi": 55.0, "stop_loss": 10.0},
        ],
        wallet_summary={"cash": 1000.0, "invested": 300.0, "gains": 50.0},
        geopolitics_data={"sentiment": "Bullish", "score": 5},
        market_status="OPEN"
    )
    assert "SMART ₹500 MARKET AGENT" in msg
    assert "RELIANCE.NS" in msg
    assert "IDEA.NS" in msg
    assert "🟢" in msg
    assert "🟡" in msg
    assert "Market Status: OPEN" in msg
    assert "Geo Sentiment: Bullish (Score: 5)" in msg


def test_load_save_recipients(tmp_path, monkeypatch):
    temp_file = tmp_path / "recipients.json"
    monkeypatch.setattr(notifications, "RECIPIENTS_FILE", temp_file)

    notifications.save_recipients([{"chat_id": "123", "name": "Test", "active": True}])
    loaded = notifications.load_recipients()
    assert len(loaded) == 1
    assert loaded[0]["chat_id"] == "123"
    assert loaded[0]["name"] == "Test"
    assert loaded[0]["active"] is True


def test_add_recipient(tmp_path, monkeypatch):
    temp_file = tmp_path / "recipients.json"
    monkeypatch.setattr(notifications, "RECIPIENTS_FILE", temp_file)

    ok, msg = notifications.add_recipient("123", "Test User")
    assert ok is True
    recipients = notifications.load_recipients()
    assert len(recipients) == 1
    assert recipients[0]["name"] == "Test User"

    # Duplicate should fail
    ok2, msg2 = notifications.add_recipient("123", "Test User")
    assert ok2 is False


def test_remove_recipient(tmp_path, monkeypatch):
    temp_file = tmp_path / "recipients.json"
    monkeypatch.setattr(notifications, "RECIPIENTS_FILE", temp_file)
    notifications.add_recipient("123", "Test User")
    notifications.add_recipient("456", "Other User")

    ok, msg = notifications.remove_recipient("123")
    assert ok is True
    recipients = notifications.load_recipients()
    assert len(recipients) == 1
    assert recipients[0]["chat_id"] == "456"


def test_toggle_recipient(tmp_path, monkeypatch):
    temp_file = tmp_path / "recipients.json"
    monkeypatch.setattr(notifications, "RECIPIENTS_FILE", temp_file)
    notifications.add_recipient("123", "Test User")
    recipients = notifications.load_recipients()
    assert recipients[0]["active"] is True

    ok, msg = notifications.toggle_recipient("123", False)
    assert ok is True
    recipients = notifications.load_recipients()
    assert recipients[0]["active"] is False

    ok2, msg2 = notifications.toggle_recipient("123", True)
    assert ok2 is True
    recipients = notifications.load_recipients()
    assert recipients[0]["active"] is True


def test_telegram_notifier_no_token():
    notifier = notifications.TelegramNotifier(bot_token=None)
    ok, msg = notifier.send("123", "test")
    assert ok is False
    assert "Bot token not configured" in msg


def test_telegram_notifier_send_to_all_no_recipients(tmp_path, monkeypatch):
    temp_file = tmp_path / "recipients.json"
    monkeypatch.setattr(notifications, "RECIPIENTS_FILE", temp_file)
    notifications.save_recipients([])

    notifier = notifications.TelegramNotifier(bot_token="123456:ABC")
    results = notifier.send_to_all("Hello")
    assert results == []
