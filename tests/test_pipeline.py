import sqlite3

import pytest

from hitl_analytics import tables
from hitl_analytics.build_db import build
from hitl_analytics.catalog import UnmatchedPost, load_episodes, load_overrides, match_video
from hitl_analytics.ingest import Ingestor, window_for
from hitl_analytics.inventory import read_log
from hitl_analytics.validate import validate


def test_processed_data_passes_validation():
    assert validate() == []


def test_window_assignment():
    pub = "2026-12-14T17:00:00-05:00"
    assert window_for(pub, "2026-12-15T17:10:00-05:00")[0] == "24h"
    assert window_for(pub, "2026-12-15T17:20:00-05:00")[0] is None     # fuera de la tolerancia de 15 min
    w, target, _ = window_for(pub, "2026-12-21T17:45:00-05:00")
    assert w == "7d" and target == "2026-12-21T17:00:00-05:00"


@pytest.mark.parametrize("date", ["2026-12-17", "2026-12-19"])
def test_ingest_is_idempotent(date):
    report = Ingestor(date).run(write=False)
    assert report.unmatched == []
    assert report.new_publications == []
    assert report.new_snapshots == 0


def test_catalog_requires_exactly_one_match():
    eps, over = load_episodes(), load_overrides()
    assert match_video("instagram", "x", "«Ahorita vengo» 🛒", eps, over)[0] == "ING-050"
    with pytest.raises(UnmatchedPost):
        match_video("instagram", "x", "un texto que no es de ningún episodio", eps, over)


def test_override_wins_over_text():
    eps, over = load_episodes(), load_overrides()
    vid, evidence = match_video("tiktok", "7717089845218249992", "Todo por no esperar", eps, over)
    assert vid == "ING-030" and evidence.startswith("asignación manual")


def test_read_log_multi_session():
    log = "\n".join([
        "00:10.000  render           | Saved: 'C:\\r\\0001.png'",
        "00:12.000  render           | Saved: 'C:\\r\\0002.png'",
        "00:14.500  render           | Saved: 'C:\\r\\0003.png'",
        "00:05.000  render           | Saved: 'C:\\r\\0010.png'",   # vuelve a cero: otra sesión
        "00:06.000  render           | Saved: 'C:\\r\\0011.png'",
    ])
    info = read_log(log)
    assert info["sessions"] == 2
    assert info["total"] == 20.5
    assert info["frames"] == 5 and info["first"] == 1 and info["last"] == 11
    assert info["gaps"] == [2.0, 2.5, 1.0]


def test_build_db_and_views(tmp_path):
    db = tmp_path / "t.sqlite"
    counts = build(db)
    assert counts["publications"] == len(tables.read("publications"))
    con = sqlite3.connect(db)
    n = con.execute("SELECT COUNT(*) FROM v_publication_latest").fetchone()[0]
    assert n == counts["publications"]
    # Ninguna publicación cuenta dos veces la misma métrica en su última lectura.
    dup = con.execute("""SELECT COUNT(*) FROM (SELECT publication_id, metric_name, metric_scope, COUNT(*) c
                         FROM v_latest_metrics GROUP BY 1, 2, 3 HAVING c > 1)""").fetchone()[0]
    assert dup == 0
