# agentic-video-studio

[![ci](https://github.com/dvargas-ai/agentic-video-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/dvargas-ai/agentic-video-studio/actions/workflows/ci.yml)

**Sistema multiagente de producción audiovisual con supervisión humana: de una idea a un video 3D publicado en tres redes, medido de punta a punta.**

> *English abstract.* A human-in-the-loop, multi-agent production system for short-form 3D animated videos. Two AI coding agents split the work: **Codex** (GPT-6.2 Sol) develops the script and **Claude Code** (Opus 5.5; Sonnet 5.5 for the last two batches) builds every scene in Blender **as Python code**. That code covers characters driven by a command-level director, a 360-entry action catalogue, rule-based Spanish lip-sync, automated QA audits, rendering and editing. A human director approves every episode at fixed checkpoints. The repo also ships a data pipeline: audience metrics from TikTok, YouTube Shorts and Instagram, production logs, and per-video cost computed from the agents' real token usage. Every number in it is traceable to its source. Results: 68 videos (53 published so far) and ~708K views in three weeks, at ~$0.53 of paid cost per video.

<p align="center">
  <img src="docs/img/ejemplo_ep045.gif" width="190" alt="Cinco segundos de un episodio: un satélite cae, atraviesa el techo y aterriza en una cena">
  <img src="production/example_episode/laminas/P01_00.70.jpg" width="190" alt="Lámina P01">
  <img src="production/example_episode/laminas/P04_04.40.jpg" width="190" alt="Lámina P04">
  <img src="production/example_episode/laminas/P07_08.30.jpg" width="190" alt="Lámina P07">
</p>
<p align="center"><sub>Cinco segundos de un episodio (sin sonido) y tres de sus láminas: escenas, personajes y luz generados por código en Blender.</sub></p>

El director humano soy yo, Damián Vargas: propongo las ideas, reviso cada episodio y decido qué se publica. Los agentes escriben el guion y el código.

**¿Tienes cinco minutos?** Lee el [caso de estudio](docs/caso_de_estudio.md): el problema, las decisiones, los resultados y lo que no salió bien.

| Área | Dónde verlo |
|---|---|
| Ingeniería de datos (Python, pandas) | [pipeline](src/hitl_analytics/), [metodología](docs/metodologia.md) y [tests](tests/) |
| SQL y modelado | [esquema](sql/schema.sql), [consultas](sql/queries/) y [modelo estrella](docs/modelo_estrella.md) |
| BI (Power BI, DAX) | [dashboard como código](docs/dashboard.md) |
| Estadística | [contrastes, controles y límites](docs/analisis.md) |
| Machine learning (scikit-learn) | [modelo con validación temporal](docs/prediccion.md) |
| Agentes de IA | [orquestación](docs/orquestacion.md), [coste por uso real](docs/costes.md) y [control de calidad](quality/) |

## Resultados (28-nov → 19-dic-2026)

| | |
|---|---|
| Videos producidos | **68** (42,2 min de contenido): 53 publicados, 13 programados y 2 sin publicar |
| Publicaciones | **159** en TikTok, YouTube Shorts e Instagram |
| Vistas | **~708 000** acumuladas · 410 suscriptores en YouTube en 28 días |
| Render | 51 h de GPU registradas, 59 305 fotogramas · de ~105 min por video con Cycles a una media de 11–69 min por tanda con EEVEE |
| Coste pagado por video | **~$0,53** (planes de tarifa fija repartidos por uso real; provisional hasta cerrar diciembre) |
| Mismo trabajo pagando la API | **~$13 por video**: unas 25 veces más |
| Supervisión humana | ~16 mensajes del director por video |
| Calidad de datos | 4 731 lecturas de métricas con procedencia · 55 tests · validación en CI |

## Cómo funciona

```
 idea del director ─► Codex: guion ─► voz (ElevenLabs) ─► Claude Code: escena por código en Blender
                                                              │  personajes · cámara · luz · lip-sync
                                                              ▼
                                                     auditorías automáticas ─► láminas ─► ✔ director
                                                              │
                                                              ▼
                                                     render EEVEE (GPU compartida) ─► montaje ─► ✔ director
                                                              │
                                                              ▼
                                          publicación programada en 3 redes ─► paneles ─► datos
                                                                                            │
                         ingesta · validación · SQLite · costes · análisis  ◄───────────────┘
```

| Módulo | Qué contiene |
|---|---|
| [**Orquestación**](docs/orquestacion.md) | Flujo entre los dos agentes y el director, el contrato por carpeta de episodio y la evolución del proceso |
| [**Producción**](production/) | Director de personajes por órdenes, catálogo de 360 acciones y expresiones, agarres, lip-sync por reglas, render y montaje automático, y un episodio completo de ejemplo |
| [**Calidad**](quality/) | Auditorías automáticas: colisiones entre cuerpos, brazos, parpadeos, invariantes, contraste y MP4 final. Más la revisión humana |
| [**GPU**](gpu/) | Protocolo para compartir una RTX 2050 de 4 GB entre dos agentes y telemetría de render |
| [**Datos**](#datos) | Pipeline de métricas de las tres redes, logs de producción y costes, con SQLite |
| [**Costes**](docs/costes.md) | Coste por video a partir del uso real de tokens de cada agente, los planes contratados, las voces y la luz |

## Datos

```
paneles nativos (solo lectura) ─► data/raw/<fecha>/ (inmutable) ─► parsers por red ─┐
logs de Blender + MP4 máster ──────────────────────────────────► inventory.py ─────┤
registros locales de los agentes (solo contadores) ────────────► usage.py ─────────┤
                                                                                    ▼
                                         data/processed/*.csv (modelo con procedencia)
                                                    │  validate.py (CI)
                                                    ▼
                                         data/hitl.sqlite (esquema, vistas y consultas)
                                                    │  transform.py (pandas)
                                                    ▼
                                         data/marts/ (modelo estrella + tabla por video)
                                                    │
                                         Power BI · análisis · predicción
```

| Tabla | Grano |
|---|---|
| `videos` · `episode_catalog` | un máster · su formato de gancho, tema y tanda |
| `publications` | un video en una red |
| `performance_snapshots` · `account_snapshots` | una métrica en un instante (por publicación o por cuenta) |
| `production_runs` | una ejecución de Blender o de montaje |
| `quality_audits` | un criterio de revisión |
| `agent_usage` | uso de un agente por día, actividad y video (solo contadores de tokens) |
| `costs` | un importe por video y concepto: pagado, estimado o equivalente en API |

Vistas: `v_publication_latest` (métricas comparables entre redes), `v_video_summary`, `v_production_summary`, `v_video_cost` y `v_video_hitl`. Detalle en el [diccionario de datos](docs/diccionario_de_datos.md).

**Principios:**
- Cada cifra lleva su fuente (`source_type` + `source_ref`).
- NULL no es cero.
- Nada se interpola: una lectura a las 30 h no se registra como «24 h».
- Las cifras redondeadas se marcan como tales.
- La importación es idempotente.

Más detalle en [metodología](docs/metodologia.md).

### Uso

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m hitl_analytics ingest 2026-12-17     # captura cruda → CSV (idempotente)
python -m hitl_analytics usage 2026-12-17      # uso de los agentes desde sus registros locales
python -m hitl_analytics costs 2026-12-17      # → agent_usage.csv y costs.csv
python -m hitl_analytics validate              # reglas de calidad
python -m hitl_analytics build-db              # → data/hitl.sqlite
python -m hitl_analytics transform             # → data/marts/ (modelo estrella para Power BI)
python -m hitl_analytics stats                 # → data/analysis/ (contrastes; pide .[analysis])
python -m hitl_analytics predict               # → data/analysis/ (modelo y pronóstico; pide .[analysis])
python -m hitl_analytics report                # top 10 videos
pytest -q
```

`inventory` y `usage` leen el equipo de producción (proyecto de Blender y registros de los agentes). El resto funciona solo con este repositorio.

## Dashboard

[![Página Contenido del dashboard de Power BI](docs/img/dashboard_contenido.jpg)](docs/dashboard.md)

Cuatro páginas en Power BI, guardadas como código (TMDL y PBIR) y conectadas a los datos de este repositorio. Para abrirlo: [`dashboard/AgenticVideoStudio.pbip`](dashboard/) y [guía](docs/dashboard.md).

## Qué dicen los datos

[![Retención y vistas en YouTube](docs/img/fase6_retencion.png)](docs/analisis.md)

- En YouTube, lo que más va con las vistas es **la gente que se queda a mirar** (Spearman 0,82, IC 95 % 0,60 a 0,92).
- «Si te pasa…/Cuando…» y los temas de familia tienen muchas más vistas **en YouTube**. En Instagram y TikTok no se detecta diferencia.
- No se detecta relación entre gastar más y tener más vistas.
- Un [modelo experimental](docs/prediccion.md) que solo usa lo que se sabe antes de publicar falla de media en un factor de 2,4, frente a 3,2 de la mediana. La mejora aún puede ser casualidad.

Son datos observacionales y muestras pequeñas. Por eso hay **predicciones escritas de antemano** y un pronóstico congelado para las dos tandas siguientes. Método, controles y límites en el [análisis](docs/analisis.md).

## Hoja de ruta

| Fase | Contenido | Herramientas | Estado |
|---|---|---|---|
| 1. Auditoría y recuperación | Historial reconstruido desde logs, MP4 y paneles | Python, CSV | ✅ |
| 2. Automatización de la recolección | Parsers por red, catálogo, ingesta idempotente, uso de los agentes | Python | 🟡 la captura de paneles sigue siendo semimanual |
| 3. Base de datos | Esquema, restricciones, vistas y consultas | SQL, SQLite | ✅ base · 🟡 más consultas |
| 4. Limpieza y transformación | [Modelo estrella](docs/modelo_estrella.md) (3 dimensiones, 8 hechos) y tabla analítica por video | pandas | ✅ |
| 5. Dashboard | [Informe como código](docs/dashboard.md): audiencia por red, formato y tema; coste y supervisión por video | Power BI, DAX, TMDL | ✅ |
| 6. Análisis de rendimiento | [Contrastes](docs/analisis.md) de retención, formato, tema, plataforma y coste | NumPy, permutación, bootstrap | ✅ primer corte · 🟡 predicciones por evaluar |
| 7. Predicción experimental | [Vistas en YouTube](docs/prediccion.md) desde los atributos del video, con validación temporal y pronóstico congelado | scikit-learn | ✅ primer modelo · 🟡 pronóstico por evaluar |
| 8. Portafolio | [Caso de estudio](docs/caso_de_estudio.md), documentación, CI | GitHub | ✅ · se actualiza con cada corte |
| — Producción | Exclusión automática de la GPU, telemetría de energía con `nvidia-smi` | PowerShell, Windows API | ⏳ diseñado |

## Estructura

```
production/      personajes (director, acciones, caras, agarres), pipeline (ASR, lip-sync, render, montaje), episodio de ejemplo
quality/         auditorías automáticas
gpu/             protocolo de GPU compartida y progreso de render
src/hitl_analytics/  parsers, ingest, inventory, usage, costs, validate, build_db, transform, stats, predict, figures
data/            raw/ (capturas inmutables) · catalog/ (anotaciones con evidencia) · processed/ (modelo) · marts/ (estrella para BI) · analysis/ (contrastes y modelo)
sql/             schema.sql + consultas
dashboard/       proyecto de Power BI (modelo TMDL + informe PBIR) y su generador
tests/           pruebas con textos reales de los paneles
docs/            caso de estudio, orquestación, decisiones, costes, análisis, predicción, metodología, diccionario, ética y licencias
legacy/          script de recuperación original (2026-12-08)
```

## Decisiones y límites

- [Registro de decisiones](docs/decisiones.md): escenas por código, puntos de control humanos, EEVEE frente a Cycles, coordinación por archivos y reparto del coste.
- [Uso responsable y licencias](docs/etica_y_licencias.md): qué no se publica (modelos de personajes, voces) y por qué.
- Las limitaciones de los datos y de los costes están en sus documentos.
