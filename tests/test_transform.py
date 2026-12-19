"""Fase 4: el modelo estrella se construye desde una base recién creada y respeta sus claves."""
import pytest

pd = pytest.importorskip("pandas")

from hitl_analytics.build_db import build as build_db
from hitl_analytics.transform import build


@pytest.fixture(scope="module")
def marts(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("marts")
    db = tmp / "hitl.sqlite"
    build_db(db)
    build(db, tmp)
    return {p.stem: pd.read_csv(p) for p in tmp.glob("*.csv")}


def test_claves_unicas(marts):
    assert marts["dim_video"]["video_id"].is_unique
    assert marts["dim_platform"]["platform"].is_unique
    assert marts["dim_date"]["date_key"].is_unique
    assert marts["fact_publication"]["publication_id"].is_unique
    assert not marts["fact_window"].duplicated(["publication_id", "target_window"]).any()


def test_integridad_referencial(marts):
    videos = set(marts["dim_video"]["video_id"])
    dates = set(marts["dim_date"]["date_key"])
    for t in ("fact_publication", "fact_window", "fact_hourly_views", "fact_cost", "video_analytics"):
        assert set(marts[t]["video_id"].dropna()) <= videos, t
    assert set(marts["fact_publication"]["platform"]) <= set(marts["dim_platform"]["platform"])
    for t, col in (("fact_publication", "publish_date_key"), ("fact_daily_views", "date_key"),
                   ("fact_agent_usage", "date_key"), ("fact_production_run", "date_key")):
        assert set(marts[t][col].dropna().astype(int)) <= dates, t


def test_cifras_cuadran_con_la_base(marts):
    fp, va = marts["fact_publication"], marts["video_analytics"]
    assert fp["views"].sum() == pytest.approx(va["views_total"].sum())
    assert len(va) == len(marts["dim_video"])


def test_coste_desconocido_no_es_cero(marts):
    va = marts["video_analytics"]
    sin = va[~va["cost_covered"]]
    assert sin["paid_total"].isna().all() and sin["paid_per_1k_views"].isna().all()


def test_curva_horaria_acumulada(marts):
    h = marts["fact_hourly_views"]
    assert (h["hour_index"] >= 1).all()
    ultimo = h.sort_values("hour_index").groupby("publication_id").last()
    assert (ultimo["cumulative_views"] == h.groupby("publication_id")["views"].sum()).all()


def test_resumen_por_video_cuadra(marts):
    """El dashboard usa fact_video_summary y dim_video: deben decir lo mismo que video_analytics."""
    va = marts["video_analytics"].set_index("video_id")
    fs = marts["fact_video_summary"].set_index("video_id")
    dv = marts["dim_video"].set_index("video_id")
    assert fs.index.is_unique and set(fs.index) == set(dv.index)
    assert fs["paid_total"].sum() == pytest.approx(va["paid_total"].sum())
    assert (dv["cost_covered"] == va["cost_covered"].reindex(dv.index)).all()
    assert (dv["is_mature_7d"] == va["is_mature_7d"].reindex(dv.index)).all()


def test_programado_no_tiene_vistas(marts):
    """Un video programado existe en el catálogo, pero sus vistas están vacías: no son cero."""
    va = marts["video_analytics"]
    prog = va[va["status"] == "programado"]
    assert prog["views_total"].isna().all() and prog["first_published_at"].isna().all()
    assert not prog["is_mature_7d"].any()
