"""Fase 7: la validación no mira el futuro, y el pronóstico congelado no se toca."""
import pytest

np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")
pytest.importorskip("sklearn")

from hitl_analytics import predict
from hitl_analytics.stats import NEW_BATCHES, WIDE_H, load, sample


@pytest.fixture(scope="module")
def data():
    v, p = load()
    s = sample(p, "youtube_shorts", WIDE_H)
    return v, p, s, predict.backtest(s)


def test_el_futuro_no_influye(data):
    """Cambiar las vistas de la última tanda no altera lo predicho para ella ni para las anteriores."""
    _, _, s, b = data
    last = s["tanda"].max()
    other = s.copy()
    other.loc[other["tanda"] == last, "views"] *= 50
    assert predict.backtest(other)["log_pred"].to_numpy() == pytest.approx(b["log_pred"].to_numpy())


def test_el_modelo_principal_no_usa_la_retencion(data):
    _, _, s, b = data
    blind = predict.backtest(s.assign(yt_stayed_pct=50.0))
    for name in set(predict.LABELS) - {predict.DIAGNOSTIC}:
        assert blind.loc[blind["model"] == name, "log_pred"].to_numpy() == pytest.approx(
            b.loc[b["model"] == name, "log_pred"].to_numpy())


def test_las_tandas_del_pronostico_no_entrenan(data):
    _, _, s, _ = data
    assert not s["tanda"].isin(NEW_BATCHES).any()


def test_el_pronostico_no_se_sobrescribe(tmp_path):
    predict.build(tmp_path)
    path = tmp_path / "forecast.csv"
    f = pd.read_csv(path)
    assert len(f) == 14 and (f["views_low"] < f["views_pred"]).all() and (f["views_pred"] < f["views_high"]).all()
    f["views_pred"] = 1
    f.to_csv(path, index=False)
    predict.build(tmp_path)
    assert (pd.read_csv(path)["views_pred"] == 1).all()


def test_cifras_publicadas_al_dia(data):
    saved = pd.read_csv(predict.OUT / "model_scores.csv")
    saved = saved[saved["sample"] == "4 días o más"].set_index("model")
    now = predict.scores(data[3], "x").set_index("model")
    for m in (predict.BASE, predict.PRIMARY):
        assert now.loc[m, "mae_log10"] == pytest.approx(saved.loc[m, "mae_log10"], abs=1e-3)
