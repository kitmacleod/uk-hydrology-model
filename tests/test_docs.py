import re
from pathlib import Path

import pandas as pd
import pytest

import ukhydro
from ukhydro import docs, hbv


def test_fill_replaces_only_the_marked_part(monkeypatch):
    monkeypatch.setitem(docs.BLOCKS, "x", lambda: "new")
    text = "before\n<!-- generated: x -->\nold\n<!-- end -->\nafter\n"
    filled = docs.fill(text)
    assert filled == "before\n<!-- generated: x -->\n\nnew\n\n<!-- end -->\nafter\n"
    assert docs.fill(filled) == filled


def test_fill_refuses_a_block_without_an_end():
    with pytest.raises(ValueError, match="end"):
        docs.fill("<!-- generated: version -->\nold\n")


def test_check_fails_on_a_stale_number_and_changes_nothing(monkeypatch, tmp_path):
    (tmp_path / "docs").mkdir()
    page = tmp_path / "docs/page.md"
    page.write_text("<!-- generated: version -->\nold\n<!-- end -->\n")
    monkeypatch.setattr(docs, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["docs", "--check"])
    with pytest.raises(SystemExit, match="page.md"):
        docs.main()
    assert "old" in page.read_text()
    monkeypatch.setattr("sys.argv", ["docs"])
    docs.main()
    assert ukhydro.__version__ in page.read_text()


def test_summary_uses_medians_of_the_test_period(monkeypatch, tmp_path):
    (tmp_path / "results").mkdir()
    pd.DataFrame({"gauge_id": ["1", "2", "3", "1"], "period": ["test"] * 3 + ["train"],
                  "nse": [0.5, 0.7, -0.2, 0.9], "kge": [0.6, 0.8, 0.1, 0.9], "pbias": 1.0,
                  "peak_error": -20.0, "low_flow_bias": -0.2}).to_csv(tmp_path / "results/m_scores.csv")
    monkeypatch.setattr(docs, "ROOT", tmp_path)
    out = docs.by_measure("", {"m": docs.scores("m")}, [docs.COUNT, docs.NSE, docs.LOW, docs.BELOW_ZERO])
    assert re.findall(r"\| ([^|]+) \|$", out, re.M)[2:] == ["3", "0.50", "0%", "1"]


def test_every_parameter_is_described():
    assert docs.parameters().count("\n") == len(hbv.PARAMS) + 1


def test_decision_records_may_not_share_a_number(monkeypatch, tmp_path):
    adr = tmp_path / "docs/adr"
    adr.mkdir(parents=True)
    monkeypatch.setattr(docs, "ROOT", tmp_path)
    (adr / "0001-a.md").write_text("# 0001. A\n\n**Status:** Accepted, 1 January 2027\n")
    assert "| [0001](0001-a.md) | A | Accepted |" in docs.adr_index()
    (adr / "0001-b.md").write_text("# 0001. B\n\n**Status:** Proposed, 1 January 2027\n")
    with pytest.raises(ValueError, match="share"):
        docs.adr_index()


def test_newest_changelog_entry_is_the_current_version():
    changelog = (Path(__file__).parents[1] / "CHANGELOG.md").read_text()
    assert re.search(r"^## (\S+)", changelog, re.M)[1] == ukhydro.__version__
