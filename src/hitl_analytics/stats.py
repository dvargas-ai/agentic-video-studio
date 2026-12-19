"""Fase 6: contrastes estadísticos sobre data/marts/ → data/analysis/.

Muestra principal: la etapa de formatos (U2_EP007 en adelante) con 7 días o más en la red que se analiza.
Muestra ampliada (sensibilidad): 4 días o más. Las vistas tienen cola larga, así que se trabaja con rangos,
medianas y logaritmos, y los valores p salen de permutaciones: no se supone normalidad.

Las preguntas principales se corrigen juntas (Holm); el resto son controles o exploración. Las hipótesis de
formato y tema nacieron mirando el dashboard, o sea, estos mismos datos: aquí no quedan confirmadas. Se
confirman o se caen con las tandas 8 y 9 (ver PREDICTIONS). Todo es observacional: no prueba causas.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import DATA

MARTS, OUT = DATA / "marts", DATA / "analysis"
SEED, N_PERM, N_BOOT = 20261219, 20_000, 10_000
MAIN_H, WIDE_H = 168, 96
SITUATION = {"si_situacion", "cuando_situacion"}
SOCIAL = {"familia", "verguenza"}
# Escritas el 2026-12-19, antes de que las tandas 8 y 9 tengan datos maduros (solo se conocía la primera hora de
# U2_EP057). Se evalúan con 7 días en YouTube. key -> (texto, criterio de acierto)
NEW_BATCHES = (8, 9)
PREDICTIONS = {
    "retencion": ("Entre los videos nuevos, más retención irá con más vistas en YouTube", "Spearman > 0,4"),
    "situacion": ("La mediana de «Si te pasa…/Cuando…» superará a la de los otros formatos", "razón de medianas > 1,5"),
    "social": ("La mediana de familia y vergüenza superará a la de los otros temas", "razón de medianas > 1,5"),
}


# ── herramientas ───────────────────────────────────────────────────────────────────────────

def rank(x) -> np.ndarray:
    """Rangos con empates promediados."""
    _, inv, cnt = np.unique(np.asarray(x, float), return_inverse=True, return_counts=True)
    return (np.cumsum(cnt) - (cnt - 1) / 2)[inv]


def corr(a, b) -> float:
    a, b = a - a.mean(), b - b.mean()
    d = np.sqrt((a @ a) * (b @ b))
    return float(a @ b / d) if d > 0 else np.nan


def spearman(x, y) -> float:
    return corr(rank(x), rank(y))


def residual(y: np.ndarray, controls: list[np.ndarray]) -> np.ndarray:
    X = np.column_stack([np.ones(len(y)), *controls])
    return y - X @ np.linalg.lstsq(X, y, rcond=None)[0]


def spearman_test(x, y, controls=()) -> dict:
    """Correlación de Spearman (parcial si hay controles) con p por permutación e IC 95 % por bootstrap."""
    rng = np.random.default_rng(SEED)
    cols = [np.asarray(c, float) for c in (x, y, *controls)]
    n = len(cols[0])

    def stat(c):
        r = [rank(v) for v in c]
        return corr(residual(r[0], r[2:]), residual(r[1], r[2:])) if len(r) > 2 else corr(r[0], r[1])

    obs = stat(cols)
    ranks = [rank(v) for v in cols]
    a, b = (residual(ranks[0], ranks[2:]), residual(ranks[1], ranks[2:])) if controls else ranks[:2]
    perm = np.array([corr(a, rng.permutation(b)) for _ in range(N_PERM)])
    boot = []
    for _ in range(N_BOOT):
        i = rng.integers(0, n, n)
        boot.append(stat([c[i] for c in cols]))
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    loo = [stat([np.delete(c, i) for c in cols]) for i in range(n)]
    return dict(n=n, effect=obs, loo_min=min(loo), loo_max=max(loo), ci_low=lo, ci_high=hi, p=(np.sum(np.abs(perm) >= abs(obs) - 1e-12) + 1) / (N_PERM + 1))


def group_test(y, mask, strata=None) -> dict:
    """Compara dos grupos. Efecto: cuántas veces mayor es la mediana. p: permutación de la diferencia de medias
    de log(vistas), barajando solo dentro de cada estrato si se dan."""
    rng = np.random.default_rng(SEED)
    y, mask = np.asarray(y, float), np.asarray(mask, bool)
    ly = np.log(y)
    strata = np.zeros(len(y)) if strata is None else np.asarray(strata)
    groups = [np.flatnonzero(strata == s) for s in np.unique(strata)]
    # Un estrato sin los dos grupos no aporta información a la comparación.
    groups = [g for g in groups if 0 < mask[g].sum() < len(g)]
    used = np.concatenate(groups) if groups else np.array([], int)
    if not len(used):
        return dict(n=0)

    def stat(m):
        w = [(len(g), ly[g][m[g]].mean() - ly[g][~m[g]].mean()) for g in groups]
        return sum(k * d for k, d in w) / sum(k for k, _ in w)

    obs, hits = stat(mask), 0
    for _ in range(N_PERM):
        m = mask.copy()
        for g in groups:
            m[g] = rng.permutation(mask[g])
        hits += abs(stat(m)) >= abs(obs) - 1e-12
    a, b = y[used][mask[used]], y[used][~mask[used]]
    boot = [np.median(rng.choice(a, len(a))) / np.median(rng.choice(b, len(b))) for _ in range(N_BOOT)]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    loo = ([np.median(np.delete(a, i)) / np.median(b) for i in range(len(a))]
           + [np.median(a) / np.median(np.delete(b, i)) for i in range(len(b))])
    return dict(n=len(used), loo_min=min(loo), loo_max=max(loo), n_a=len(a), n_b=len(b), median_a=np.median(a), median_b=np.median(b),
                effect=np.median(a) / np.median(b), ci_low=lo, ci_high=hi, p=(hits + 1) / (N_PERM + 1),
                superiority=float((np.greater.outer(a, b) + 0.5 * np.equal.outer(a, b)).mean()))


def holm(p: pd.Series) -> pd.Series:
    order = p.sort_values().index
    adj = (p[order] * np.arange(len(p), 0, -1)).cummax().clip(upper=1)
    return adj.reindex(p.index)


# ── datos ──────────────────────────────────────────────────────────────────────────────────

def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    v = pd.read_csv(MARTS / "video_analytics.csv")
    p = pd.read_csv(MARTS / "fact_publication.csv", parse_dates=["published_at"])
    p = p[p["platform"] != "youtube"]
    cols = ["video_id", "episode_number", "display_title", "tanda", "hook_format", "theme", "duration_seconds",
            "paid_total", "human_messages", "final_render_minutes"]
    return v, p.merge(v[cols], on="video_id")


def sample(p: pd.DataFrame, platform: str, hours: int = MAIN_H, new: bool = False) -> pd.DataFrame:
    """Videos de la etapa de formatos en una red. Las tandas de PREDICTIONS van aparte (new=True): no se mezclan."""
    s = p[(p["platform"] == platform) & p["tanda"].notna() & (p["tanda"].isin(NEW_BATCHES) == new) & (p["age_hours"] >= hours) & (p["views"] > 0)]
    # Una fila por video: si se publicó dos veces en la red, cuenta la de más vistas.
    s = s.sort_values("views").drop_duplicates("video_id", keep="last").sort_values("published_at").copy()
    s["day"] = (s["published_at"] - s["published_at"].min()).dt.total_seconds() / 86400
    s["situation"] = s["hook_format"].isin(SITUATION)
    s["social"] = s["theme"].isin(SOCIAL)
    return s.reset_index(drop=True)


# ── preguntas ──────────────────────────────────────────────────────────────────────────────

def questions(p: pd.DataFrame, hours: int) -> list[dict]:
    yt, tt, ig = (sample(p, k, hours) for k in ("youtube_shorts", "tiktok", "instagram"))
    rows = []

    def add(key, question, kind, primary, result):
        rows.append(dict(key=key, question=question, effect_kind=kind, primary=primary, **result))

    R, M = "Spearman", "veces la mediana"
    # Principales
    add("yt_retencion", "YouTube: ¿más gente que se queda a mirar va con más vistas?", R, True,
        spearman_test(yt["yt_stayed_pct"], yt["views"]))
    add("yt_situacion", "YouTube: ¿«Si te pasa…/Cuando…» rinde más que los otros formatos?", M, True,
        group_test(yt["views"], yt["situation"]))
    add("yt_social", "YouTube: ¿familia y vergüenza rinden más que los otros temas?", M, True,
        group_test(yt["views"], yt["social"]))
    add("yt_duracion", "YouTube: ¿los videos más largos retienen menos?", R, True,
        spearman_test(yt["duration_seconds"], yt["yt_stayed_pct"]))
    tr = tt[tt["tt_full_watch_pct"].notna()]
    add("tt_duracion", "TikTok: ¿los videos más largos se ven menos veces enteros?", R, True,
        spearman_test(tr["duration_seconds"], tr["tt_full_watch_pct"]))
    both = yt.merge(ig[["video_id", "views"]], on="video_id", suffixes=("", "_ig"))
    add("yt_ig", "¿Lo que funciona en YouTube funciona también en Instagram?", R, True,
        spearman_test(both["views"], both["views_ig"]))
    # Controles de las anteriores
    add("situacion_retencion", "YouTube: ¿«Si te pasa…/Cuando…» retiene más? (efecto = razón de medianas del %)", M, False,
        group_test(yt["yt_stayed_pct"], yt["situation"]))
    add("yt_situacion_sin_ret", "…el formato, descontando la retención", R, False,
        spearman_test(yt["situation"], yt["views"], (yt["yt_stayed_pct"],)))
    add("yt_retencion_dentro", "…la retención, solo entre los formatos que no son «Si te pasa…/Cuando…»", R, False,
        spearman_test(yt.loc[~yt["situation"], "yt_stayed_pct"], yt.loc[~yt["situation"], "views"]))
    add("yt_retencion_ctrl", "…la retención, descontando la fecha y la duración", R, False,
        spearman_test(yt["yt_stayed_pct"], yt["views"], (yt["day"], yt["duration_seconds"])))
    add("yt_situacion_ctrl", "…el formato, comparando solo dentro de la misma tanda", M, False,
        group_test(yt["views"], yt["situation"], yt["tanda"]))
    add("yt_social_ctrl", "…el tema, comparando solo dentro de la misma tanda", M, False,
        group_test(yt["views"], yt["social"], yt["tanda"]))
    add("yt_fecha", "YouTube: ¿los videos más recientes tienen más vistas?", R, False, spearman_test(yt["day"], yt["views"]))
    # Exploratorias
    bt = yt.merge(tt[["video_id", "views"]], on="video_id", suffixes=("", "_tt"))
    add("yt_tt", "¿Lo que funciona en YouTube funciona también en TikTok?", R, False,
        spearman_test(bt["views"], bt["views_tt"]))
    add("ig_situacion", "Instagram: ¿«Si te pasa…/Cuando…» rinde más?", M, False, group_test(ig["views"], ig["situation"]))
    add("tt_situacion", "TikTok: ¿«Si te pasa…/Cuando…» rinde más?", M, False, group_test(tt["views"], tt["situation"]))
    for col, text in (("paid_total", "gastar más"), ("human_messages", "más mensajes del director"),
                      ("final_render_minutes", "más minutos de render")):
        s = yt[yt[col].notna()]
        add(f"yt_{col}", f"YouTube: ¿{text} va con más vistas?", R, False, spearman_test(s[col], s["views"]))
    return rows


def growth(p: pd.DataFrame) -> pd.DataFrame:
    """¿Siguen creciendo las vistas pasados unos días? Compara los dos últimos cortes completos."""
    s = pd.read_csv(DATA / "processed" / "performance_snapshots.csv", low_memory=False)
    names = {"youtube_shorts": "youtube_views_content_list", "tiktok": "tiktok_views", "instagram": "instagram_views"}
    out = []
    for plat, metric in names.items():
        x = s[(s["metric_name"] == metric) & (s["metric_scope"] == "acumulado_publicacion")].copy()
        x["t"] = pd.to_datetime(x["observed_at"].str.slice(0, 19))
        x = x.sort_values("t").groupby("publication_id").tail(2)
        g = x.groupby("publication_id").agg(v0=("metric_value", "first"), v1=("metric_value", "last"),
                                            t0=("t", "first"), t1=("t", "last"))
        g = g[g["t1"] > g["t0"]].join(p.set_index("publication_id")[["platform", "published_at"]], how="inner")
        g = g[g["platform"] == plat]
        g["age0"] = (g["t0"] - g["published_at"]).dt.total_seconds() / 86400
        g["pct_per_day"] = (g["v1"] / g["v0"] - 1) * 100 / ((g["t1"] - g["t0"]).dt.total_seconds() / 86400)
        g["age_band"] = pd.cut(g["age0"], [0, 4, 7, 14, 99], labels=["<4 d", "4–7 d", "7–14 d", ">14 d"])
        b = g.groupby("age_band", observed=True)["pct_per_day"].agg(["count", "median", "max"]).reset_index()
        out.append(b.assign(platform=plat))
    r = pd.concat(out).rename(columns={"count": "n", "median": "median_pct_per_day", "max": "max_pct_per_day"})
    return r[["platform", "age_band", "n", "median_pct_per_day", "max_pct_per_day"]]


def concentration(p: pd.DataFrame) -> pd.DataFrame:
    """Qué parte de las vistas se lleva el 10 % y el 20 % de videos con más vistas en cada red (todos los publicados)."""
    out = []
    for plat, g in p.groupby("platform"):
        v = np.sort(g.groupby("video_id")["views"].sum().to_numpy())[::-1]
        for q in (0.1, 0.2):
            k = max(1, round(len(v) * q))
            out.append(dict(platform=plat, videos=len(v), top_share=q, top_n=k, views_share=v[:k].sum() / v.sum()))
    return pd.DataFrame(out)


def combos(p: pd.DataFrame) -> pd.DataFrame:
    """Formato × tema en YouTube: los dos efectos van casi siempre juntos, así que no se pueden separar."""
    yt = sample(p, "youtube_shorts", WIDE_H)
    g = yt.groupby(["situation", "social"])
    return g.agg(n=("views", "size"), median_views=("views", "median"), median_stayed=("yt_stayed_pct", "median")).reset_index()


def spread(p: pd.DataFrame) -> pd.DataFrame:
    """Cuánto se reparten las vistas en cada red: mediana, cuartiles y máximo."""
    out = []
    for plat in ("youtube_shorts", "instagram", "tiktok"):
        s = sample(p, plat, WIDE_H)["views"]
        q1, q3 = s.quantile([0.25, 0.75])
        out.append(dict(platform=plat, n=len(s), q1=q1, median=s.median(), q3=q3, max=s.max(), q3_over_q1=q3 / q1))
    return pd.DataFrame(out)


def predictions(p: pd.DataFrame) -> pd.DataFrame:
    """Estado de las predicciones. Mientras falten videos por madurar, el resultado queda vacío."""
    planned = pd.read_csv(DATA / "catalog" / "episodes.csv")["tanda"].isin(NEW_BATCHES).sum()
    s = sample(p, "youtube_shorts", MAIN_H, new=True)
    rows = []
    for key, (text, rule) in PREDICTIONS.items():
        row = dict(key=key, prediction=text, rule=rule, written_on="2026-12-19", videos_planned=planned,
                   videos_mature=len(s), result=None, hit=None)
        if len(s) == planned:
            if key == "retencion":
                row["result"] = spearman(s["yt_stayed_pct"], s["views"])
                row["hit"] = row["result"] > 0.4
            else:
                m = s["situation" if key == "situacion" else "social"]
                row["result"] = s.loc[m, "views"].median() / s.loc[~m, "views"].median()
                row["hit"] = row["result"] > 1.5
        rows.append(row)
    return pd.DataFrame(rows)


def build(out_dir: Path = OUT) -> dict[str, int]:
    _, p = load()
    main = pd.DataFrame(questions(p, MAIN_H))
    prim = main["primary"]
    main.loc[prim, "p_holm"] = holm(main.loc[prim, "p"])
    wide = pd.DataFrame(questions(p, WIDE_H)).set_index("key")
    for c in ("n", "effect", "p"):
        main[f"{c}_wide"] = main["key"].map(wide[c])
    tables = {"tests": main, "growth": growth(p), "concentration": concentration(p), "combos": combos(p),
              "spread": spread(p), "predictions": predictions(p)}
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        num = df.select_dtypes("float").columns
        df[num] = df[num].round(4)
        df.to_csv(out_dir / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n")
    return {n: len(d) for n, d in tables.items()}
