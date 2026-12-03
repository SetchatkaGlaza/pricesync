"""Коннектор WooCommerce REST API v3.
HTTPS -> Basic Auth ключами ck_/cs_, HTTP (локальный WordPress) -> подпись OAuth 1.0a, как требует WooCommerce."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from collections.abc import Callable, Iterator
from urllib.parse import quote, urlencode, urlsplit

import httpx

from .base import BaseConnector, ConnectorError, Create, RemoteProduct, Result, TransientError, Update

# Фабрика HTTP-клиента (тесты подставляют TestClient приложения)
HTTP_CLIENT_FACTORY: Callable[[str], httpx.Client] | None = None

BATCH_SIZE = 100
FIELDS = "id,name,sku,type,status,regular_price,price,stock_quantity,manage_stock,parent_id,attributes"


def _num(v) -> float | None:
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _fmt_price(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))


def _pct(s: str) -> str:
    return quote(str(s), safe="~-._")


class WooCommerceConnector(BaseConnector):
    supports_create = True

    def __init__(self, url: str, consumer_key: str, consumer_secret: str, verify_ssl: bool = True, timeout: float = 60):
        if not url:
            raise ConnectorError("Не указан адрес сайта")
        self.base = url.rstrip("/") + "/wp-json/wc/v3"
        self.ck, self.cs = consumer_key.strip(), consumer_secret.strip()
        self.https = urlsplit(self.base).scheme == "https"
        if HTTP_CLIENT_FACTORY is not None:
            self.client = HTTP_CLIENT_FACTORY(self.base)
        else:
            self.client = httpx.Client(timeout=timeout, verify=verify_ssl, follow_redirects=True,
                                       headers={"User-Agent": "PriceSync/1.0"})

    # --- авторизация ---
    def _oauth_params(self, method: str, url: str, params: dict) -> dict:
        oauth = {
            "oauth_consumer_key": self.ck,
            "oauth_nonce": secrets.token_hex(8),
            "oauth_signature_method": "HMAC-SHA256",
            "oauth_timestamp": str(int(time.time())),
        }
        all_params = {**{k: str(v) for k, v in params.items()}, **oauth}
        norm = "&".join(f"{_pct(k)}={_pct(v)}" for k, v in sorted(all_params.items()))
        base_str = "&".join([method.upper(), _pct(url), _pct(norm)])
        sig = hmac.new(f"{self.cs}&".encode(), base_str.encode(), hashlib.sha256).digest()
        oauth["oauth_signature"] = base64.b64encode(sig).decode()
        return oauth

    def _request(self, method: str, path: str, params: dict | None = None, json: dict | None = None) -> httpx.Response:
        url = self.base + path
        params = dict(params or {})
        headers = {}
        if self.https:
            token = base64.b64encode(f"{self.ck}:{self.cs}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
        else:
            params.update(self._oauth_params(method, url, params))
        try:
            r = self.client.request(method, url + ("?" + urlencode(params) if params else ""), json=json, headers=headers)
        except (httpx.TimeoutException, httpx.TransportError) as e:
            raise TransientError(f"Сайт не отвечает: {e}") from e
        if r.status_code in (429, 500, 502, 503, 504):
            raise TransientError(f"Сайт вернул {r.status_code}, повторяем")
        if r.status_code in (401, 403):
            raise ConnectorError("Доступ запрещен: проверьте ключи REST API WooCommerce (права Read/Write)")
        if r.status_code == 404:
            raise ConnectorError("REST API WooCommerce не найден: проверьте адрес сайта и постоянные ссылки WordPress")
        if r.status_code >= 400:
            try:
                msg = r.json().get("message")
            except Exception:
                msg = r.text[:200]
            raise ConnectorError(f"Ошибка WooCommerce {r.status_code}: {msg}")
        return r

    # --- API ---
    def test(self) -> dict:
        r = self._request("GET", "/products", {"per_page": 1, "_fields": "id"})
        return {"ok": True, "products_total": int(r.headers.get("X-WP-Total", 0)), "api": self.base}

    def _paged(self, path: str, extra: dict | None = None) -> Iterator[dict]:
        page = 1
        while True:
            r = self._request("GET", path, {"per_page": 100, "page": page, "_fields": FIELDS, **(extra or {})})
            items = r.json()
            yield from items
            total_pages = int(r.headers.get("X-WP-TotalPages", 1) or 1)
            if page >= total_pages or not items:
                break
            page += 1

    def fetch_products(self) -> Iterator[RemoteProduct]:
        for p in self._paged("/products", {"status": "any"}):
            kind = p.get("type", "simple")
            yield RemoteProduct(str(p["id"]), None, kind, p.get("sku") or "", p.get("name") or "",
                                _num(p.get("regular_price")) if kind != "variable" else None,
                                p.get("stock_quantity"), p.get("status"))
            if kind == "variable":
                for v in self._paged(f"/products/{p['id']}/variations"):
                    opt = ", ".join(a.get("option", "") for a in v.get("attributes") or [])
                    yield RemoteProduct(str(v["id"]), str(p["id"]), "variation", v.get("sku") or "",
                                        f"{p.get('name')} ({opt})" if opt else (p.get("name") or ""),
                                        _num(v.get("regular_price")), v.get("stock_quantity"), v.get("status"))

    @staticmethod
    def _payload(u: Update) -> dict:
        body: dict = {"id": int(u.external_id)}
        if u.price is not None:
            body["regular_price"] = _fmt_price(u.price)
        if u.stock is not None:
            body["manage_stock"] = True
            body["stock_quantity"] = int(u.stock)
        return body

    def _batch(self, path: str, key_by_id: dict[int, int], body: dict, op: str) -> dict[int, Result]:
        r = self._request("POST", path, json=body)
        data = r.json().get(op, [])
        out: dict[int, Result] = {}
        for i, item in enumerate(data):
            err = item.get("error")
            ext = item.get("id")
            key = key_by_id.get(int(ext)) if ext else None
            if key is None and op == "create":
                key = list(key_by_id.values())[i] if i < len(key_by_id) else None
            if key is None:
                continue
            out[key] = Result(ok=not err, message=(err or {}).get("message") if err else None,
                              external_id=str(ext) if ext else None)
        return out

    def update(self, updates: list[Update]) -> dict[int, Result]:
        results: dict[int, Result] = {}
        groups: dict[str | None, list[Update]] = {}
        for u in updates:
            groups.setdefault(u.parent_id, []).append(u)
        for parent, items in groups.items():
            path = "/products/batch" if parent is None else f"/products/{parent}/variations/batch"
            for i in range(0, len(items), BATCH_SIZE):
                chunk = items[i:i + BATCH_SIZE]
                key_by_id = {int(u.external_id): u.key for u in chunk}
                res = self._batch(path, key_by_id, {"update": [self._payload(u) for u in chunk]}, "update")
                for u in chunk:
                    results[u.key] = res.get(u.key, Result(False, "Нет ответа от сайта по товару"))
        return results

    def create(self, items: list[Create]) -> dict[int, Result]:
        results: dict[int, Result] = {}
        for i in range(0, len(items), BATCH_SIZE):
            chunk = items[i:i + BATCH_SIZE]
            body = {"create": [{
                "name": c.name or c.sku, "sku": c.sku, "type": "simple", "status": "draft",
                **({"regular_price": _fmt_price(c.price)} if c.price is not None else {}),
                **({"manage_stock": True, "stock_quantity": int(c.stock)} if c.stock is not None else {}),
            } for c in chunk]}
            r = self._request("POST", "/products/batch", json=body)
            for c, item in zip(chunk, r.json().get("create", [])):
                err = item.get("error")
                results[c.key] = Result(ok=not err, message=(err or {}).get("message"),
                                        external_id=str(item.get("id")) if item.get("id") else None)
        return results

    def delete(self, external_ids: list[str]) -> None:
        for i in range(0, len(external_ids), BATCH_SIZE):
            chunk = external_ids[i:i + BATCH_SIZE]
            self._request("POST", "/products/batch", json={"delete": [int(x) for x in chunk]})

    def close(self) -> None:
        if HTTP_CLIENT_FACTORY is None:
            self.client.close()
