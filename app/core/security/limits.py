from __future__ import annotations

from dataclasses import dataclass, field
from time import monotonic


class RateLimitExceededError(RuntimeError):
    pass


class UploadTooLargeError(RuntimeError):
    pass


@dataclass(slots=True)
class FixedWindowRateLimiter:
    max_requests: int
    window_seconds: float
    _buckets: dict[str, tuple[float, int]] = field(default_factory=dict)

    def allow(self, key: str) -> bool:
        now = monotonic()
        start, count = self._buckets.get(key, (now, 0))
        if now - start >= self.window_seconds:
            self._buckets[key] = (now, 1)
            return True
        if count >= self.max_requests:
            return False
        self._buckets[key] = (start, count + 1)
        return True

    def check(self, key: str) -> None:
        if not self.allow(key):
            raise RateLimitExceededError(
                f"Rate limit excedido para {key}: {self.max_requests}/{self.window_seconds}s."
            )


def enforce_upload_size(size_bytes: int, max_size_bytes: int) -> None:
    if size_bytes > max_size_bytes:
        raise UploadTooLargeError(
            f"Upload excede limite: {size_bytes} bytes > {max_size_bytes} bytes."
        )


__all__ = [
    "FixedWindowRateLimiter",
    "RateLimitExceededError",
    "UploadTooLargeError",
    "enforce_upload_size",
]
