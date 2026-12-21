import logging
import time
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import uuid4

logger = logging.getLogger("route_weather.timing")
_trace = ContextVar("timing_trace", default=None)


@contextmanager
def stage(name):
    token = _trace.set(uuid4().hex[:12]) if _trace.get() is None else None
    started = time.monotonic()
    cpu_started = time.thread_time()
    outcome = "ok"
    try:
        yield
    except BaseException as error:
        outcome = type(error).__name__
        raise
    finally:
        logger.debug(
            "trace=%s stage=%s seconds=%.4f cpu_seconds=%.4f outcome=%s",
            _trace.get(),
            name,
            time.monotonic() - started,
            time.thread_time() - cpu_started,
            outcome,
        )
        if token is not None:
            _trace.reset(token)


def event(name, **fields):
    logger.debug("trace=%s event=%s fields=%s", _trace.get(), name, fields)
