"""
Standalone Headless Worker for 24/7 Autonomous AIM-Agent execution.
Runs without Streamlit or browser tabs using the shared SQLite + JSON ledger.

Usage:
  python -m core.worker --interval 15 --mode active_markets
  python -m core.worker --once
"""
import argparse
import signal
import sys
import time

from core.app_helpers import load_settings, record_notification, save_settings
from core.scan_service import get_shared_runtime


def main(argv=None):
    parser = argparse.ArgumentParser(description="AIM-Agent Headless Autonomous Worker")
    parser.add_argument("--interval", type=int, default=None, help="Scan interval in minutes")
    parser.add_argument(
        "--mode",
        choices=["active_markets", "all_24_7", "nse_only"],
        default=None,
        help="Market scanning mode",
    )
    parser.add_argument("--once", action="store_true", help="Run a single scan cycle and exit")
    args = parser.parse_args(argv)

    settings = load_settings()
    if args.interval is not None:
        settings["scan_interval_minutes"] = max(1, int(args.interval))
    if args.mode is not None:
        settings["scan_mode"] = args.mode
    if args.interval is not None or args.mode is not None:
        save_settings(settings)

    interval_minutes = int(settings.get("scan_interval_minutes", 15))
    scan_mode = settings.get("scan_mode", "active_markets")

    engine, scan_service = get_shared_runtime()

    if args.once:
        results, _ = scan_service.run_scan_cycle(auto_trade=None, respect_market_hours=False)
        print(f"Scan cycle complete: {len(results)} assets analyzed.")
        return 0

    running = True

    def _handle_stop(signum, frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _handle_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_stop)

    record_notification(
        f"Headless Worker started (every {interval_minutes}m, mode: {scan_mode}).",
        kind="success",
    )
    print(f"[AIM-Agent Worker] Running every {interval_minutes} min (mode={scan_mode}). Ctrl+C to stop.")

    while running:
        try:
            cur_settings = load_settings()
            interval_minutes = int(cur_settings.get("scan_interval_minutes", interval_minutes))
            results, _ = scan_service.run_scan_cycle(auto_trade=None, respect_market_hours=True)
            print(f"[AIM-Agent Worker] Cycle done: {len(results)} assets analyzed.")
        except Exception as exc:
            print(f"[AIM-Agent Worker] Error: {exc}", file=sys.stderr)

        sleep_sec = max(60, interval_minutes * 60)
        for _ in range(sleep_sec // 5):
            if not running:
                break
            time.sleep(5)

    record_notification("Headless Worker stopped.", kind="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
