from __future__ import annotations

import csv
import io
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Mapping[str, Any], status: int):
        super().__init__(f"{code}: {detail.get('message', 'request rejected')}")
        self.code = code
        self.status = status


class InfraiClient:
    def __init__(self, api_key: str | None = None, base_url: str = "https://api.infrai.cc"):
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def _request(self, method: str, path: str, body: Mapping[str, Any] | None = None) -> Any:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        for attempt in range(4):
            request = urllib.request.Request(
                self.base_url + path,
                data=payload,
                method=method,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            )
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except urllib.error.HTTPError as exc:
                status = exc.code
                raw = exc.read()
                if status == 429 and attempt < 3:
                    retry_after = exc.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 2**attempt
                    time.sleep(delay)
                    continue
            except urllib.error.URLError as exc:
                if attempt < 3:
                    time.sleep(2**attempt)
                    continue
                raise RuntimeError(f"transport error: {exc.reason}") from exc

            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                detail = envelope.get("error") or {}
                raise InfraiError(str(detail.get("code", "REQUEST_REJECTED")), detail, status)
            return envelope.get("data")
        raise RuntimeError("request retry limit reached")

    def create_bucket(self, name: str) -> Any:
        return self._request("POST", "/v1/storage/bucket/create", {"name": name})

    def presign(self, bucket: str, key: str, operation: str, idempotency_key: str) -> Mapping[str, Any]:
        # The application-level capability is storage.object.presign.
        return self._request(
            "POST",
            f"/v1/storage/object/presign/{bucket}/{key}",
            {"op": operation, "expires_seconds": 600, "idempotency_key": idempotency_key},
        )


@dataclass(frozen=True)
class PaymentEvent:
    event_id: str
    creator_id: str
    amount_cents: int
    currency: str
    status: str
    occurred_at: str


@dataclass(frozen=True)
class ExportRequest:
    creator_id: str
    events: tuple[PaymentEvent, ...]


def audit_message(request: ExportRequest) -> str:
    total = sum(event.amount_cents for event in request.events if event.status == "settled")
    return f"creator={request.creator_id} settled_cents={total} events={len(request.events)}"


def build_csv(request: ExportRequest) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["event_id", "creator_id", "amount_cents", "currency", "status", "occurred_at"])
    for event in request.events:
        writer.writerow([event.event_id, event.creator_id, event.amount_cents, event.currency, event.status, event.occurred_at])
    return output.getvalue().encode("utf-8")


def generate_download(request: ExportRequest, client: InfraiClient, bucket: str = "creator-finance-exports") -> Mapping[str, Any]:
    client.create_bucket(bucket)
    key = f"exports/{request.creator_id}.csv"
    put = client.presign(bucket, key, "put", f"export-{request.creator_id}")
    upload_request = urllib.request.Request(
        put["url"], data=build_csv(request), method="PUT", headers={"Content-Type": "text/csv"}
    )
    with urllib.request.urlopen(upload_request, timeout=30):
        pass
    get = client.presign(bucket, key, "get", f"download-{request.creator_id}")
    return {"download_url": get["url"], "audit": audit_message(request), "object_key": key}


def demo_request() -> ExportRequest:
    return ExportRequest(
        creator_id="studio-42",
        events=(
            PaymentEvent("evt-100", "studio-42", 1299, "USD", "settled", "2026-09-10T09:00:00Z"),
            PaymentEvent("evt-101", "studio-42", 500, "USD", "pending", "2026-09-10T09:05:00Z"),
        ),
    )


if __name__ == "__main__":
    print(generate_download(demo_request(), InfraiClient()))
