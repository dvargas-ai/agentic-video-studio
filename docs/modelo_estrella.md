# Fase 4 · Modelo estrella y tabla analítica

`python -m hitl_analytics transform` lee `data/hitl.sqlite` y escribe en [`data/marts/`](../data/marts/) un modelo listo para Power BI y una tabla ancha para análisis en pandas. Va después de `build-db`. Usa las vistas SQL, así que la lógica de negocio no se duplica.

```
                          dim_date (date_key)
                     ┌────────┼──────────────┬──────────────────┐
                     │        │              │                  │
   dim_platform ── fact_publication   fact_daily_views   fact_agent_usage   fact_production_run
   (platform)        │   fact_window        │                  │                  │
                     │   fact_hourly_views  │                  │                  │
                     └───────────┬──────────┴──────────────────┴──────────────────┘
                                 │                     fact_cost
                            dim_video (video_id) ──────────┘
```

## Tablas

| Tabla | Grano | Claves | Para qué |
|---|---|---|---|
| `dim_video` | un video | `video_id` | Atributos: universo, tanda, formato del gancho, tema, duración y su tramo, voz, fecha, hora y día de publicación |
| `dim_platform` | una red | `platform` | Familia (TikTok / YouTube / Instagram) y qué mide la retención en cada una |
| `dim_date` | un día | `date_key` (AAAAMMDD) | Calendario con semana ISO, día de la semana y fin de semana |
| `fact_publication` | una publicación en su última lectura | `publication_id` → `video_id`, `platform`, `publish_date_key` | Vistas, me gusta, comentarios, compartidos, guardados, seguidores, retención, tasas, `age_hours` y `is_mature_7d` |
| `fact_window` | publicación × ventana fija | (`publication_id`, `target_window`) | Vistas a 1 h, 24 h, 72 h y 7 días: solo lecturas reales dentro de tolerancia |
| `fact_hourly_views` | publicación × hora desde publicar | (`publication_id`, `hour_index`) | Curva de las primeras horas (TikTok) |
| `fact_daily_views` | publicación × día natural | (`publication_id`, `date_key`) | Vistas por día (TikTok) |
| `fact_cost` | un importe | `cost_id` → `video_id` | Coste por concepto; `amount_type` separa pagado, estimado y equivalente API |
| `fact_production_run` | una ejecución | `run_id` → `video_id`, `date_key` | Duración, fotogramas, segundos por fotograma, `is_render` |
| `fact_agent_usage` | agente × día × actividad × video | → `video_id`, `date_key` | Peticiones, tokens, mensajes del director, equivalente API |
| `video_analytics` | un video (tabla ancha) | `video_id` | Todo junto para análisis estadístico y para el modelo de predicción |

En Power BI: relaciones de uno a muchos desde cada dimensión, con filtro en una sola dirección. `video_analytics` no entra en el modelo estrella: es para pandas y scikit-learn.

## Reglas de limpieza

- **NULL se queda NULL.** Si una red no da un dato (YouTube no da compartidos), la tasa es NULL, no 0.
- **Coste desconocido no es coste cero.** Los 9 videos anteriores a los registros de uso de los agentes llevan `cost_covered = False` y su coste queda vacío.
- **No se suman métricas que significan cosas distintas.** La retención de YouTube («se quedó a mirar») y la de TikTok («vio el video completo») van en columnas separadas. `retention_pct` las junta solo para filtrar por red, nunca para promediarlas entre redes.
- **Tasas comparables:** `like_comment_rate` = (me gusta + comentarios) / vistas, que todas las redes miden.
- **La edad importa.** Cada lectura lleva `age_hours`. Para comparar videos, filtrar `is_mature_7d` (7 días o más) o usar `fact_window`.
- **Cifras redondeadas marcadas:** `views_rounded` indica si el panel mostraba «27,6 k».
- **Una sola fuente por ventana.** Si una ventana tiene dos lecturas de vistas, gana la de analítica sobre la de la lista de contenido.

## Medidas DAX sugeridas (fase 5)

```DAX
Vistas = SUM ( fact_publication[views] )
Vistas maduras = CALCULATE ( [Vistas], fact_publication[is_mature_7d] = TRUE () )
Tasa me gusta + comentarios =
    DIVIDE ( SUM ( fact_publication[likes] ) + SUM ( fact_publication[comments] ), [Vistas] )
Pagado = CALCULATE ( SUM ( fact_cost[amount] ),
             fact_cost[amount_type] IN { "prorrateo_suscripcion", "pago_real" } )
Equivalente API = CALCULATE ( SUM ( fact_cost[amount] ), fact_cost[amount_type] = "equivalente_api" )
Pagado por 1 000 vistas = DIVIDE ( [Pagado], [Vistas] ) * 1000
Mensajes del director = SUM ( fact_agent_usage[human_messages] )
```

## Limitaciones

- Solo hay dos capturas completas de los paneles (8 y 17 de diciembre). Las ventanas fijas son pocas: 73 lecturas en total, la mayoría de YouTube a 1 h y 24 h.
- La curva horaria y la diaria solo existen para TikTok, en las publicaciones que se capturaron.
- Los costes de diciembre son provisionales hasta que cierre cada periodo de facturación.
