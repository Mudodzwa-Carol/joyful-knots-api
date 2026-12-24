"""A small sliding-window rate limiter, kept in memory.

For each client (by IP address) it remembers the times of their recent
requests in a queue. Old times fall off the front once they're outside the
window; if the queue is still full, the request is refused with 429.
"""
import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request


class RateLimiter:
    def __init__(self, limit, window_seconds):
        self.limit = limit
        self.window = window_seconds
        self._hits = defaultdict(deque)   # client -> times of their recent requests
        self._lock = Lock()               # FastAPI may run requests in parallel threads

    def check(self, client, now=None):
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = self._hits[client]
            while hits and hits[0] <= now - self.window:   # forget requests outside the window
                hits.popleft()
            if len(hits) >= self.limit:
                retry_after = int(hits[0] + self.window - now) + 1
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Please try again later.",
                    headers={"Retry-After": str(retry_after)},
                )
            hits.append(now)

    def reset(self):
        with self._lock:
            self._hits.clear()


def client_ip(request: Request):
    return request.client.host if request.client else "unknown"


# 5 login attempts per 15 minutes slows password guessing to a crawl.
login_limiter = RateLimiter(limit=5, window_seconds=15 * 60)
# 30 order lookups per minute is plenty for a real customer, too few to guess references.
lookup_limiter = RateLimiter(limit=30, window_seconds=60)


def limit_login(request: Request):
    login_limiter.check(client_ip(request))


def limit_lookup(request: Request):
    lookup_limiter.check(client_ip(request))
