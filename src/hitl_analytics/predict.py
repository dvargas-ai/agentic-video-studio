"""Fase 7: predicción experimental de vistas en YouTube Shorts → data/analysis/.

Se predice log10(vistas) con lo que se sabe ANTES de publicar. La validación respeta el tiempo: para predecir una
tanda solo se entrena con las anteriores. Nada está ajustado: los parámetros se fijaron de entrada, porque con tan
pocos videos buscarlos sería sobreajustar. PRIMARY se eligió antes de ver los resultados.

El pronóstico de las tandas 8 y 9 (forecast.csv) se escribe UNA vez y no se sobrescribe: es la prueba real.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .stats import MAIN_H, NEW_BATCHES, OUT, SEED, SITUATION, SOCIAL, WIDE_H, load, sample, spearman

BASE, PRIMARY, DIAGNOSTIC = "mediana", "ridge_simple", "ridge_retencion"
FIRST_TEST = 3          # las tandas 1 y 2 solo entrenan
INTERVAL = 0.8

LABELS = {
    BASE: "Referencia: la mediana de lo anterior",
    "mediana_reciente": "Referencia: la mediana de la tanda anterior",
    PRIMARY: "Ridge: situación, tema social y duración",
    "ridge_categorias": "Ridge: todos los formatos y temas, y duración",
    "bosque": "Bosque aleatorio: lo mismo que el anterior",
    DIAGNOSTIC: "Diagnóstico: el primero más la retención (no se conoce antes de publicar)",
}


def features(d: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "situation": d["hook_format"].isin(SITUATION).astype(float), "social": d["theme"].isin(SOCIAL).astype(float),
        "log_duration": np.log10(d["duration_seconds"]), "stayed": d["yt_stayed_pct"] if "yt_stayed_pct" in d else np.nan,
        "hook_format": d["hook_format"], "theme": d["theme"], "tanda": d["tanda"]}, index=d.index)


class LastBatchMedian:
    def fit(self, X, y):
        self.value = float(np.median(np.asarray(y)[(X["tanda"] == X["tanda"].max()).to_numpy()]))
        return self

    def predict(self, X):
        return np.full(len(X), self.value)


def models() -> dict:
    simple = ["situation", "social", "log_duration"]
    cats = lambda: make_column_transformer(  # noqa: E731
        (OneHotEncoder(handle_unknown="ignore"), ["hook_format", "theme"]), (StandardScaler(), ["log_duration"]),
        sparse_threshold=0)
    return {
        BASE: DummyRegressor(strategy="median"),
        "mediana_reciente": LastBatchMedian(),
        PRIMARY: make_pipeline(make_column_transformer((StandardScaler(), simple)), Ridge(alpha=1.0)),
        "ridge_categorias": make_pipeline(cats(), Ridge(alpha=1.0)),
        "bosque": make_pipeline(cats(), RandomForestRegressor(500, min_samples_leaf=3, random_state=SEED)),
        DIAGNOSTIC: make_pipeline(make_column_transformer((StandardScaler(), [*simple, "stayed"])), Ridge(alpha=1.0)),
    }


def backtest(s: pd.DataFrame) -> pd.DataFrame:
    """Una fila por video y modelo: lo que habría dicho cada modelo entrenado solo con las tandas anteriores."""
    X, y, rows = features(s), np.log10(s["views"].to_numpy()), []
    for t in sorted(s.loc[s["tanda"] >= FIRST_TEST, "tanda"].unique()):
        tr, te = (s["tanda"] < t).to_numpy(), (s["tanda"] == t).to_numpy()
        for name, m in models().items():
            pred = m.fit(X[tr], y[tr]).predict(X[te])
            rows.append(pd.DataFrame(dict(model=name, video_id=s.loc[te, "video_id"], episode_number=s.loc[te, "episode_number"],
                                          tanda=t, n_train=tr.sum(), log_views=y[te], log_pred=pred)))
    return pd.concat(rows, ignore_index=True)


def scores(b: pd.DataFrame, label: str) -> pd.DataFrame:
    """Error típico como factor (2 = se equivoca al doble o a la mitad) y mejora frente a la mediana con su IC 95 %."""
    rng = np.random.default_rng(SEED)
    err = b.assign(e=(b["log_pred"] - b["log_views"]).abs()).pivot(index="video_id", columns="model", values="e")
    pick = rng.integers(0, len(err), (10_000, len(err)))
    out = []
    for name in LABELS:
        g, e = b[b["model"] == name], err[name].to_numpy()
        gain = err[BASE].to_numpy() - e
        lo, hi = np.percentile(gain[pick].mean(1), [2.5, 97.5])
        out.append(dict(sample=label, model=name, label=LABELS[name], n=len(e), mae_log10=e.mean(), error_factor=10 ** e.mean(),
                        within_x2=(e <= np.log10(2)).mean(), spearman=np.nan if name == BASE else spearman(g["log_pred"], g["log_views"]),
                        gain_vs_median=gain.mean(), gain_low=lo, gain_high=hi))
    return pd.DataFrame(out)


def forecast(v: pd.DataFrame, s: pd.DataFrame, b: pd.DataFrame, written_on: str) -> pd.DataFrame:
    """Pronóstico de las tandas nuevas con intervalo sacado de los errores de la validación (no del ajuste)."""
    new = v[v["tanda"].isin(NEW_BATCHES)].sort_values("episode_number").reset_index(drop=True)
    X, y = features(s), np.log10(s["views"].to_numpy())
    m = models()
    pred = m[PRIMARY].fit(X, y).predict(features(new))
    base = m[BASE].fit(X, y).predict(features(new))
    g = b[b["model"] == PRIMARY]
    q = np.quantile((g["log_pred"] - g["log_views"]).abs(), INTERVAL)
    r = lambda x: np.round(10 ** x).astype(int)  # noqa: E731
    return pd.DataFrame(dict(written_on=written_on, video_id=new["video_id"], episode_number=new["episode_number"],
                             tanda=new["tanda"].astype(int), hook_format=new["hook_format"], theme=new["theme"],
                             model=PRIMARY, n_train=len(s), views_pred=r(pred), views_low=r(pred - q), views_high=r(pred + q),
                             baseline_pred=r(base)))


def score_forecast(f: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """Compara el pronóstico congelado con las vistas reales. Vacío hasta que cada video tenga 7 días."""
    real = sample(p, "youtube_shorts", MAIN_H, new=True).set_index("video_id")["views"]
    d = f[["video_id", "episode_number", "views_pred", "views_low", "views_high", "baseline_pred"]].copy()
    d["views_real"] = d["video_id"].map(real)
    d["model_error"] = (np.log10(d["views_pred"]) - np.log10(d["views_real"])).abs()
    d["baseline_error"] = (np.log10(d["baseline_pred"]) - np.log10(d["views_real"])).abs()
    d["inside"] = d["views_real"].between(d["views_low"], d["views_high"]).where(d["views_real"].notna())
    return d


def build(out_dir: Path = OUT) -> dict[str, int]:
    v, p = load()
    wide, main = (sample(p, "youtube_shorts", h) for h in (WIDE_H, MAIN_H))
    b = backtest(wide)
    sc = pd.concat([scores(b, "4 días o más"), scores(backtest(main), "7 días o más")], ignore_index=True)
    path = out_dir / "forecast.csv"
    if not path.exists():
        forecast(v, wide, b, date.today().isoformat()).to_csv(path, index=False, encoding="utf-8", lineterminator="\n")
    tables = {"model_backtest": b, "model_scores": sc, "forecast_result": score_forecast(pd.read_csv(path), p)}
    for name, df in tables.items():
        df.round(4).to_csv(out_dir / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n")
    return {n: len(d) for n, d in tables.items()}
