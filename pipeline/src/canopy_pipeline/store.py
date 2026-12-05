"""Where pipeline data lives: a local folder (dev, precompute) or an S3 bucket (AWS).

Key layout (identical in both):

    data/<dataVersion>/config.json              app config, served to browsers
    data/<dataVersion>/<district>/...           base layers and baseline grids, served
    pipeline-data/<dataVersion>/<district>/...  pipeline-only inputs, never served
    models/...                                  surrogate model files, never served
    results/<hash>/...                          scenario outputs, served, immutable
    inbox/technion/...                          shade files dropped by the Technion lab
"""

from __future__ import annotations

import gzip
import io
import json
import os
from pathlib import Path
from typing import Any, Protocol

import numpy as np

IMMUTABLE = "public, max-age=31536000, immutable"
NO_STORE = "no-store"

_TYPES = {
    ".json": "application/json",
    ".u8": "application/octet-stream",
    ".u32": "application/octet-stream",
    ".f32": "application/octet-stream",
    ".npz": "application/octet-stream",
}


def content_type(key: str) -> str:
    return _TYPES.get(os.path.splitext(key)[1], "application/octet-stream")


class Store(Protocol):
    def read_bytes(self, key: str) -> bytes: ...
    def write_bytes(self, key: str, data: bytes, *, cache_control: str | None = None) -> None: ...
    def exists(self, key: str) -> bool: ...
    def list(self, prefix: str) -> list[str]: ...


class LocalStore:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()  # CANOPY_DATA_DIR may be relative

    def _p(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root not in p.parents and p != self.root:
            raise ValueError(f"key escapes store: {key}")
        return p

    def read_bytes(self, key: str) -> bytes:
        return self._p(key).read_bytes()

    def write_bytes(self, key: str, data: bytes, *, cache_control: str | None = None) -> None:
        p = self._p(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(p)  # atomic, so readers never see half a file

    def exists(self, key: str) -> bool:
        return self._p(key).is_file()

    def list(self, prefix: str) -> list[str]:
        base = self._p(prefix)
        if not base.exists():
            return []
        return sorted(p.relative_to(self.root).as_posix() for p in base.rglob("*") if p.is_file())


class S3Store:
    """S3-backed store. Binary objects are stored gzip-encoded (CloudFront does not compress
    application/octet-stream itself); browsers and boto3 readers here decode transparently."""

    def __init__(self, bucket: str, client=None):
        import boto3  # in the Lambda base image

        self.bucket = bucket
        self.s3 = client or boto3.client("s3")

    def read_bytes(self, key: str) -> bytes:
        obj = self.s3.get_object(Bucket=self.bucket, Key=key)
        body = obj["Body"].read()
        if obj.get("ContentEncoding") == "gzip":
            body = gzip.decompress(body)
        return body

    def write_bytes(self, key: str, data: bytes, *, cache_control: str | None = None) -> None:
        ctype = content_type(key)
        extra: dict[str, Any] = {"ContentType": ctype}
        if cache_control:
            extra["CacheControl"] = cache_control
        if ctype == "application/octet-stream" and not key.endswith(".npz"):
            data = gzip.compress(data, compresslevel=6)
            extra["ContentEncoding"] = "gzip"
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data, **extra)

    def exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self.s3.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey", "NotFound"):
                return False
            raise

    def list(self, prefix: str) -> list[str]:
        keys, token = [], None
        while True:
            kw = {"Bucket": self.bucket, "Prefix": prefix}
            if token:
                kw["ContinuationToken"] = token
            r = self.s3.list_objects_v2(**kw)
            keys += [o["Key"] for o in r.get("Contents", [])]
            if not r.get("IsTruncated"):
                return keys
            token = r["NextContinuationToken"]


def store_from_env() -> Store:
    """CANOPY_BUCKET -> S3, else CANOPY_DATA_DIR (default build/app-data) -> local folder."""
    bucket = os.environ.get("CANOPY_BUCKET")
    if bucket:
        return S3Store(bucket)
    root = os.environ.get("CANOPY_DATA_DIR") or str(Path(__file__).resolve().parents[3] / "build" / "app-data")
    return LocalStore(root)


# --- typed helpers --------------------------------------------------------------------------
def read_json(store: Store, key: str) -> Any:
    return json.loads(store.read_bytes(key))


def write_json(store: Store, key: str, obj: Any, *, cache_control: str | None = None) -> None:
    store.write_bytes(key, json.dumps(obj, separators=(",", ":")).encode(), cache_control=cache_control)


def read_npz(store: Store, key: str) -> dict[str, np.ndarray]:
    with np.load(io.BytesIO(store.read_bytes(key))) as z:
        return {k: z[k] for k in z.files}


def write_npz(store: Store, key: str, **arrays: np.ndarray) -> None:
    buf = io.BytesIO()
    np.savez_compressed(buf, **arrays)
    store.write_bytes(key, buf.getvalue())


def write_array(store: Store, key: str, a: np.ndarray, *, cache_control: str | None = None) -> None:
    """Raw little-endian array for the browser (.u8 / .u32 / .f32)."""
    store.write_bytes(key, np.ascontiguousarray(a).astype(a.dtype.newbyteorder("<")).tobytes(), cache_control=cache_control)


def read_array(store: Store, key: str, dtype) -> np.ndarray:
    return np.frombuffer(store.read_bytes(key), dtype=np.dtype(dtype).newbyteorder("<"))
