"""Monthly call budget for paid APIs (Infrared.City).

DynamoDB in AWS (atomic conditional counter, table from CANOPY_LEDGER_TABLE); a JSON file in
the local store otherwise. A unit is taken before the call is made, so a failed call still
counts; that errs on the side of not overspending.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Protocol

from ..store import Store


class QuotaExceeded(RuntimeError):
    pass


def month_key(api: str, now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    return f"{api}#{now:%Y-%m}"


class Ledger(Protocol):
    def consume(self, api: str, budget: int, n: int = 1) -> int: ...
    def used(self, api: str) -> int: ...


class LocalLedger:
    KEY = "pipeline-data/ledger.json"

    def __init__(self, store: Store):
        self.store = store

    def _read(self) -> dict:
        return json.loads(self.store.read_bytes(self.KEY)) if self.store.exists(self.KEY) else {}

    def used(self, api: str) -> int:
        return int(self._read().get(month_key(api), 0))

    def consume(self, api: str, budget: int, n: int = 1) -> int:
        data = self._read()
        k = month_key(api)
        cur = int(data.get(k, 0))
        if cur + n > budget:
            raise QuotaExceeded(f"{api}: {cur} of {budget} calls used this month")
        data[k] = cur + n
        self.store.write_bytes(self.KEY, json.dumps(data, indent=1).encode())
        return data[k]


class DynamoLedger:
    def __init__(self, table: str, client=None):
        import boto3

        self.table = table
        self.db = client or boto3.client("dynamodb")

    def used(self, api: str) -> int:
        r = self.db.get_item(TableName=self.table, Key={"pk": {"S": month_key(api)}})
        return int(r.get("Item", {}).get("used", {}).get("N", 0))

    def consume(self, api: str, budget: int, n: int = 1) -> int:
        from botocore.exceptions import ClientError

        if n > budget:
            raise QuotaExceeded(f"{api}: budget {budget}")
        try:
            r = self.db.update_item(
                TableName=self.table,
                Key={"pk": {"S": month_key(api)}},
                UpdateExpression="ADD used :n",
                ConditionExpression="attribute_not_exists(used) OR used <= :lim",
                ExpressionAttributeValues={":n": {"N": str(n)}, ":lim": {"N": str(budget - n)}},
                ReturnValues="UPDATED_NEW",
            )
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise QuotaExceeded(f"{api}: monthly budget of {budget} calls used") from None
            raise
        return int(r["Attributes"]["used"]["N"])


def ledger_from_env(store: Store) -> Ledger:
    table = os.environ.get("CANOPY_LEDGER_TABLE")
    return DynamoLedger(table) if table else LocalLedger(store)
