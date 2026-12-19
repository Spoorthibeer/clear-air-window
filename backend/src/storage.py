"""Persistence layer for snapshots and SNS alert rules.

Uses Amazon DynamoDB when SNAPSHOTS_TABLE and ALERTS_TABLE environment variables
are present, and falls back to an atomic local JSON store for offline/local
development and unit testing.
"""

from __future__ import annotations

import json
import os
import threading
import time
from decimal import Decimal
from pathlib import Path
from typing import Any

try:
    import boto3
    from boto3.dynamodb.conditions import Key
except ImportError:  # pragma: no cover - local dev without boto3 installed
    boto3 = None
    Key = None


def _to_dynamo(obj: Any) -> Any:
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, dict):
        return {k: _to_dynamo(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [_to_dynamo(v) for v in obj]
    return obj


def _from_dynamo(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    if isinstance(obj, dict):
        return {k: _from_dynamo(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_from_dynamo(v) for v in obj]
    return obj


class Repository:
    """Unified repository backed by DynamoDB or a local JSON file."""

    def __init__(self, local_path: str | Path | None = None) -> None:
        self.snapshots_table_name = os.environ.get("SNAPSHOTS_TABLE", "").strip()
        self.alerts_table_name = os.environ.get("ALERTS_TABLE", "").strip()
        self.use_dynamo = bool(self.snapshots_table_name and self.alerts_table_name and boto3 is not None)
        self._lock = threading.Lock()

        if self.use_dynamo:
            ddb = boto3.resource("dynamodb")
            self._snapshots_table = ddb.Table(self.snapshots_table_name)
            self._alerts_table = ddb.Table(self.alerts_table_name)
            self._local_file = None
        else:
            default_path = Path(os.environ.get("LOCAL_STORE_PATH", Path(__file__).resolve().parents[2] / ".local" / "store.json"))
            self._local_file = Path(local_path) if local_path else default_path
            self._local_file.parent.mkdir(parents=True, exist_ok=True)
            if not self._local_file.exists():
                self._local_file.write_text(json.dumps({"snapshots": {}, "alerts": {}}), encoding="utf-8")

    @property
    def backend_mode(self) -> str:
        return "dynamodb" if self.use_dynamo else "local-json"

    def _read_local(self) -> dict[str, Any]:
        with self._lock:
            return json.loads(self._local_file.read_text(encoding="utf-8"))

    def _write_local(self, data: dict[str, Any]) -> None:
        with self._lock:
            tmp = self._local_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self._local_file)

    def save_snapshot(self, ground_id: str, snapshot: dict[str, Any], ttl_days: int = 7) -> None:
        """Persist a timestamped ground evaluation snapshot."""
        now_epoch = int(time.time())
        record = {
            **snapshot,
            "ground_id": ground_id,
            "snapshot_ts": snapshot.get("fetched_at") or str(now_epoch),
            "expires_at": now_epoch + ttl_days * 86400,
        }
        if self.use_dynamo:
            self._snapshots_table.put_item(Item=_to_dynamo(record))
        else:
            data = self._read_local()
            history = data["snapshots"].get(ground_id, [])
            history.append(record)
            data["snapshots"][ground_id] = history[-24:]
            self._write_local(data)

    def get_latest_snapshot(self, ground_id: str) -> dict[str, Any] | None:
        """Retrieve the most recent cached snapshot for a ground."""
        if self.use_dynamo:
            resp = self._snapshots_table.query(
                KeyConditionExpression=Key("ground_id").eq(ground_id),
                ScanIndexForward=False,
                Limit=1,
            )
            items = resp.get("Items", [])
            return _from_dynamo(items[0]) if items else None
        data = self._read_local()
        history = data["snapshots"].get(ground_id, [])
        return history[-1] if history else None

    def get_snapshot_history(self, ground_id: str, limit: int = 12) -> list[dict[str, Any]]:
        """Retrieve recent snapshots for trend/freshness inspection."""
        if self.use_dynamo:
            resp = self._snapshots_table.query(
                KeyConditionExpression=Key("ground_id").eq(ground_id),
                ScanIndexForward=False,
                Limit=limit,
            )
            return [_from_dynamo(item) for item in resp.get("Items", [])]
        data = self._read_local()
        history = data["snapshots"].get(ground_id, [])
        return list(reversed(history[-limit:]))

    def save_alert(self, alert: dict[str, Any]) -> dict[str, Any]:
        """Create or update an SNS alert subscription rule."""
        if self.use_dynamo:
            self._alerts_table.put_item(Item=_to_dynamo(alert))
        else:
            data = self._read_local()
            data["alerts"][alert["alert_id"]] = alert
            self._write_local(data)
        return alert

    def list_alerts(self) -> list[dict[str, Any]]:
        """Return all active alert rules."""
        if self.use_dynamo:
            resp = self._alerts_table.scan(Limit=100)
            return [_from_dynamo(item) for item in resp.get("Items", [])]
        data = self._read_local()
        return list(data["alerts"].values())

    def delete_alert(self, alert_id: str) -> bool:
        """Delete an alert rule by ID."""
        if self.use_dynamo:
            self._alerts_table.delete_item(Key={"alert_id": alert_id})
            return True
        data = self._read_local()
        existed = alert_id in data["alerts"]
        data["alerts"].pop(alert_id, None)
        self._write_local(data)
        return existed
