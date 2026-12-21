import time
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps

from route_weather import config
from route_weather.errors import RequestTimeout

_deadline = ContextVar("request_deadline", default=None)


def remaining_seconds() -> float:
    deadline = _deadline.get()
    remaining = (
        deadline - time.monotonic()
        if deadline is not None
        else config.REQUEST_BUDGET_SECONDS
    )
    if remaining <= 0:
        raise RequestTimeout("request_timeout", "The request exceeded its time budget.")
    return remaining


def check_budget() -> None:
    remaining_seconds()


@contextmanager
def request_scope():
    existing = _deadline.get()
    token = None
    if existing is None:
        token = _deadline.set(time.monotonic() + config.REQUEST_BUDGET_SECONDS)
    try:
        check_budget()
        yield
        check_budget()
    finally:
        if token is not None:
            _deadline.reset(token)


def within_budget(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        with request_scope():
            return function(*args, **kwargs)

    return wrapped
