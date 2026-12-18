-- Rendimiento por formato del gancho (última lectura de cada publicación).
-- Ojo: las edades de los videos difieren; para comparar en serio usar el mismo corte de ventana.
SELECT
    c.hook_format,
    COUNT(DISTINCT c.video_id)                                  AS videos,
    ROUND(AVG(s.views_youtube))                                 AS avg_views_youtube,
    ROUND(AVG(s.views_instagram))                               AS avg_views_instagram,
    ROUND(AVG(s.yt_stayed_pct), 1)                              AS avg_yt_stayed_pct,
    ROUND(AVG(s.tt_full_watch_pct), 1)                          AS avg_tt_full_watch_pct
FROM episode_catalog c
JOIN v_video_summary s USING (video_id)
GROUP BY c.hook_format
ORDER BY avg_views_youtube DESC;
