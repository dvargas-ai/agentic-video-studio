-- Coste de producción en tiempo de máquina por tanda: render del máster y reparaciones.
SELECT
    c.tanda,
    COUNT(*)                                   AS videos,
    ROUND(AVG(p.final_render_minutes), 1)      AS avg_final_render_min,
    ROUND(AVG(p.final_s_per_frame_steady), 2)  AS avg_s_per_frame,
    ROUND(AVG(p.logged_hours), 2)              AS avg_logged_hours,
    SUM(p.fix_runs)                            AS fix_runs
FROM episode_catalog c
JOIN v_production_summary p USING (video_id)
GROUP BY c.tanda
ORDER BY c.tanda;
