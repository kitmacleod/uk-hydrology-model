"""Tests the archive code exactly as embedded in infra/bootstrap.yaml."""
import re
import textwrap
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

TEMPLATE = Path(__file__).parents[1] / "infra" / "bootstrap.yaml"
FOUR = {0, 6, 12, 18}
NOW = datetime(2026, 12, 25, 15, 30, tzinfo=timezone.utc)


def source():
    text = TEMPLATE.read_text()
    block = re.search(r"ZipFile: \|\n(.*?)\n  ArchiveSchedule:", text, re.S).group(1)
    return textwrap.dedent(block).strip() + "\n"


@pytest.fixture
def mod():
    m = types.ModuleType("archive")
    exec(source(), m.__dict__)
    return m


class FakeS3:
    def __init__(self, missing=lambda key: False, error="NoSuchKey"):
        self.store, self.missing, self.error, self.order = set(), missing, error, []

    def get_paginator(self, _):
        def paginate(Bucket, Prefix):
            found = [{"Key": k} for k in sorted(self.store) if k.startswith(Prefix)]
            return [{"Contents": found}] if found else [{}]
        return types.SimpleNamespace(paginate=paginate)

    def copy_object(self, Bucket, Key, CopySource, **_):
        if self.missing(CopySource["Key"]):
            raise ClientError({"Error": {"Code": self.error}}, "CopyObject")
        self.order.append(CopySource["Key"])
        self.store.add(Key)


def test_fits_inline_limit():
    assert len(source()) <= 4096


def test_key_names(mod):
    k = list(mod.keys(datetime(2026, 12, 24, 18, tzinfo=timezone.utc)))
    assert len(k) == 252
    assert k[0] == ("uk-ensemble/2026/12/24/T1800Z/"
                    "20261224T1900Z-PT0001H00M-rainfall_accumulation-PT01H.nc")


def test_backfills_then_is_idempotent(mod):
    s3 = FakeS3()
    runs = 116  # four a day for 29 days, including both ends
    assert mod.archive(s3, "b", FOUR, NOW, lambda: 900) == runs * 252
    assert "2026/11/26/T1800Z" in s3.order[0]  # oldest first
    assert mod.archive(s3, "b", FOUR, NOW, lambda: 900) == 0


def test_stops_before_timeout(mod):
    left = iter([900, 900, 30])
    assert mod.archive(FakeS3(), "b", FOUR, NOW, lambda: next(left)) == 2 * 252


def test_recent_gap_is_quiet_but_day_old_gap_alerts(mod):
    s3 = FakeS3(missing=lambda k: "2026/12/25/T1200Z" in k)
    mod.archive(s3, "b", FOUR, NOW, lambda: 900)
    s3 = FakeS3(missing=lambda k: "2026/12/24/T1200Z" in k)
    with pytest.raises(RuntimeError, match="252 files"):
        mod.archive(s3, "b", FOUR, NOW, lambda: 900)


def test_access_error_is_not_swallowed(mod):
    s3 = FakeS3(missing=lambda k: True, error="AccessDenied")
    with pytest.raises(ClientError):
        mod.archive(s3, "b", FOUR, NOW, lambda: 900)


def test_every_gap_is_alerted_exactly_once(mod):
    """Whatever hour is missing, one of the four daily checks must report it."""
    from datetime import timedelta
    for hour in FOUR:
        s3 = FakeS3(missing=lambda k: f"2026/12/24/T{hour:02d}00Z" in k)
        alerts = 0
        for step in range(12):
            now = datetime(2026, 12, 24, 3, 30, tzinfo=timezone.utc) + timedelta(hours=6 * step)
            try:
                mod.archive(s3, "b", FOUR, now, lambda: 900)
            except RuntimeError:
                alerts += 1
        assert alerts == 1
