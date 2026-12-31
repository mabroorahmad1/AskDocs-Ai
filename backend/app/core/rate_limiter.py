import time
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from fastapi import Request

from app.shared.errors import RateLimitError


class SlidingWindowRateLimiter:
    """In-memory sliding window rate limiter per client IP or key."""

    def __init__(self, max_requests: int = 10, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        # key -> list of float timestamps (epoch seconds)
        self._requests: dict[str, list[float]] = defaultdict(list)

    def _get_client_key(self, request: Request, key_prefix: str = "") -> str:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            ip = forwarded.split(",")[0].strip()
        elif request.client and request.client.host:
            ip = request.client.host
        else:
            ip = "127.0.0.1"
        return f"{key_prefix}:{ip}" if key_prefix else ip

    def check(self, key: str) -> None:
        now = time.time()
        cutoff = now - self.window_seconds

        timestamps = self._requests[key]
        # Remove timestamps older than the sliding window
        valid_timestamps = [t for t in timestamps if t > cutoff]
        self._requests[key] = valid_timestamps

        if len(valid_timestamps) >= self.max_requests:
            oldest = valid_timestamps[0]
            retry_after = max(1, int(self.window_seconds - (now - oldest)))
            raise RateLimitError(
                message=(
                    f"Too many requests. Please wait {retry_after} seconds before trying again."
                ),
                retry_after=retry_after,
            )

        self._requests[key].append(now)

    def reset(self) -> None:
        """Clear all recorded requests (useful for tests)."""
        self._requests.clear()


# Global limiter for Auth operations (e.g. login, register, change password: 10 per minute)
auth_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)

# Global limiter for Question operations (10 per minute per user)
question_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)


def limit_auth_requests(key_prefix: str = "auth") -> Callable[[Request], Any]:
    async def dependency(request: Request) -> None:
        key = auth_limiter._get_client_key(request, key_prefix=key_prefix)
        auth_limiter.check(key)

    return dependency
