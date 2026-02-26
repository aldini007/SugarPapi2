import subprocess
import re
from typing import Optional
from PyQt6.QtCore import QThread, pyqtSignal


def _run(cmd: list[str], timeout: int = 15) -> tuple[int, str, str]:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return result.returncode, result.stdout, result.stderr


def is_connected() -> bool:
    try:
        code, out, _ = _run(["nmcli", "-t", "-f", "STATE", "general"])
        return code == 0 and "connected" in out.lower()
    except Exception:
        return False


def current_network() -> Optional[str]:
    try:
        code, out, _ = _run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"])
        for line in out.splitlines():
            if line.startswith("yes:"):
                return line.split(":", 1)[1]
        return None
    except Exception:
        return None


def current_ip() -> Optional[str]:
    try:
        code, out, _ = _run(["hostname", "-I"])
        if code == 0:
            parts = out.strip().split()
            return parts[0] if parts else None
        return None
    except Exception:
        return None


def scan_networks() -> list[dict]:
    try:
        code, out, _ = _run(
            ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "yes"],
            timeout=20,
        )
        if code != 0:
            return []
        seen = set()
        networks = []
        for line in out.splitlines():
            parts = line.split(":")
            if len(parts) < 2:
                continue
            ssid = parts[0].strip()
            if not ssid or ssid in seen:
                continue
            seen.add(ssid)
            try:
                signal = int(parts[1]) if len(parts) > 1 else 0
            except ValueError:
                signal = 0
            secured = len(parts) > 2 and parts[2].strip() not in ("", "--")
            networks.append({"ssid": ssid, "signal": signal, "secured": secured})
        networks.sort(key=lambda n: n["signal"], reverse=True)
        return networks
    except Exception:
        return []


class ConnectWorker(QThread):
    success = pyqtSignal(str)  # connected ssid
    failure = pyqtSignal(str)  # error message

    def __init__(self, ssid: str, password: str, parent=None):
        super().__init__(parent)
        self._ssid = ssid
        self._password = password

    def run(self) -> None:
        try:
            cmd = ["nmcli", "dev", "wifi", "connect", self._ssid]
            if self._password:
                cmd += ["password", self._password]
            code, out, err = _run(cmd, timeout=30)
            if code == 0:
                self.success.emit(self._ssid)
            else:
                msg = err.strip() or out.strip() or "Connection failed."
                self.failure.emit(msg)
        except subprocess.TimeoutExpired:
            self.failure.emit("Connection timed out.")
        except Exception as e:
            self.failure.emit(str(e))


class ScanWorker(QThread):
    done = pyqtSignal(list)

    def run(self) -> None:
        self.done.emit(scan_networks())
