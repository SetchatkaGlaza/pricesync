"""Фабрика коннекторов по типу магазина."""
from __future__ import annotations

from ..config import settings
from .base import BaseConnector, ConnectorError
from .opencart import OpenCartConnector
from .woocommerce import WooCommerceConnector

STORE_TYPES = {
    "demo": "WooCommerce · REST API v3",
    "woocommerce": "WooCommerce (WordPress)",
    "opencart": "OpenCart (прямое подключение к БД)",
}


def get_connector(store) -> BaseConnector:
    cfg = store.config or {}
    if store.type == "demo":
        return WooCommerceConnector(settings.internal_base_url + "/mock/woo", cfg.get("consumer_key", "ck_demo"),
                                    cfg.get("consumer_secret", "cs_demo"))
    if store.type == "woocommerce":
        return WooCommerceConnector(cfg.get("url", ""), cfg.get("consumer_key", ""), cfg.get("consumer_secret", ""),
                                    verify_ssl=bool(cfg.get("verify_ssl", True)))
    if store.type == "opencart":
        return OpenCartConnector(cfg.get("db_url", ""), cfg.get("table_prefix", "oc_"),
                                 int(cfg.get("language_id", 1) or 1), cfg.get("match_field", "sku"))
    raise ConnectorError(f"Неизвестный тип магазина: {store.type}")
