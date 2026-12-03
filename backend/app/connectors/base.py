"""Общий интерфейс коннектора магазина."""
from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any


class ConnectorError(Exception):
    """Ошибка, которую нужно показать пользователю (неверные ключи, недоступный сайт)."""


class TransientError(ConnectorError):
    """Временная ошибка (таймаут, 429, 5xx) - операцию можно повторить."""


@dataclass
class RemoteProduct:
    external_id: str
    parent_id: str | None
    kind: str
    sku: str
    name: str
    price: float | None
    stock: int | None
    status: str | None = None


@dataclass
class Update:
    key: int                 # id строки RunItem
    external_id: str
    parent_id: str | None
    price: float | None = None
    stock: int | None = None


@dataclass
class Create:
    key: int
    sku: str
    name: str
    price: float | None
    stock: int | None


@dataclass
class Result:
    ok: bool
    message: str | None = None
    external_id: str | None = None


class BaseConnector:
    supports_create = False

    def test(self) -> dict[str, Any]:
        raise NotImplementedError

    def fetch_products(self) -> Iterator[RemoteProduct]:
        raise NotImplementedError

    def update(self, updates: list[Update]) -> dict[int, Result]:
        raise NotImplementedError

    def create(self, items: list[Create]) -> dict[int, Result]:
        raise ConnectorError("Создание товаров не поддерживается для этого типа магазина")

    def delete(self, external_ids: list[str]) -> None:
        raise ConnectorError("Удаление не поддерживается")

    def close(self) -> None:
        pass


def with_retry(fn: Callable, *args, attempts: int = 4, base_delay: float = 1.0, **kwargs):
    """Повтор при временных ошибках с экспоненциальной задержкой 1, 2, 4 с."""
    for i in range(attempts):
        try:
            return fn(*args, **kwargs)
        except TransientError:
            if i == attempts - 1:
                raise
            time.sleep(base_delay * (2 ** i))
