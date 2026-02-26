import os
import shutil
import subprocess
import tarfile
import tempfile

import requests
from PyQt6.QtCore import QThread, pyqtSignal

import config

GITHUB_OWNER = "PLACEHOLDER_OWNER"  # replace with your GitHub username
GITHUB_REPO = "SugarPapi2"
API_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Files/dirs that must never be overwritten during an update
PROTECTED = {"config.json", "glucose.db"}


def _strip_v(tag: str) -> str:
    return tag.lstrip("v")


def _newer(remote: str, local: str) -> bool:
    try:
        r = tuple(int(x) for x in _strip_v(remote).split("."))
        l = tuple(int(x) for x in _strip_v(local).split("."))
        return r > l
    except ValueError:
        return False


class UpdateCheckWorker(QThread):
    update_available = pyqtSignal(str, str)  # (new_version, release_notes)
    up_to_date = pyqtSignal(str)             # (current_version)
    error = pyqtSignal(str)

    def run(self) -> None:
        local_version = config.get_version()
        try:
            resp = requests.get(API_URL, timeout=10, headers={"Accept": "application/vnd.github+json"})
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as e:
            self.error.emit(f"Could not reach GitHub: {e}")
            return

        tag = data.get("tag_name", "")
        notes = data.get("body", "No release notes.")
        if _newer(tag, local_version):
            self.update_available.emit(_strip_v(tag), notes)
        else:
            self.up_to_date.emit(local_version)


class UpdateDownloadWorker(QThread):
    progress = pyqtSignal(int)   # 0–100
    complete = pyqtSignal()
    error = pyqtSignal(str)

    def run(self) -> None:
        try:
            resp = requests.get(API_URL, timeout=10, headers={"Accept": "application/vnd.github+json"})
            resp.raise_for_status()
            data = resp.json()
            tarball_url = data["tarball_url"]
        except Exception as e:
            self.error.emit(f"Failed to fetch release info: {e}")
            return

        tmp_dir = tempfile.mkdtemp(prefix="sugarpapi_update_")
        archive_path = os.path.join(tmp_dir, "update.tar.gz")

        try:
            # Download with streaming progress
            dl = requests.get(tarball_url, stream=True, timeout=60)
            dl.raise_for_status()
            total = int(dl.headers.get("content-length", 0))
            downloaded = 0
            with open(archive_path, "wb") as f:
                for chunk in dl.iter_content(chunk_size=8192):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        self.progress.emit(int(downloaded / total * 70))  # 0–70% = download

            # Extract
            self.progress.emit(72)
            extract_dir = os.path.join(tmp_dir, "extracted")
            os.makedirs(extract_dir)
            with tarfile.open(archive_path, "r:gz") as tar:
                tar.extractall(extract_dir)

            # GitHub tarballs wrap everything in a single top-level dir
            entries = os.listdir(extract_dir)
            source_dir = os.path.join(extract_dir, entries[0]) if len(entries) == 1 else extract_dir

            # Copy new files — skip protected files
            self.progress.emit(80)
            for root, dirs, files in os.walk(source_dir):
                rel_root = os.path.relpath(root, source_dir)
                dest_root = os.path.join(APP_DIR, rel_root)
                os.makedirs(dest_root, exist_ok=True)
                for filename in files:
                    if filename in PROTECTED:
                        continue
                    src = os.path.join(root, filename)
                    dst = os.path.join(dest_root, filename)
                    shutil.copy2(src, dst)

            # Re-install dependencies
            self.progress.emit(90)
            req_file = os.path.join(APP_DIR, "requirements.txt")
            if os.path.exists(req_file):
                subprocess.run(
                    ["pip", "install", "-r", req_file, "--quiet"],
                    check=True,
                    timeout=120,
                )

            self.progress.emit(100)
            self.complete.emit()

            # Restart via systemd (if running as a service)
            subprocess.Popen(["systemctl", "restart", "sugarpapi"])

        except Exception as e:
            self.error.emit(f"Update failed: {e}")
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
