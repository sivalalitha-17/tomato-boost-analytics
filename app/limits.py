"""Simple request limits, because /api/ask is public and every question costs money. Kept in memory, per process."""
import os
import threading
import time
from collections import defaultdict, deque

PER_MINUTE = int(os.environ.get("ASK_PER_MINUTE", "30"))    # per visitor
PER_DAY = int(os.environ.get("ASK_PER_DAY", "1000"))        # everyone together
_lock = threading.Lock()
_visitor = defaultdict(deque)
_day = deque()


def allow(visitor):
    """Return None if the request may go ahead, or a message explaining why not."""
    now = time.monotonic()
    with _lock:
        while _day and now - _day[0] > 86400:
            _day.popleft()
        for k in [k for k, q in _visitor.items() if now - q[-1] > 60]:
            del _visitor[k]
        recent = _visitor[visitor]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= PER_MINUTE:
            return "Too many questions in the last minute. Please wait a moment and try again."
        if len(_day) >= PER_DAY:
            if not recent:
                del _visitor[visitor]
            return "The analyst has reached its daily question limit. Please try again tomorrow."
        recent.append(now)
        _day.append(now)
    return None
