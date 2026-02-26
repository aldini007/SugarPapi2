import time
from PyQt6.QtCore import QThread, pyqtSignal
from pydexcom import Dexcom, errors as dexcom_errors
from services import glucose_storage

POLL_INTERVAL_SECONDS = 300  # 5 minutes


class GlucoseService(QThread):
    glucose_updated = pyqtSignal(int, str, int)  # (value, trend_description, timestamp)
    error = pyqtSignal(str)

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._running = False
        self._dexcom: Dexcom | None = None

    def update_config(self, cfg: dict) -> None:
        self._cfg = cfg
        self._dexcom = None  # force reconnect on next poll

    def _connect(self) -> bool:
        d = self._cfg["dexcom"]
        if not d["username"] or not d["password"]:
            self.error.emit("Dexcom credentials not configured.")
            return False
        try:
            self._dexcom = Dexcom(
                username=d["username"],
                password=d["password"],
                ous=d["server"] != "US",
            )
            return True
        except dexcom_errors.AccountError:
            self.error.emit("Invalid Dexcom username or password.")
            return False
        except Exception as e:
            self.error.emit(f"Dexcom connection error: {e}")
            return False

    def _backfill(self) -> None:
        try:
            readings = self._dexcom.get_glucose_readings(minutes=2880, max_count=576)
            if readings:
                glucose_storage.backfill(readings)
        except Exception:
            pass  # best-effort; non-fatal

    def _poll(self) -> None:
        if self._dexcom is None:
            if not self._connect():
                return
            self._backfill()

        try:
            reading = self._dexcom.get_current_glucose_reading()
            if reading is None:
                self.error.emit("No current glucose reading available.")
                return
            ts = int(reading.time.timestamp())
            glucose_storage.insert(ts, reading.value, reading.trend_description)
            self.glucose_updated.emit(reading.value, reading.trend_description, ts)
        except dexcom_errors.SessionError:
            self._dexcom = None  # session expired — reconnect next poll
            self.error.emit("Dexcom session expired, reconnecting…")
        except Exception as e:
            self.error.emit(f"Polling error: {e}")

    def run(self) -> None:
        self._running = True
        while self._running:
            self._poll()
            # Sleep in 1-second increments so stop() is responsive
            for _ in range(POLL_INTERVAL_SECONDS):
                if not self._running:
                    break
                time.sleep(1)

    def stop(self) -> None:
        self._running = False
        self.wait()
