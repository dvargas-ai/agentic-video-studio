"""Fase 4: de la base normalizada (SQLite) a un modelo estrella para BI y una tabla analítica por video.

Lee data/hitl.sqlite (hay que correr `build-db` antes) y escribe CSV en data/marts/:

  Dimensiones   dim_video · dim_platform · dim_date
  Hechos        fact_publication      una fila por publicación, en su última lectura
                fact_window           vistas por publicación y ventana fija (1h, 24h, 72h, 7d, 30d)
                fact_hourly_views     curva hora a hora desde la publicación (TikTok)
                fact_daily_views      vistas por día natural (TikTok)
                fact_cost             un importe por video, concepto y tipo de cifra
                fact_production_run   una ejecución de Blender o de montaje
                fact_agent_usage      uso diario de los agentes (solo contadores)
                fact_video_summary    una fila por video: coste pagado con gastos generales y producción
  Analítica     video_analytics       una fila por video, todo junto, para análisis y modelos

Reglas: no se inventan valores (NULL se queda NULL), las métricas que no significan lo mismo en
cada red no se suman entre redes, y cada fila conserva la edad de la publicación al leerla.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .config import DATA, DB_PATH

MARTS = DATA / "marts"
MATURE_HOURS = 168  # 7 días: a partir de aquí una publicación se considera «madura» para comparar

PLATFORMS = pd.DataFrame([
    # platform, familia, nombre, métrica de retención propia
    ("tiktok", "tiktok", "TikTok", "tiktok_watched_full_video",
     "% de vistas que llegan al final del video"),
    ("youtube_shorts", "youtube", "YouTube Shorts", "youtube_shorts_stayed_to_watch",
     "% de gente que se queda a mirar en vez de deslizar"),
    ("youtube", "youtube", "YouTube (largo)", None, None),
    ("instagram", "instagram", "Instagram Reels", None,
     "Instagram no da una retención comparable en el panel capturado"),
], columns=["platform", "platform_family", "platform_name", "retention_metric", "retention_meaning"])


def _read(con: sqlite3.Connection, sql: str) -> pd.DataFrame:
    return pd.read_sql_query(sql, con)


def _local(ts: pd.Series) -> pd.Series:
    """Las fechas ya vienen con desfase −05:00; se quedan en hora local de Ecuador sin zona."""
    return pd.to_datetime(ts.str.slice(0, 19), errors="coerce")


def _date_key(ts: pd.Series) -> pd.Series:
    return ts.dt.strftime("%Y%m%d").astype("Int64")


# ── dimensiones ────────────────────────────────────────────────────────────────────────────

def dim_video(con) -> pd.DataFrame:
    v = _read(con, """
        SELECT v.video_id, v.episode_number, v.title, v.universe, v.format, v.duration_seconds, v.status,
               v.render_engine, c.tanda, c.hook_format, c.theme, c.sabias_que,
               MIN(p.published_at) AS first_published_at, COUNT(p.publication_id) AS publications
        FROM videos v
        LEFT JOIN episode_catalog c ON c.video_id = v.video_id
        LEFT JOIN publications p ON p.video_id = v.video_id
        GROUP BY v.video_id ORDER BY v.video_id""")
    voices = pd.read_csv(DATA / "catalog" / "voices.csv", usecols=["episode_number", "voice_provider", "script_chars"])
    v = v.merge(voices, on="episode_number", how="left")
    # Título para enseñar: neutro donde el original lleva groserías; `title` conserva siempre el original.
    neutral = pd.read_csv(DATA / "catalog" / "display_titles.csv").set_index("video_id")["display_title"]
    v.insert(3, "display_title", v["video_id"].map(neutral).fillna(v["title"]))
    first = _local(v["first_published_at"])
    v["first_published_at"] = first
    v["publish_date_key"] = _date_key(first)
    v["publish_hour"] = first.dt.hour.astype("Int64")
    v["publish_weekday"] = first.dt.day_of_week.astype("Int64")  # 0 = lunes
    v["duration_bucket"] = pd.cut(v["duration_seconds"], [0, 20, 30, 45, 1e9],
                                  labels=["<20 s", "20–30 s", "30–45 s", ">45 s"], right=False).astype("string")
    v["tanda"] = v["tanda"].astype("Int64")
    v["sabias_que"] = v["sabias_que"].astype("Int64")
    return v


def dim_date(start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    days = pd.date_range(start.normalize(), end.normalize(), freq="D")
    nombres = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
    return pd.DataFrame({
        "date_key": days.strftime("%Y%m%d").astype(int),
        "date": days.date,
        "year": days.year, "month": days.month, "day": days.day,
        "iso_week": days.isocalendar().week.to_numpy(),
        "weekday": days.day_of_week,
        "weekday_name": [nombres[d] for d in days.day_of_week],
        "is_weekend": days.day_of_week >= 5,
    })


# ── hechos ─────────────────────────────────────────────────────────────────────────────────

def fact_publication(con) -> pd.DataFrame:
    p = _read(con, "SELECT * FROM v_publication_latest ORDER BY publication_id")
    p = p.merge(PLATFORMS[["platform", "platform_family"]], on="platform", how="left")
    rounded = _read(con, """
        SELECT DISTINCT publication_id FROM v_latest_metrics
        WHERE notes LIKE '%redondeado%' AND metric_name IN ('youtube_views_content_list', 'tiktok_views', 'instagram_views')""")
    p["views_rounded"] = p["publication_id"].isin(rounded["publication_id"])
    pub = _local(p["published_at"])
    p["published_at"] = pub
    p["observed_at"] = _local(p["observed_at"])
    p["publish_date_key"] = _date_key(pub)
    p["is_mature_7d"] = p["age_hours"] >= MATURE_HOURS
    # Tasas: solo con lo que todas las redes miden igual (me gusta + comentarios).
    views = p["views"].where(p["views"] > 0)
    p["like_comment_rate"] = ((p["likes"].fillna(0) + p["comments"].fillna(0)) / views).round(5)
    p["share_rate"] = (p["shares"] / views).round(5)        # YouTube no da compartidos: NULL
    p["save_rate"] = (p["saves"] / views).round(5)
    p["follow_per_1k_views"] = (p["follows"] / views * 1000).round(3)
    p["views_per_hour_alive"] = (p["views"] / p["age_hours"].where(p["age_hours"] > 0)).round(2)
    p["retention_pct"] = p["yt_stayed_pct"].combine_first(p["tt_full_watch_pct"])
    return p.drop(columns=["platform_post_id"])


def fact_window(con) -> pd.DataFrame:
    """Vistas en las ventanas fijas. Solo lecturas reales dentro de tolerancia (ver metodología)."""
    w = _read(con, """
        SELECT s.publication_id, p.video_id, p.platform, s.target_window, s.observed_at, s.metric_name,
               s.metric_value AS views
        FROM performance_snapshots s JOIN publications p ON p.publication_id = s.publication_id
        WHERE s.target_window IS NOT NULL AND s.target_window <> ''
          AND s.metric_name IN ('tiktok_views', 'instagram_views', 'youtube_views_analytics',
                                'youtube_views_content_list', 'tiktok_views_chart')
          AND s.metric_scope = 'acumulado_publicacion'""")
    # Si hay dos lecturas de vistas para la misma ventana (YouTube: analítica y lista), manda la analítica.
    prio = {"youtube_views_analytics": 0, "tiktok_views": 0, "instagram_views": 0,
            "tiktok_views_chart": 1, "youtube_views_content_list": 2}
    w["_p"] = w["metric_name"].map(prio)
    w = (w.sort_values(["publication_id", "target_window", "_p"])
          .drop_duplicates(["publication_id", "target_window"]).drop(columns="_p"))
    w["observed_at"] = _local(w["observed_at"])
    w["window_hours"] = w["target_window"].map({"1h": 1, "24h": 24, "72h": 72, "7d": 168, "30d": 720})
    return w.rename(columns={"metric_name": "source_metric"}).reset_index(drop=True)


def fact_hourly_views(con) -> pd.DataFrame:
    h = _read(con, """
        SELECT s.publication_id, p.video_id, p.published_at, s.observed_at, s.metric_value AS views
        FROM performance_snapshots s JOIN publications p ON p.publication_id = s.publication_id
        WHERE s.metric_scope = 'intervalo_hora_desde_publicacion'""")
    pub, obs = _local(h["published_at"]), _local(h["observed_at"])
    # observed_at marca el final de cada casilla: hour_index = 1 es la primera hora tras publicar.
    h["hour_index"] = ((obs - pub).dt.total_seconds() / 3600).round().astype(int)
    h = h.sort_values(["publication_id", "hour_index"])
    h["cumulative_views"] = h.groupby("publication_id")["views"].cumsum()
    return h[["publication_id", "video_id", "hour_index", "views", "cumulative_views"]].reset_index(drop=True)


def fact_daily_views(con) -> pd.DataFrame:
    d = _read(con, """
        SELECT s.publication_id, p.video_id, p.platform, s.observed_at, s.metric_value AS views
        FROM performance_snapshots s JOIN publications p ON p.publication_id = s.publication_id
        WHERE s.metric_scope = 'intervalo_dia_calendario'""")
    d["date_key"] = _date_key(_local(d["observed_at"]))
    return (d.groupby(["publication_id", "video_id", "platform", "date_key"], as_index=False)["views"].max()
             .sort_values(["publication_id", "date_key"]).reset_index(drop=True))


def fact_cost(con) -> pd.DataFrame:
    c = _read(con, "SELECT cost_id, video_id, category, amount, currency, amount_type FROM costs ORDER BY cost_id")
    c["provisional"] = c["amount_type"].eq("prorrateo_suscripcion")
    return c


def fact_production_run(con) -> pd.DataFrame:
    r = _read(con, """
        SELECT run_id, video_id, stage, status, engine, device, res_x, res_y, started_at, duration_seconds,
               frames_processed, s_per_frame_total, s_per_frame_steady, overlapping_runs
        FROM production_runs ORDER BY run_id""")
    start = _local(r["started_at"])
    r["started_at"] = start
    r["date_key"] = _date_key(start)
    r["is_render"] = r["stage"].str.match(r"^(render|reparar_|fotos|foto_|cam)", na=False)
    return r


def fact_agent_usage(con) -> pd.DataFrame:
    a = _read(con, "SELECT * FROM agent_usage")
    a["date_key"] = a["usage_date"].str.replace("-", "").astype(int)
    a["processed_tokens"] = a["input_tokens"] + a["cache_write_tokens"] + a["output_tokens"]
    return a.drop(columns=["usage_date"])


def fact_video_summary(va: pd.DataFrame) -> pd.DataFrame:
    """Una fila por video con las cifras que ya calculan las vistas SQL (coste con gastos generales, render final)."""
    cols = ["video_id", "paid_total", "api_equivalent", "electricity_est", "human_messages", "logged_hours",
            "final_render_minutes", "final_s_per_frame_steady", "fix_runs"]
    return va[cols].sort_values("video_id").reset_index(drop=True)


def add_video_flags(dv: pd.DataFrame, va: pd.DataFrame) -> pd.DataFrame:
    """Lleva a dim_video las dos marcas que el dashboard necesita para no comparar lo incomparable."""
    return dv.merge(va[["video_id", "is_mature_7d", "cost_covered"]], on="video_id", how="left")


# ── tabla analítica ────────────────────────────────────────────────────────────────────────

def video_analytics(dv: pd.DataFrame, fp: pd.DataFrame, fw: pd.DataFrame, con) -> pd.DataFrame:
    fam = fp.assign(fam=fp["platform_family"])
    per = fam.pivot_table(index="video_id", columns="fam",
                          values=["views", "age_hours", "like_comment_rate", "share_rate"], aggfunc="max")
    per.columns = [f"{m}_{f}" for m, f in per.columns]
    tot = fp.groupby("video_id").agg(views_total=("views", "sum"), likes_total=("likes", "sum"),
                                     comments_total=("comments", "sum"), follows_total=("follows", "sum"),
                                     min_age_hours=("age_hours", "min"))
    ret = fp.pivot_table(index="video_id", values=["yt_stayed_pct", "tt_full_watch_pct", "tt_avg_watch_s"],
                         aggfunc="max")
    early = fw[fw["target_window"].isin(["1h", "24h", "7d"])].pivot_table(
        index="video_id", columns=["platform", "target_window"], values="views", aggfunc="max")
    early.columns = [f"views_{w}_{p}" for p, w in early.columns]

    cost = _read(con, "SELECT video_id, paid_total, paid_voice, electricity_est, api_equivalent FROM v_video_cost")
    hitl = _read(con, "SELECT video_id, human_messages, processed_tokens FROM v_video_hitl")
    prod = _read(con, "SELECT video_id, logged_hours, final_render_minutes, final_s_per_frame_steady, fix_runs "
                      "FROM v_production_summary")

    out = dv.set_index("video_id")
    for part in (per, tot, ret, early, cost.set_index("video_id"), hitl.set_index("video_id"), prod.set_index("video_id")):
        out = out.join(part, how="left")
    out["is_mature_7d"] = out["min_age_hours"] >= MATURE_HOURS
    # Sin uso de agentes registrado (videos anteriores a los registros), el coste no es 0: es desconocido.
    out["cost_covered"] = out["api_equivalent"].fillna(0) > 0
    for col in ("paid_total", "api_equivalent"):
        out[col] = out[col].where(out["cost_covered"])
    v = out["views_total"].where(out["views_total"] > 0)
    out["paid_per_1k_views"] = (out["paid_total"] / v * 1000).round(4)
    out["api_equiv_per_1k_views"] = (out["api_equivalent"] / v * 1000).round(4)
    out["hook_format"] = out["hook_format"].fillna("sin_clasificar")
    return out.reset_index()


# ── orquestación ───────────────────────────────────────────────────────────────────────────

def build(db: Path = DB_PATH, out_dir: Path = MARTS) -> dict[str, int]:
    if not db.exists():
        raise FileNotFoundError(f"{db} no existe: corre antes `python -m hitl_analytics build-db`")
    con = sqlite3.connect(db)
    dv = dim_video(con)
    fp = fact_publication(con)
    fw = fact_window(con)
    va = video_analytics(dv, fp, fw, con)
    tables = {
        "dim_video": add_video_flags(dv, va),
        "dim_platform": PLATFORMS,
        "fact_publication": fp,
        "fact_window": fw,
        "fact_hourly_views": fact_hourly_views(con),
        "fact_daily_views": fact_daily_views(con),
        "fact_cost": fact_cost(con),
        "fact_production_run": fact_production_run(con),
        "fact_agent_usage": fact_agent_usage(con),
        "fact_video_summary": fact_video_summary(va),
        "video_analytics": va,
    }
    keys = pd.concat([
        pd.to_datetime(tables["fact_agent_usage"]["date_key"].astype(str), format="%Y%m%d"),
        tables["fact_publication"]["observed_at"], tables["fact_publication"]["published_at"],
        tables["fact_production_run"]["started_at"],
    ]).dropna()
    tables["dim_date"] = dim_date(keys.min(), keys.max())
    con.close()

    out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(out_dir / f"{name}.csv", index=False, encoding="utf-8", lineterminator="\n",
                  date_format="%Y-%m-%d %H:%M:%S")
    return {n: len(df) for n, df in tables.items()}
