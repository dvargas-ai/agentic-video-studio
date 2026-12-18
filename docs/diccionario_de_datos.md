# Diccionario de datos

Convenciones comunes a todas las tablas:

- Fechas en ISO 8601 con desplazamiento, zona America/Guayaquil (`-05:00`, sin horario de verano).
- Celda vacía = NULL = sin evidencia. El 0 solo aparece cuando la fuente muestra 0.
- `source_type`: `panel_nativo` (texto visible de YouTube Studio, TikTok Studio o Instagram), `endpoint_web` (datos del reel que la web de Instagram carga y el panel no enseña), `id_plataforma_decodificado` (instante obtenido del ID de la publicación), `derivado_de_panel`, `log_produccion`, `archivo_local`, `documento_proyecto` o `anotacion_manual`.
- `source_ref`: archivo crudo (`raw/<fecha>/<archivo>.json`) o ruta del log, con la regla de extracción.

## videos

| Columna | Descripción |
|---|---|
| `video_id` | `ING-NNN`, una por máster |
| `title` | título del archivo máster |
| `format` | formato del gancho (ver `episode_catalog.hook_format`; en los 25 primeros, clasificación original) |
| `episode_number` | código interno del episodio (`U2_EP045`) |
| `duration_seconds`, `master_*` | medidos sobre el MP4 máster (PyAV) |
| `render_*` | ajustes de render del máster según el script que lo generó; `render_source_ref` cita el script |

## episode_catalog

| Columna | Valores |
|---|---|
| `tanda` | lote de producción (1–7) |
| `hook_format` | `si_situacion` («Si te pasa X…»), `cuando_situacion` («Cuando…»), `sabias_que` («¿Sabías que…?»), `falso_consejo` («Deja de hacer X así»), `invento` («Así inventas X»), `micro_sketch` (menos de 10 s) |
| `theme` | `familia`, `amigos`, `relaciones`, `verguenza`, `cotidiano`, `objeto`, `invento`, `dato` |
| `sabias_que` | 1 si el texto abre con «¿Sabías que…?» |
| `theme_source` | `clasificacion_2026-12-12` (revisión conjunta con el propietario) o `anotacion_2026-12-17` |

## publications

| Columna | Descripción |
|---|---|
| `platform` | `tiktok`, `youtube_shorts`, `youtube` (video largo), `instagram` |
| `platform_post_id` | ID de TikTok, ID de YouTube, shortcode de Instagram |
| `published_at` | YouTube: inicio del eje «Desde que se publicó» (al minuto). TikTok: ID>>32 si coincide con la lista; si estaba programada, la hora de la lista (al minuto). Instagram: `taken_at` del reel (al segundo) |
| `notes` | evidencia de la asignación al video (patrón del catálogo o asignación manual) |

## performance_snapshots

| Columna | Descripción |
|---|---|
| `target_window` | `1h`, `24h`, `72h`, `7d`, `30d` solo si la lectura cae dentro de la tolerancia; si no, vacío |
| `target_at` | publicación + ventana |
| `observed_at` | instante de la lectura |
| `metric_scope` | `acumulado_publicacion` (desde que se publicó), `intervalo_48h_hasta_observacion`, `intervalo_hora_desde_publicacion`, `intervalo_dia_calendario` |
| `notes` | etiqueta original del panel, redondeos, desfase de datos |

Tolerancias: 1h y 24h ±15 min · 72h ±30 min · 7d ±60 min · 30d ±180 min.

### Métricas por plataforma

**YouTube Shorts**

| Métrica | Unidad | Etiqueta del panel | Nota |
|---|---|---|---|
| `youtube_views_content_list` | count | Vistas (lista de contenido) | cifra exacta |
| `youtube_views_analytics` | count | Vistas | abreviada («27.6 k»); incluye TV |
| `youtube_watch_time` | hours | Horas de reproducción | |
| `youtube_subscribers_net` | count | Suscriptores | neto, puede ser negativo |
| `youtube_likes`, `youtube_comments` | count | Me gusta · Comentarios | |
| `youtube_shorts_stayed_to_watch` | percent | Se quedaron para mirar | la métrica de retención de Shorts |
| `youtube_views_last_48h` | count | Vistas en las últimas 48 horas | alcance de 48 h |
| `youtube_traffic_<fuente>_48h` | percent | Cómo encontraron los usuarios este Short | últimas 48 h |
| `youtube_unique_viewers_{new,casual,regular}_pct` | percent | Usuarios nuevos/ocasionales/habituales | falta si «No hay suficientes datos» |

**TikTok**

| Métrica | Unidad | Etiqueta del panel |
|---|---|---|
| `tiktok_views`, `_likes`, `_comments`, `_shares`, `_saves` | count | cabecera de la publicación |
| `tiktok_total_watch_time` | seconds | Tiempo total de visualización (`0h:53m:01s`) |
| `tiktok_avg_watch_time` | seconds | Tiempo promedio de visualización |
| `tiktok_watched_full_video` | percent | Vieron el vídeo completo |
| `tiktok_new_followers` | count | Nuevos seguidores |
| `tiktok_traffic_for_you`, `tiktok_traffic_<fuente>` | percent | Fuente de tráfico |
| `tiktok_views_chart` | count | gráfico de los 7 primeros días (alcance por día u hora) |

**Instagram**

| Métrica | Unidad | Etiqueta del panel |
|---|---|---|
| `instagram_views` | count | Visualizaciones |
| `instagram_views_followers_pct` | percent | % de visualizaciones de seguidores |
| `instagram_viewers` | count | Espectadores |
| `instagram_interactions`, `_interactions_followers_pct` | count / percent | Interacciones |
| `instagram_likes`, `_comments`, `_saves`, `_shares` | count | Me gusta · Comentarios · Guardados · Compartidos |
| `instagram_accounts_engaged` | count | Cuentas que interactuaron |
| `instagram_profile_activity`, `instagram_follows` | count | Actividad del perfil · Seguidores |
| `instagram_reposts` | count | `media_repost_count` (endpoint_web) |

### Comparar entre plataformas

Las vistas no se cuentan igual (YouTube cuenta reproducciones de Shorts, TikTok cuenta cada inicio y además Instagram cuenta repeticiones). La retención tampoco es la misma métrica: «Se quedaron para mirar» (YouTube) mide quién no pasó de largo, mientras que «Vieron el vídeo completo» (TikTok) mide quién llegó al final. `v_publication_latest` las deja en columnas separadas (`yt_stayed_pct`, `tt_full_watch_pct`) por eso.

## account_snapshots

Métricas de cuenta: seguidores totales, vistas de 28 días (YouTube), de 7 días (TikTok) y número de publicaciones. `metric_scope` indica el intervalo (`intervalo_28d_hasta_observacion`, `intervalo_7d_hasta_observacion`, `total_cuenta`).

## production_runs

Una fila por log de Blender o de montaje. `duration_seconds` es la suma de la última marca de tiempo de cada sesión de Blender del log; `started_at` solo se da cuando hay una sola sesión. `s_per_frame_steady` es la media entre guardados consecutivos (sin el arranque) y `overlapping_runs` marca otras ejecuciones registradas a la misma hora: con la GPU compartida, esos tiempos no son comparables. `energy_*` queda vacío hasta tener telemetría de la GPU o un medidor en el enchufe.
