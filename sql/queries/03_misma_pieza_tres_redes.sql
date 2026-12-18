-- ¿Funciona igual el mismo video en cada red? Reparto de vistas por plataforma.
SELECT
    s.episode_number,
    s.title,
    s.views_total,
    ROUND(100.0 * s.views_youtube   / s.views_total, 1) AS pct_youtube,
    ROUND(100.0 * s.views_tiktok    / s.views_total, 1) AS pct_tiktok,
    ROUND(100.0 * s.views_instagram / s.views_total, 1) AS pct_instagram
FROM v_video_summary s
WHERE s.views_total > 0 AND s.publications >= 3
ORDER BY s.views_total DESC;
