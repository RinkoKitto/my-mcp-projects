"""Unified thread-safe execution & permission lifecycle gate."""
from threading import Lock

from desktop import Denied, UNAVAILABLE, accessible


class ExecutionGate:
    """Single source of truth for a capability's session permission and run lock."""

    def __init__(self, deny_message: str, revoke_message: str = "授权已暂停或撤销，操作已中止。"):
        self.deny_message = deny_message
        self.revoke_message = revoke_message
        self._lock = Lock()
        self.busy = Lock()
        self.enabled = False
        self.stopped = False
        self.generation = 0
        self.on_change = None

    def _notify(self):
        cb = self.on_change
        if cb:
            try:
                cb()
            except Exception:
                pass

    def permit(self, enabled: bool) -> None:
        with self._lock:
            self.enabled = bool(enabled) and not self.stopped
            self.generation += 1
        self._notify()

    def cancel_all(self) -> None:
        with self._lock:
            self.enabled = False
            self.generation += 1
        self._notify()

    def mark_stopped(self) -> None:
        with self._lock:
            self.stopped = True
            self.enabled = False
            self.generation += 1
        self._notify()

    def begin(self) -> int:
        with self._lock:
            if self.stopped or not self.enabled:
                raise Denied(self.deny_message)
            gen = self.generation
        if not accessible():
            raise Denied(UNAVAILABLE)
        return gen

    def check(self, gen: int) -> None:
        with self._lock:
            if self.stopped or not self.enabled or self.generation != gen:
                raise Denied(self.revoke_message)
        if not accessible():
            raise Denied(UNAVAILABLE)
