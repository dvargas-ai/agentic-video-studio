# Coste de producción por video

## Qué se paga

| Servicio | Agente | Plan | Pagado | Periodo |
|---|---|---|---|---|
| Claude | Claude Code (Opus 5.5, esfuerzo medio) | Pro | $20 | 1–31 dic 2026 |
| ChatGPT | Codex (GPT-6.2 Sol, esfuerzo medio) | Plus | $20 | 10 dic 2026 (tras una prórroga); se toma desde el 1 dic |
| ElevenLabs | voces | oferta de $1 (28-nov) + Creator a $11 (7-dic; precio normal $22) | $12 | 28-nov → 6-dic y 7-dic → 6-ene |
| Gemini | voces de EP007, EP008, EP010 y EP011 | gratis | $0 | — |
| Electricidad | render en la laptop | — | estimado | — |

Los dos agentes se pagan con **tarifa fija**: un video más no cuesta un dólar más hasta topar el límite del plan. Por eso el coste por video no se mide: **se reparte**, y se dan tres cifras distintas que no se mezclan.

## Tres cifras

1. **Coste pagado (`prorrateo_suscripcion`).** Cada plan se reparte entre todo lo que se hizo con él en su periodo (este canal, la otra marca y los demás proyectos del propietario), en proporción al uso. El uso se pondera por su **equivalente en API** y no por tokens en bruto, porque un token leído de la caché cuesta 1/20 de uno nuevo.
2. **Equivalente en API (`equivalente_api`).** Lo que costaría el mismo uso pagando por token, con los precios oficiales del día de la consulta (`data/catalog/assumptions.csv`). Es una referencia: no es dinero pagado.
3. **Electricidad (`estimado_supuesto`).** Horas de Blender registradas × 80 W supuestos × 0,1061 USD/kWh (precio medio de facturación de ARCONEL para 2026). Es un orden de magnitud: no hay medidor en el enchufe.

Los gastos generales (sesiones sin episodio, consultas a episodios ya publicados, mantenimiento, coordinación y analítica) no se asignan a ningún video. La vista `v_video_cost` los reparte en proporción a lo pagado por cada uno (`overhead_share`).

## De dónde sale el uso

- **Claude Code** guarda cada sesión en `~/.claude/projects/`, con los tokens de cada respuesta: entrada, escritura de caché (1 h), lectura de caché y salida.
- **Codex** guarda cada sesión en `~/.codex/sessions/`, con el total acumulado de tokens. Se toma la diferencia entre lecturas sucesivas, y la tarifa de contexto largo cuando la petición supera los 272 000 tokens.
- `python -m hitl_analytics usage <fecha>` solo lee los contadores, la hora, el modelo y las menciones de episodio. Lo que guarda en `data/raw/<fecha>/agent_usage_<fecha>.csv` es **un agregado por día**: ni texto de las conversaciones ni nombres de los demás proyectos.

### Asignación a cada video

- Cada respuesta del agente se asigna al **último episodio mencionado** en esa sesión (`U2_EPnnn`).
- Si la respuesta llega más de 12 h después de la primera publicación de ese episodio, cuenta como **referencia** (se cita un episodio terminado) y va a gastos generales.
- Las sesiones que no son de producción tienen su actividad fija en `data/catalog/agent_sessions.csv`.
- **Voces:** cada pago a ElevenLabs se reparte por los caracteres del guion entre los episodios cuya voz se generó en su periodo (`data/catalog/voices.csv`).

## Limitaciones

- **Provisional:** el periodo de Claude termina el 31 de diciembre. Hasta entonces, el reparto cambia con cada corte.
- **Parte de Codex que no se ve:** el trabajo de guion que se hizo en el chat de ChatGPT no deja registro local. Codex aparece con poco peso en Ingeniería Innecesaria porque en diciembre su uso principal fue otro proyecto.
- **Tomas repetidas de voz:** ElevenLabs cobra cada generación y aquí solo se cuenta el guion final, así que el reparto entre episodios es aproximado (el total pagado sí es exacto).
- **Fechas de ElevenLabs:** el pago de $1 fue con el primer video (28-nov, día aproximado) y cubre las voces hasta el 6-dic; el Creator de $11 se pagó el 7-dic. Cada pago se reparte solo entre las voces de su periodo, fechadas por el archivo de audio de cada episodio. Los videos del Universo 1 también usaron el plan de $1, pero no tienen guion contado, así que ese dólar recae entero en U2_EP001–EP006. El 7-dic por la mañana, sin créditos, tres episodios salieron con Gemini (gratis).
- **La heurística del último episodio mencionado** se equivoca cuando una sesión trabaja varios episodios a la vez (tandas). Por tanda es más fiable que por video.
