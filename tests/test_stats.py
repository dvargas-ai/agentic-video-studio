"""Fase 6: las herramientas estadísticas son correctas y el resultado publicado corresponde a los datos."""
import pytest

np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")

from hitl_analytics import stats


@pytest.fixture(autouse=True)
def rapido(monkeypatch):
    monkeypatch.setattr(stats, "N_PERM", 300)
    monkeypatch.setattr(stats, "N_BOOT", 100)


def test_rangos_y_spearman_como_pandas():
    rng = np.random.default_rng(1)
    x, y = rng.integers(0, 8, 40), rng.normal(size=40)      # con empates
    assert (stats.rank(x) == pd.Series(x).rank().to_numpy()).all()
    assert stats.spearman(x, y) == pytest.approx(pd.Series(x).rank().corr(pd.Series(y).rank()))


def test_holm():
    adj = stats.holm(pd.Series([0.01, 0.04, 0.03]))
    assert adj.tolist() == pytest.approx([0.03, 0.06, 0.06])


def test_sin_efecto_no_da_falsos_positivos():
    """Con datos sin relación, p < 0,05 debe salir cerca del 5 % de las veces."""
    rng = np.random.default_rng(7)
    corr, group = [], []
    for _ in range(150):
        y = rng.lognormal(8, 1.5, 28)
        corr.append(stats.spearman_test(rng.normal(size=28), y)["p"] < 0.05)
        group.append(stats.group_test(y, np.arange(28) < 9)["p"] < 0.05)
    assert np.mean(corr) < 0.11 and np.mean(group) < 0.11


def test_detecta_un_efecto_claro():
    rng = np.random.default_rng(3)
    y = np.r_[rng.lognormal(10, 0.5, 10), rng.lognormal(8, 0.5, 18)]
    r = stats.group_test(y, np.arange(28) < 10)
    assert r["p"] < 0.01 and r["effect"] > 3 and r["ci_low"] > 1


def test_el_control_quita_una_relacion_prestada():
    """Si x e y solo se parecen porque las dos siguen a la fecha, al descontarla desaparece."""
    rng = np.random.default_rng(5)
    day = np.arange(60.0)
    x, y = day + rng.normal(0, 12, 60), day + rng.normal(0, 12, 60)
    assert stats.spearman_test(x, y)["effect"] > 0.4
    assert abs(stats.spearman_test(x, y, (day,))["effect"]) < 0.3


def test_resultados_publicados_al_dia():
    """data/analysis/ se calculó con los data/marts/ actuales (solo se comparan las cifras sin azar)."""
    _, p = stats.load()
    now = pd.DataFrame(stats.questions(p, stats.MAIN_H)).set_index("key")
    saved = pd.read_csv(stats.OUT / "tests.csv").set_index("key")
    assert list(now.index) == list(saved.index)
    assert now["n"].tolist() == saved["n"].tolist()
    assert now["effect"].to_numpy() == pytest.approx(saved["effect"].to_numpy(), abs=1e-3)


def test_tandas_de_la_prediccion_no_entran_en_el_analisis():
    _, p = stats.load()
    for plat in ("youtube_shorts", "tiktok", "instagram"):
        assert not stats.sample(p, plat, 0)["tanda"].isin(stats.NEW_BATCHES).any()
