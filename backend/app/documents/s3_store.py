"""The document store in Amazon S3: the same encrypted files as in a folder, under the same names.

S3 never sees a readable document, and a file appears whole or not at all. Which account and place
come from the usual AWS settings of the process (docs/deploy-aws.md), never from here.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.documents.store import EncryptedStore, StoreError
from app.platform.logging import log_error

# A person is waiting, and a database connection may be held: give up after some seconds.
_PATIENCE = Config(
    connect_timeout=5, read_timeout=15, retries={"mode": "standard", "max_attempts": 3}
)
# botocore reports credentials that ran out as a plain RuntimeError.
_FAILURES = (BotoCoreError, ClientError, RuntimeError)


def _failed(action: str, exc: Exception) -> StoreError:
    """Logs what S3 answered (a short code, or the kind of error), never a name or an address."""
    answer = exc.response.get("Error", {}).get("Code") if isinstance(exc, ClientError) else None
    log_error("s3_failed", action=action, error_kind=str(answer or type(exc).__name__))
    return StoreError(f"could not {action} the file")


class S3EncryptedStore(EncryptedStore):
    def __init__(
        self, bucket: str, current_key_id: str, key_lookup: Callable[[str], bytes]
    ) -> None:
        super().__init__(current_key_id, key_lookup)
        self.bucket = bucket
        self._s3: Any = boto3.session.Session().client("s3", config=_PATIENCE)

    def _write(self, storage_key: str, data: bytes) -> None:
        try:
            self._s3.put_object(Bucket=self.bucket, Key=storage_key, Body=data)
        except _FAILURES as exc:
            raise _failed("write", exc) from exc

    def _read(self, storage_key: str) -> bytes:
        try:
            answer = self._s3.get_object(Bucket=self.bucket, Key=storage_key)
            data: bytes = answer["Body"].read()
        except _FAILURES as exc:
            raise _failed("read", exc) from exc
        return data

    def delete(self, storage_key: str) -> None:
        try:
            self._s3.delete_object(Bucket=self.bucket, Key=storage_key)
        except _FAILURES as exc:
            raise _failed("delete", exc) from exc

    def entries(self) -> Iterator[tuple[str, datetime]]:
        try:
            for page in self._s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket):
                for item in page.get("Contents", []):
                    yield item["Key"], item["LastModified"]
        except _FAILURES as exc:
            raise _failed("list", exc) from exc
