import html
from datetime import datetime

import requests

from config import IST, RECIPIENTS_FILE, TELEGRAM_BOT_TOKEN
from core.app_helpers import load_json, save_json

class TelegramNotifier:
    def __init__(self, bot_token=None):
        self.bot_token = bot_token or ""

    def send(self, chat_id, message):
        if not self.bot_token:
            return False, "Bot token not configured"
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML"
        }
        try:
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                return True, "Sent"
            return False, f"Telegram error: {resp.text}"
        except Exception as e:
            return False, str(e)

    def send_to_all(self, message, active_only=True):
        recipients = load_json(RECIPIENTS_FILE, [])
        results = []
        for r in recipients:
            if active_only and not r.get("active", True):
                continue
            ok, msg = self.send(r.get("chat_id"), message)
            results.append({
                "chat_id": r.get("chat_id"),
                "name": r.get("name", "Unknown"),
                "success": ok,
                "message": msg
            })
        return results


def load_recipients():
    return load_json(RECIPIENTS_FILE, [])

def save_recipients(recipients):
    save_json(RECIPIENTS_FILE, recipients)

def add_recipient(chat_id, name):
    recipients = load_recipients()
    if any(r["chat_id"] == chat_id for r in recipients):
        return False, "Recipient already exists"
    recipients.append({
        "chat_id": chat_id,
        "name": name,
        "active": True,
        "added_at": str(datetime.now())
    })
    save_recipients(recipients)
    return True, "Recipient added"

def remove_recipient(chat_id):
    recipients = load_recipients()
    recipients = [r for r in recipients if r["chat_id"] != chat_id]
    save_recipients(recipients)
    return True, "Recipient removed"

def toggle_recipient(chat_id, active):
    recipients = load_recipients()
    for r in recipients:
        if r["chat_id"] == chat_id:
            r["active"] = active
    save_recipients(recipients)
    return True, "Updated"

def format_signal_message(scan_results, wallet_summary, geopolitics_data, market_status):
    lines = []
    lines.append("<b>SMART ₹500 MARKET AGENT</b>")
    lines.append(f"Scan Time: {datetime.now(IST).strftime('%Y-%m-%d %H:%M:%S IST')}")
    lines.append(f"Market Status: {html.escape(str(market_status))}")
    sentiment = html.escape(str(geopolitics_data.get("sentiment", "Neutral")))
    score = html.escape(str(geopolitics_data.get("score", 0)))
    lines.append(f"Geo Sentiment: {sentiment} (Score: {score})")
    lines.append(
        f"💰 Cash: ₹{wallet_summary.get('cash', 0)} | "
        f"📈 Invested: ₹{wallet_summary.get('invested', 0)} | "
        f"💎 Gains: ₹{wallet_summary.get('gains', 0)}"
    )
    lines.append("")
    lines.append("<b>Signals:</b>")

    for r in scan_results:
        emoji = "🟢" if r["signal"] == "BUY CANDIDATE" else "🟡" if r["signal"] in ("WATCH", "WAIT") else "🔴"
        sym = html.escape(str(r.get("symbol", "")))
        sig = html.escape(str(r.get("signal", "")))
        lines.append(
            f"{emoji} {sym} | {sig} | ₹{r['price']} | "
            f"RSI {r['rsi']} | SL ₹{r['stop_loss']}"
        )
    lines.append("")
    lines.append("<i>Research signal only - Not financial advice</i>")
    return "\n".join(lines)