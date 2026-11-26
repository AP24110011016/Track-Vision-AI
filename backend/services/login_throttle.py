"""
Brute-force protection for the login endpoint.

After LOGIN_MAX_ATTEMPTS failed logins for the same email from the same IP address within
LOGIN_WINDOW_MINUTES, further attempts are refused with HTTP 429 until the oldest failure
leaves the window. A successful login clears the counter.

Kept in memory on purpose (simple, no extra table): it resets when the server restarts and
is counted per process. That is fine for this single-process Flask app; a deployment with
several servers would keep the counters in MySQL or Redis instead.
"""
import threading
import time

_failures = {}          # (ip, email) -> list of failure timestamps (seconds)
_lock = threading.Lock()


def _recent(key, window_seconds, now):
    """Failure times still inside the window (older ones are dropped)."""
    times = [t for t in _failures.get(key, []) if now - t < window_seconds]
    if times:
        _failures[key] = times
    else:
        _failures.pop(key, None)
    return times


def seconds_until_allowed(ip, email, max_attempts, window_minutes):
    """0 if this login may be tried now, otherwise how many seconds to wait."""
    window = window_minutes * 60
    now = time.monotonic()
    with _lock:
        times = _recent((ip, email), window, now)
        if len(times) < max_attempts:
            return 0
        return int(window - (now - times[0])) + 1


def record_failure(ip, email):
    with _lock:
        _failures.setdefault((ip, email), []).append(time.monotonic())


def clear(ip, email):
    with _lock:
        _failures.pop((ip, email), None)


def reset_all():
    """Forget every counter (used by the tests)."""
    with _lock:
        _failures.clear()
