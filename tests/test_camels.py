import hashlib
import io
import json
import zipfile

import pandas as pd
import pytest

from ukhydro import camels


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def root(tmp_path):
    a = tmp_path / "Catchment_Attributes"
    write(a / "camels_gb_v2_topographic_attributes.csv", "gauge_id,area\n27038,10.5\n1001,20\n")
    # As published: the free-text last column holds an unquoted comma.
    write(a / "camels_gb_v2_hydrometry_attributes.csv",
          "gauge_id,ok,comment\n27038,true,low mean, and after\n1001,true,NaN\n")
    write(a / "camels_gb_v2_groundwaterwell_attributes.csv", "gw_well_id,gauge_id\nSE1,1001\n")
    d = tmp_path / "Catchment_Timeseries/hydro-meteorological/daily"
    for gid in ("1001", "27038", "101001"):
        write(d / f"camels_gb_v2_hydromet_daily_timeseries_{gid}_19701001-20220930.csv",
              f"date,discharge_spec\n1970-10-01,{gid}\n1970-10-02,NaN\n")
    return tmp_path


def test_malformed_rows_kept(root):
    df = camels.load_attributes(root)
    assert len(df) == 2
    assert df.loc["27038", "comment"] == "low mean, and after"


def test_ids_are_strings(root):
    assert set(camels.load_attributes(root).index) == {"27038", "1001"}


def test_well_table_is_not_merged(root):
    assert "gw_well_id" not in camels.load_attributes(root)


def test_daily_matches_whole_id(root):
    df = camels.load_daily(root, "1001")
    assert df.discharge_spec.iloc[0] == 1001
    assert pd.isna(df.discharge_spec.iloc[1])
    assert df.index.name == "date"


def test_unknown_gauge(root):
    with pytest.raises(KeyError):
        camels.load_daily(root, "9")


def listing(files):
    """The supporting-documents zip, which is where the file list is published."""
    graph = {"@graph": [{"@id": f"data/{n}", "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()}
                       for n, b in files.items()] + [{"@id": "readme.html"}]}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("supporting/ro-crate-metadata.json", json.dumps(graph))
    return buf.getvalue()


def test_bad_checksum_rejected(tmp_path):
    good = {"a/x.csv": b"hello"}
    with pytest.raises(ValueError, match="x.csv"):
        camels.download(tmp_path, fetch=lambda url: b"hel" if url.endswith(".csv")
                        else listing(good), retries=1)
    assert not list(tmp_path.rglob("*.csv*"))


def test_download_skips_hourly_and_good_files(tmp_path):
    files = {"a/x.csv": b"1", "t/hourly/y.csv": b"2"}
    calls = []

    def fetch(url):
        calls.append(url)
        if url.endswith(".zip"):
            return listing(files)
        return next(b for n, b in files.items() if url.endswith(n))

    camels.download(tmp_path, fetch=fetch)
    assert (tmp_path / "a/x.csv").read_bytes() == b"1"
    assert not (tmp_path / "t").exists()
    n = len(calls)
    camels.download(tmp_path, fetch=fetch)
    assert len(calls) == n + 1  # only the file list


def test_damaged_local_file_is_replaced(tmp_path):
    files = {"a/x.csv": b"12345"}
    write(tmp_path / "a/x.csv", "xxxxx")
    camels.download(tmp_path, fetch=lambda u: listing(files)
                    if u.endswith(".zip") else b"12345")
    assert (tmp_path / "a/x.csv").read_bytes() == b"12345"


def test_gauge_ids_are_listed(root):
    assert camels.gauge_ids(root) == ["1001", "101001", "27038"]
