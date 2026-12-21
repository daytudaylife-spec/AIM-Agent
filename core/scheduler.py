import threading
import time
from datetime import datetime
from config import IST, SCAN_INTERVAL_MINUTES, GEOPOLITICS_REFRESH_MINUTES
from core.market_data import is_market_open
from core.geopolitics import refresh_geopolitics
from core.notifications import TelegramNotifier, load_recipients

class AutoScanner:
    """
    Background thread:
    1. Refreshes geopolitics before market opens / regularly.
    2. Scans markets every hour during NSE hours.
    3. Auto-trades if enabled (up to ₹500 debit per buy candidate).
    """
    def __init__(self, scan_callback, interval_minutes=60):
        self.scan_callback = scan_callback
        self.interval_seconds = interval_minutes * 60
        self._stop = threading.Event()
        self._thread = None
        self.last_scan_time = None
        self.last_geo_refresh = None
        self.is_running = False

    def start(self):
        if self._thread is None or not self._thread.is_alive():
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
            self.is_running = True

    def stop(self):
        self._stop.set()
        self.is_running = False
        if self._thread:
            self._thread.join(timeout=5)

    def is_alive(self):
        """Return True if the background thread is running."""
        return bool(self._thread and self._thread.is_alive())

    def _loop(self):
        while not self._stop.is_set():
            try:
                now = datetime.now(IST)

                # Refresh geopolitics regularly (especially before market open)
                if self.last_geo_refresh is None or (now - self.last_geo_refresh).total_seconds() >= GEOPOLITICS_REFRESH_MINUTES * 60:
                    try:
                        refresh_geopolitics()
                        self.last_geo_refresh = now
                    except Exception as e:
                        print(f"[Geo Refresh Error] {e}")

                # Scan market if open
                if is_market_open():
                    should_scan = False
                    if self.last_scan_time is None:
                        should_scan = True
                    else:
                        diff = (now - self.last_scan_time).total_seconds()
                        if diff >= self.interval_seconds:
                            should_scan = True

                    if should_scan:
                        self.scan_callback()
                        self.last_scan_time = now
            except Exception as e:
                print(f"[Scheduler Error] {e}")

            self._stop.wait(30)