import os
import subprocess
import time
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Optional, Callable

from config import GIT_DIR, REPO_PATH, STATE_FILE, CHECK_INTERVAL_SECONDS, DEBOUNCE_DELAY_SECONDS, MAX_QUEUE_SIZE, BATCH_FLUSH_INTERVAL


@dataclass
class CommitInfo:
    hash: str
    message: str
    author: str
    timestamp: int


@dataclass
class PendingCommit:
    commit_hash: str
    commit_info: CommitInfo
    changed_files: list
    timestamp: float = field(default_factory=time.time)


class CommitQueue:
    def __init__(self, max_size: int = MAX_QUEUE_SIZE):
        self._queue = deque(maxlen=max_size)
        self._lock = threading.Lock()
        self._last_flush = time.time()

    def enqueue(self, pending_commit: PendingCommit):
        with self._lock:
            self._queue.append(pending_commit)
            count = len(self._queue)
            print(f"[Queue] 新提交入队，当前队列大小: {count}/{MAX_QUEUE_SIZE}")
            return count

    def flush(self) -> list:
        with self._lock:
            if not self._queue:
                return []

            items = list(self._queue)
            self._queue.clear()
            self._last_flush = time.time()
            return items

    def size(self) -> int:
        with self._lock:
            return len(self._queue)

    def should_flush(self, force: bool = False) -> bool:
        with self._lock:
            if not self._queue:
                return False

            if force:
                return True

            if time.time() - self._last_flush >= BATCH_FLUSH_INTERVAL:
                return True

            return False


class GitMonitor:
    def __init__(self, debounce_delay: int = DEBOUNCE_DELAY_SECONDS):
        self.last_commit_hash = self._load_last_commit()
        self.debounce_delay = debounce_delay
        self._last_detection_time = 0
        self._pending_hash = None
        self._is_debouncing = False
        self._debounce_timer: Optional[threading.Timer] = None

    def _load_last_commit(self) -> Optional[str]:
        if os.path.exists(STATE_FILE):
            with open(STATE_FILE, "r") as f:
                return f.read().strip()
        return None

    def _save_last_commit(self, commit_hash: str):
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, "w") as f:
            f.write(commit_hash)

    def _run_git_command(self, args: list, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args],
            cwd=REPO_PATH,
            capture_output=True,
            text=True,
            check=check,
        )

    def get_current_commit(self) -> Optional[str]:
        try:
            result = self._run_git_command(["rev-parse", "HEAD"])
            return result.stdout.strip()
        except subprocess.CalledProcessError:
            return None

    def get_commit_info(self, commit_hash: str) -> Optional[CommitInfo]:
        try:
            result = self._run_git_command(
                ["log", "-1", "--format=%H%n%s%n%an%n%at", commit_hash]
            )
            lines = result.stdout.strip().split("\n")
            if len(lines) >= 4:
                return CommitInfo(
                    hash=lines[0],
                    message=lines[1],
                    author=lines[2],
                    timestamp=int(lines[3]),
                )
            return None
        except subprocess.CalledProcessError:
            return None

    def get_changed_files(self, old_commit: str, new_commit: str) -> list:
        try:
            result = self._run_git_command(
                ["diff", "--name-only", f"{old_commit}..{new_commit}"]
            )
            files = result.stdout.strip().split("\n")
            return [f for f in files if f.strip()]
        except subprocess.CalledProcessError:
            return []

    def check_new_commit(self) -> Optional[dict]:
        current_commit = self.get_current_commit()
        if not current_commit:
            return None

        if self.last_commit_hash is None:
            self.last_commit_hash = current_commit
            self._save_last_commit(current_commit)
            return None

        if current_commit == self.last_commit_hash:
            return None

        changed_files = self.get_changed_files(self.last_commit_hash, current_commit)
        commit_info = self.get_commit_info(current_commit)

        return {
            "old_commit": self.last_commit_hash,
            "new_commit": current_commit,
            "commit_info": commit_info,
            "changed_files": changed_files,
        }

    def confirm_commit(self, commit_hash: str):
        if commit_hash != self.last_commit_hash:
            self.last_commit_hash = commit_hash
            self._save_last_commit(commit_hash)

    def _debounce_callback(self, callback: Callable, commit_data: dict):
        self._is_debouncing = False
        self._pending_hash = None
        print(f"[Monitor] 防抖完成，触发分析: {commit_data['new_commit'][:8]}")
        callback(commit_data)

    def detect_new_commit(self, callback: Callable) -> Optional[dict]:
        current_commit = self.get_current_commit()
        if not current_commit:
            return None

        if self.last_commit_hash is None:
            self.last_commit_hash = current_commit
            self._save_last_commit(current_commit)
            return None

        if current_commit == self.last_commit_hash:
            return None

        if self._is_debouncing and current_commit == self._pending_hash:
            return None

        commit_data = {
            "old_commit": self.last_commit_hash,
            "new_commit": current_commit,
            "commit_info": self.get_commit_info(current_commit),
            "changed_files": self.get_changed_files(self.last_commit_hash, current_commit),
        }

        if self._debounce_timer is not None:
            self._debounce_timer.cancel()

        self._is_debouncing = True
        self._pending_hash = current_commit

        self._debounce_timer = threading.Timer(
            self.debounce_delay,
            self._debounce_callback,
            args=[callback, commit_data]
        )
        self._debounce_timer.daemon = True
        self._debounce_timer.start()

        print(f"[Monitor] 检测到新提交，开始防抖 ({self.debounce_delay}秒): {current_commit[:8]}")

        return commit_data

    def watch(self, callback, interval: int = CHECK_INTERVAL_SECONDS):
        print(f"[Monitor] 开始监控仓库: {REPO_PATH}")
        print(f"[Monitor] 检查间隔: {interval} 秒")
        print(f"[Monitor] 防抖延迟: {self.debounce_delay} 秒")

        while True:
            try:
                self.detect_new_commit(callback)
            except Exception as e:
                print(f"[Monitor] 监控出错: {e}")

            time.sleep(interval)

    def cleanup(self):
        if self._debounce_timer is not None:
            self._debounce_timer.cancel()
            self._debounce_timer = None
