-- Modelo relacional de hitl-content-analytics (SQLite).
-- Las fechas se guardan como texto ISO 8601 con desplazamiento (America/Guayaquil, -05:00).
-- NULL = sin evidencia. Ninguna cifra se rellena por estimación.

PRAGMA foreign_keys = ON;

CREATE TABLE videos (
    video_id            TEXT PRIMARY KEY CHECK (video_id GLOB 'ING-[0-9][0-9][0-9]'),
    channel             TEXT NOT NULL,
    title               TEXT NOT NULL,
    format              TEXT,
    universe            TEXT,
    episode_number      TEXT,
    duration_seconds    REAL CHECK (duration_seconds > 0),
    created_at          TEXT,
    approved_at         TEXT,
    status              TEXT,
    source_type         TEXT NOT NULL,
    source_ref          TEXT NOT NULL,
    master_width        INTEGER,
    master_height       INTEGER,
    master_fps          REAL,
    master_frames       INTEGER,
    render_engine       TEXT,
    render_device       TEXT,
    render_samples      INTEGER,
    render_width        INTEGER,
    render_height       INTEGER,
    render_source_ref   TEXT
);

-- Atributos editoriales (catálogo manual): solo para los videos clasificados.
CREATE TABLE episode_catalog (
    video_id        TEXT PRIMARY KEY REFERENCES videos(video_id),
    episode_number  TEXT NOT NULL,
    tanda           INTEGER NOT NULL,
    hook_format     TEXT NOT NULL,
    theme           TEXT NOT NULL,
    sabias_que      INTEGER NOT NULL CHECK (sabias_que IN (0, 1)),
    theme_source    TEXT NOT NULL
);

CREATE TABLE publications (
    publication_id    TEXT PRIMARY KEY CHECK (publication_id GLOB 'ING-PUB-[0-9][0-9][0-9]'),
    video_id          TEXT NOT NULL REFERENCES videos(video_id),
    platform          TEXT NOT NULL CHECK (platform IN ('tiktok', 'youtube', 'youtube_shorts', 'instagram')),
    platform_post_id  TEXT NOT NULL,
    published_at      TEXT,
    status            TEXT,
    source_type       TEXT NOT NULL,
    source_ref        TEXT NOT NULL,
    notes             TEXT,
    UNIQUE (platform, platform_post_id)
);

CREATE TABLE performance_snapshots (
    snapshot_id     INTEGER PRIMARY KEY,
    publication_id  TEXT NOT NULL REFERENCES publications(publication_id),
    target_window   TEXT CHECK (target_window IN ('1h', '24h', '72h', '7d', '30d')),
    target_at       TEXT,
    observed_at     TEXT NOT NULL,
    metric_name     TEXT NOT NULL,
    metric_value    REAL NOT NULL,
    metric_unit     TEXT NOT NULL CHECK (metric_unit IN ('count', 'percent', 'hours', 'seconds')),
    metric_scope    TEXT NOT NULL,
    source_type     TEXT NOT NULL,
    source_ref      TEXT NOT NULL,
    notes           TEXT,
    UNIQUE (publication_id, metric_name, metric_scope, observed_at)
);
CREATE INDEX ix_snap_metric ON performance_snapshots (metric_name, publication_id, observed_at);

CREATE TABLE account_snapshots (
    account_snapshot_id INTEGER PRIMARY KEY,
    channel         TEXT NOT NULL,
    platform        TEXT NOT NULL,
    observed_at     TEXT NOT NULL,
    metric_name     TEXT NOT NULL,
    metric_value    REAL NOT NULL,
    metric_unit     TEXT NOT NULL,
    metric_scope    TEXT NOT NULL,
    source_type     TEXT NOT NULL,
    source_ref      TEXT NOT NULL,
    notes           TEXT,
    UNIQUE (channel, platform, metric_name, metric_scope, observed_at)
);

CREATE TABLE production_runs (
    run_id                      TEXT PRIMARY KEY CHECK (run_id GLOB 'ING-RUN-[0-9][0-9][0-9]'),
    video_id                    TEXT NOT NULL REFERENCES videos(video_id),
    stage                       TEXT NOT NULL,
    tool                        TEXT,
    started_at                  TEXT,
    ended_at                    TEXT,
    duration_seconds            REAL CHECK (duration_seconds >= 0),
    status                      TEXT,
    source_type                 TEXT NOT NULL,
    source_ref                  TEXT NOT NULL,
    engine                      TEXT,
    device                      TEXT,
    samples                     INTEGER,
    res_x                       INTEGER,
    res_y                       INTEGER,
    frames_processed            INTEGER,
    first_frame_number          INTEGER,
    last_frame_number           INTEGER,
    blender_sessions            INTEGER,
    startup_plus_first_frame_s  REAL,
    s_per_frame_total           REAL,
    s_per_frame_steady          REAL,
    s_per_frame_median          REAL,
    overlapping_runs            TEXT,
    energy_wh                   REAL,
    energy_scope                TEXT,
    energy_method               TEXT
);

CREATE TABLE quality_audits (
    audit_id        TEXT PRIMARY KEY,
    video_id        TEXT NOT NULL REFERENCES videos(video_id),
    run_id          TEXT REFERENCES production_runs(run_id),
    audited_at      TEXT,
    criterion       TEXT NOT NULL,
    result          TEXT NOT NULL,
    reviewer_role   TEXT,
    notes           TEXT,
    source_type     TEXT NOT NULL,
    source_ref      TEXT NOT NULL
);

CREATE TABLE costs (
    cost_id       TEXT PRIMARY KEY,
    video_id      TEXT REFERENCES videos(video_id),
    run_id        TEXT REFERENCES production_runs(run_id),
    incurred_at   TEXT,
    category      TEXT NOT NULL,
    amount        REAL,
    currency      TEXT,
    amount_type   TEXT,
    source_type   TEXT NOT NULL,
    source_ref    TEXT NOT NULL
);

-- Uso de los agentes por día, agente, modelo, ámbito, actividad y video (solo contadores, sin texto).
CREATE TABLE agent_usage (
    agent_usage_id      INTEGER PRIMARY KEY,
    snapshot            TEXT NOT NULL,
    usage_date          TEXT NOT NULL,
    agent               TEXT NOT NULL CHECK (agent IN ('claude_code', 'codex')),
    model               TEXT,
    scope               TEXT NOT NULL CHECK (scope IN ('ingenieria_innecesaria', 'otra_marca', 'otros_proyectos')),
    activity            TEXT NOT NULL,
    video_id            TEXT REFERENCES videos(video_id),
    requests            INTEGER NOT NULL,
    input_tokens        INTEGER NOT NULL,
    cache_write_tokens  INTEGER NOT NULL,
    cache_read_tokens   INTEGER NOT NULL,
    output_tokens       INTEGER NOT NULL,
    human_messages      INTEGER NOT NULL,
    api_equivalent_usd  REAL NOT NULL
);

-- ---------------------------------------------------------------- vistas

-- Última lectura de cada métrica acumulada por publicación.
CREATE VIEW v_latest_metrics AS
SELECT s.*
FROM performance_snapshots s
JOIN (
    SELECT publication_id, metric_name, metric_scope, MAX(observed_at) AS observed_at
    FROM performance_snapshots
    GROUP BY publication_id, metric_name, metric_scope
) last USING (publication_id, metric_name, metric_scope, observed_at);

-- Una fila por publicación con sus métricas clave más recientes, normalizadas entre plataformas.
CREATE VIEW v_publication_latest AS
SELECT
    p.publication_id, p.video_id, p.platform, p.platform_post_id, p.published_at,
    MAX(m.observed_at) AS observed_at,
    ROUND((JULIANDAY(MAX(m.observed_at)) - JULIANDAY(p.published_at)) * 24, 1) AS age_hours,
    MAX(CASE WHEN m.metric_name IN ('tiktok_views', 'instagram_views', 'youtube_views_content_list')
             THEN m.metric_value END) AS views,
    MAX(CASE WHEN m.metric_name IN ('tiktok_likes', 'instagram_likes', 'youtube_likes')
             THEN m.metric_value END) AS likes,
    MAX(CASE WHEN m.metric_name IN ('tiktok_comments', 'instagram_comments', 'youtube_comments')
             THEN m.metric_value END) AS comments,
    MAX(CASE WHEN m.metric_name IN ('tiktok_shares', 'instagram_shares') THEN m.metric_value END) AS shares,
    MAX(CASE WHEN m.metric_name IN ('tiktok_saves', 'instagram_saves') THEN m.metric_value END) AS saves,
    MAX(CASE WHEN m.metric_name IN ('tiktok_new_followers', 'instagram_follows', 'youtube_subscribers_net')
             THEN m.metric_value END) AS follows,
    -- Retención: no es la misma métrica en cada red (ver docs/diccionario_de_datos.md).
    MAX(CASE WHEN m.metric_name = 'youtube_shorts_stayed_to_watch' THEN m.metric_value END) AS yt_stayed_pct,
    MAX(CASE WHEN m.metric_name = 'tiktok_watched_full_video' THEN m.metric_value END) AS tt_full_watch_pct,
    MAX(CASE WHEN m.metric_name = 'tiktok_avg_watch_time' THEN m.metric_value END) AS tt_avg_watch_s
FROM publications p
LEFT JOIN v_latest_metrics m ON m.publication_id = p.publication_id
GROUP BY p.publication_id;

-- Resumen por video: suma de las tres redes en su última lectura (no se mezclan ventanas distintas
-- dentro de una misma publicación; entre publicaciones las edades difieren, ver age_hours).
CREATE VIEW v_video_summary AS
SELECT
    v.video_id, v.episode_number, v.title, v.duration_seconds,
    c.tanda, c.hook_format, c.theme, c.sabias_que,
    COUNT(pl.publication_id) AS publications,
    SUM(pl.views) AS views_total,
    SUM(CASE WHEN pl.platform = 'tiktok' THEN pl.views END) AS views_tiktok,
    SUM(CASE WHEN pl.platform IN ('youtube', 'youtube_shorts') THEN pl.views END) AS views_youtube,
    SUM(CASE WHEN pl.platform = 'instagram' THEN pl.views END) AS views_instagram,
    SUM(pl.likes) AS likes_total,
    SUM(pl.shares) AS shares_total,
    SUM(pl.follows) AS follows_total,
    MAX(pl.yt_stayed_pct) AS yt_stayed_pct,
    MAX(pl.tt_full_watch_pct) AS tt_full_watch_pct
FROM videos v
LEFT JOIN episode_catalog c ON c.video_id = v.video_id
LEFT JOIN v_publication_latest pl ON pl.video_id = v.video_id
GROUP BY v.video_id;

-- Tiempo de producción por video: render del máster y total de horas de máquina registradas.
CREATE VIEW v_production_summary AS
SELECT
    video_id,
    COUNT(*) AS runs,
    SUM(CASE WHEN stage = 'render_final' THEN 1 ELSE 0 END) AS final_renders,
    ROUND(SUM(duration_seconds) / 3600.0, 2) AS logged_hours,
    ROUND(SUM(CASE WHEN stage = 'render_final' THEN duration_seconds END) / 60.0, 1) AS final_render_minutes,
    MAX(CASE WHEN stage = 'render_final' THEN s_per_frame_steady END) AS final_s_per_frame_steady,
    SUM(CASE WHEN stage LIKE 'reparar%' OR stage LIKE 'render_fix%' OR stage LIKE 'render_p%'
             OR stage LIKE 'arreglo%' THEN 1 ELSE 0 END) AS fix_runs
FROM production_runs
GROUP BY video_id;

-- Coste por video. 'pagado' = prorrateo de suscripciones y pagos reales; los gastos generales de II
-- (sesiones sin video, referencias, mantenimiento, analítica) se reparten en proporción a lo pagado.
CREATE VIEW v_video_cost AS
WITH direct AS (
    SELECT video_id,
        SUM(CASE WHEN amount_type IN ('prorrateo_suscripcion', 'pago_real') THEN amount ELSE 0 END) AS paid_direct,
        SUM(CASE WHEN amount_type IN ('prorrateo_suscripcion', 'pago_real') AND category = 'agente_claude_code'
                 THEN amount ELSE 0 END) AS paid_claude,
        SUM(CASE WHEN amount_type IN ('prorrateo_suscripcion', 'pago_real') AND category = 'agente_codex'
                 THEN amount ELSE 0 END) AS paid_codex,
        SUM(CASE WHEN category LIKE 'voz_%' THEN amount ELSE 0 END) AS paid_voice,
        SUM(CASE WHEN amount_type = 'estimado_supuesto' THEN amount ELSE 0 END) AS electricity_est,
        SUM(CASE WHEN amount_type = 'equivalente_api' THEN amount ELSE 0 END) AS api_equivalent
    FROM costs WHERE video_id IS NOT NULL GROUP BY video_id
),
overhead AS (
    SELECT SUM(amount) AS total FROM costs
    WHERE video_id IS NULL AND amount_type IN ('prorrateo_suscripcion', 'pago_real')
)
SELECT d.video_id, v.episode_number, v.title,
    ROUND(d.paid_claude, 3) AS paid_claude, ROUND(d.paid_codex, 3) AS paid_codex, ROUND(d.paid_voice, 3) AS paid_voice,
    ROUND(d.paid_direct, 3) AS paid_direct,
    ROUND(o.total * d.paid_direct / SUM(d.paid_direct) OVER (), 3) AS overhead_share,
    ROUND(d.paid_direct + o.total * d.paid_direct / SUM(d.paid_direct) OVER (), 3) AS paid_total,
    ROUND(d.electricity_est, 4) AS electricity_est,
    ROUND(d.api_equivalent, 2) AS api_equivalent
FROM direct d CROSS JOIN overhead o JOIN videos v USING (video_id);

-- Supervisión humana y uso de agentes por video.
CREATE VIEW v_video_hitl AS
SELECT video_id,
    SUM(human_messages) AS human_messages,
    SUM(CASE WHEN agent = 'claude_code' THEN requests ELSE 0 END) AS claude_requests,
    SUM(CASE WHEN agent = 'codex' THEN requests ELSE 0 END) AS codex_requests,
    SUM(input_tokens + cache_write_tokens + output_tokens) AS processed_tokens,
    SUM(cache_read_tokens) AS cache_read_tokens,
    ROUND(SUM(api_equivalent_usd), 2) AS api_equivalent_usd
FROM agent_usage WHERE video_id IS NOT NULL GROUP BY video_id;
