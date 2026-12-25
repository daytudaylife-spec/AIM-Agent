import threading
from datetime import datetime, timedelta

from config import GEOPOLITICS_REFRESH_MINUTES, IST, SCAN_INTERVAL_MINUTES
from core.geopolitics import refresh_geopolitics
from core.market_data import get_next_nse_open, is_market_open
from core.market_discovery import load_premarket_plan


class AutoScanner:
    """
    Background autonomous daemon thread:
    1. Refreshes geopolitics sentiment regularly.
    2. Scans eligible watchlist assets at the configured interval.
    3. Runs an immediate initial cycle upon start when eligible markets are open.
    """

    def __init__(self, scan_callback, interval_minutes=15, scan_mode="active_markets"):
        self.scan_callback = scan_callback
        self.interval_seconds = max(60, int(interval_minutes) * 60)
        self.scan_mode = scan_mode
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()
        self.last_scan_time = None
        self.last_geo_refresh = None
        self.scans_completed = 0
        self.last_error = None
        self.is_running = False

    def configure(self, interval_minutes=None, scan_mode=None):
        with self._lock:
            if interval_minutes is not None:
                self.interval_seconds = max(60, int(interval_minutes) * 60)
            if scan_mode is not None:
                self.scan_mode = scan_mode

    def start(self):
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._stop.clear()
                self._thread = threading.Thread(
                    target=self._loop, name="aim-agent-autoscanner", daemon=True
                )
                self.is_running = True
                self._thread.start()

    def stop(self):
        self._stop.set()
        self.is_running = False
        thread = self._thread
        if thread and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=5)
        self._thread = None

    def is_alive(self):
        """Return True if the background thread is running."""
        return bool(self._thread and self._thread.is_alive() and not self._stop.is_set())

    def get_status(self):
        now = datetime.now(IST)
        next_scan_in_sec = None
        if self.is_alive():
            if self.last_scan_time is None:
                next_scan_in_sec = 0
            else:
                elapsed = (now - self.last_scan_time).total_seconds()
                next_scan_in_sec = max(0, int(self.interval_seconds - elapsed))
        return {
            "running": self.is_alive(),
            "interval_minutes": int(self.interval_seconds // 60),
            "scan_mode": self.scan_mode,
            "last_scan_time": self.last_scan_time.isoformat() if self.last_scan_time else None,
            "next_scan_in_seconds": next_scan_in_sec,
            "scans_completed": self.scans_completed,
            "last_error": self.last_error,
        }

    def _should_attempt_scan(self, now):
        if self.scan_mode == "nse_only" and not is_market_open(now=now):
            # Allow a holiday/off-hours prep run when no gameplan is staged for the next open session
            plan = load_premarket_plan()
            next_open = get_next_nse_open(now=now).isoformat()
            if plan.get("next_open_ist") == next_open and plan.get("suggestions"):
                return False
        if self.last_scan_time is None:
            return True
        return (now - self.last_scan_time).total_seconds() >= self.interval_seconds

    def _loop(self):
        while not self._stop.is_set():
            try:
                now = datetime.now(IST)

                if (
                    self.last_geo_refresh is None
                    or (now - self.last_geo_refresh).total_seconds()
                    >= GEOPOLITICS_REFRESH_MINUTES * 60
                ):
                    try:
                        refresh_geopolitics()
                        self.last_geo_refresh = now
                    except Exception as e:
                        self.last_error = f"Geo refresh error: {e}"

                if self._should_attempt_scan(now):
                    try:
                        self.scan_callback()
                        self.last_scan_time = now
                        self.scans_completed += 1
                        self.last_error = None
                    except Exception as e:
                        self.last_error = f"Scan error: {e}"
                        # Back off at least one check window to avoid rapid retry storms
                        self.last_scan_time = now - timedelta(
                            seconds=max(0, self.interval_seconds - 120)
                        )
            except Exception as e:
                self.last_error = f"Scheduler error: {e}"

            self._stop.wait(15)
