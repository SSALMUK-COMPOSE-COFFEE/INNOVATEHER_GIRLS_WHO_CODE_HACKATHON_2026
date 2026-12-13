from __future__ import annotations

import ipaddress
import threading
import time
from collections.abc import Callable

from fastapi import Request

from app.config import get_settings

_DAY = 86400


def client_bucket(request: Request) -> str:
    host = request.client.host if request.client else ""
    if get_settings().trust_proxy:
        host = request.headers.get("x-real-ip", "").strip() or host
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host or "unknown"
    if address.version == 6:
        if address.ipv4_mapped is not None:
            return str(address.ipv4_mapped)
        return str(ipaddress.ip_network(f"{address}/64", strict=False))
    return str(address)


class DailyLimiter:
    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._day = -1
        self._counts: dict[tuple[str, str], int] = {}
        self._totals: dict[str, int] = {}

    def reset(self) -> None:
        with self._lock:
            self._day = -1
            self._counts.clear()
            self._totals.clear()

    def take(self, kind: str, client: str, per_client: int, total: int) -> bool:
        with self._lock:
            day = int(self._clock() // _DAY)
            if day != self._day:
                self._day = day
                self._counts.clear()
                self._totals.clear()
            used = self._counts.get((kind, client), 0)
            used_total = self._totals.get(kind, 0)
            if per_client and used >= per_client:
                return False
            if total and used_total >= total:
                return False
            self._counts[(kind, client)] = used + 1
            self._totals[kind] = used_total + 1
            return True


limiter = DailyLimiter()


def allow(kind: str, request: Request) -> bool:
    settings = get_settings()
    if kind == "extract":
        per_client, total = settings.extract_per_client, settings.extract_total
    else:
        per_client, total = settings.report_per_client, settings.report_total
    return limiter.take(kind, client_bucket(request), per_client, total)
