# Recuperación histórica · Ingeniería Innecesaria

Fecha de la recuperación: 2026-12-08, entre las 00:15 y las 00:40 (America/Guayaquil). La hizo Claude **solo leyendo** los paneles nativos y los archivos del proyecto. No se cambió nada en las cuentas, no se renderizó nada y no se usó la GPU.

Para regenerar los CSV:

```powershell
$env:PYTHONPATH = 'Herramientas\Entorno_ASR\speech'
& '<python-del-proyecto>\dependencies\python\python.exe' analytics\scripts\construir_historico.py
```

## Qué hay en la carpeta

| Ruta | Contenido |
|---|---|
| `raw/tiktok_studio_2026-12-08.json` | 18 publicaciones de TikTok Studio, con la cabecera y la pestaña Resumen de cada una |
| `raw/youtube_studio_2026-12-08.json` | 21 publicaciones de YouTube Studio (20 Shorts y 1 video normal): lista de contenido y estadísticas «Desde que se publicó» |
| `raw/instagram_insights_2026-12-08.json` | 20 reels con sus estadísticas de Instagram |
| `raw/youtube_curvas_2026-12-08.json` | Puntos de la curva acumulada de YouTube en 1 h, 24 h, 72 h y 7 d |
| `raw/tiktok_series_2026-12-08.json` | Series diarias y horarias del gráfico de vistas de TikTok |
| `scripts/construir_historico.py` | Pasa lo anterior y los archivos locales a los seis CSV |
| `data/*.csv` | Los seis CSV del esquema compartido |

## Resultado

| CSV | Filas | Cobertura |
|---|---|---|
| `videos.csv` | 25 | Los 25 originales (tanda 2 añadida en la tercera pasada). 24 tienen duración, resolución, fps y fotogramas medidos en el MP4 final; EP006 de U1 solo tiene un animatic |
| `publications.csv` | 59 | 18 en TikTok, 20 en YouTube Shorts, 1 video normal en YouTube y 20 en Instagram |
| `performance_snapshots.csv` | 796 | Acumulado de cada publicación en la madrugada del 2026-12-08, 59 cortes con ventana y las series diarias u horarias de TikTok |
| `production_runs.csv` | 136 | 131 logs de Blender (hasta U2_EP016) y 5 renders finales anotados a mano. Ver «Motor, resolución y rendimiento» |
| `quality_audits.csv` | 10 | Aprobaciones del propietario y controles con resultado escrito (ASR, mezcla y revisión de render) |
| `costs.csv` | 0 | No se encontró ningún costo con importe documentado |

### Los 20 originales

18 originales están publicados. Los otros dos son los que permiten llegar a 20:

- **ING-001 · EP002 «El vecino de los cojones»** (U1). Existe un MP4 final de 102,29 s, pero no aparece en ninguna de las tres redes.
- **ING-005 · EP006 «El puto Instagram presencial»** (U1). Solo existe el animatic. No tiene máster ni publicación.

**Por confirmar contigo:** si tu cuenta de 20 incluye esos dos, o si cuentas otra cosa, por ejemplo las partes de Wuhan. Las partes son publicaciones de un mismo original (ING-009) y no cuentan como videos nuevos.

ING-009 «El mensaje de Wuhan» tiene ocho publicaciones: el video completo en TikTok y en YouTube, y tres partes en YouTube Shorts y en Instagram. La columna `notes` de `publications.csv` dice qué parte es cada una. Añadí esa columna al esquema porque la necesitaba para ese caso.

## De dónde sale cada dato

- **Hora de publicación**
  - **TikTok:** los 32 bits altos del ID del video son el instante Unix de creación. Coincide al minuto con la columna «Creada el» de TikTok Studio en las 18 publicaciones. Precisión al segundo.
  - **Instagram:** el shortcode se decodifica a `media_id`, y `media_id >> 23` da los milisegundos desde la época de Instagram. Encaja con las fechas de los `PUBLICACION.md`. Es un dato derivado y así consta en `source_type = id_plataforma_decodificado`.
  - **YouTube:** se usa el inicio del eje del gráfico «Desde que se publicó», con precisión al minuto. La lista de contenido solo da el día. Tómalo como la mejor aproximación con respaldo, no como la hora oficial.
- **Métricas:** todas son el acumulado de cada publicación en el momento de la consulta (`metric_scope = acumulado_publicacion`). Llevan `target_window` vacío porque son **observaciones adicionales fuera de ventana**: no se les asigna un corte de 1 h, 24 h ni 7 días.
- **Cifras redondeadas:** se guardan con el valor que muestra el panel y una nota con el texto original. Por ejemplo, el paraguas en TikTok aparece como «26K» y se guarda como 26000 con la nota de que está redondeado. Lo mismo pasa con las cifras «1.2 K» de YouTube.
- **YouTube muestra dos cifras de vistas que no coinciden:** la de la lista de contenido (`youtube_views_content_list`) y la del panel de estadísticas (`youtube_views_analytics`). En los videos del 7 de diciembre la diferencia llega al 30 %. Se guardan las dos por separado. Según el panel, sus vistas incluyen a quienes ven el video juntos en una TV.
- **Duración del video:** medida con PyAV en el MP4 final local.
- **Ejecuciones de producción**
  - La duración sale de la última marca de tiempo que Blender escribe en su log.
  - La hora de fin sale de la fecha de modificación del log.
  - Los logs de U1 y de Terror tienen todos fecha del 2026-12-01 entre 18:44 y 18:47. Esa es la fecha en que se copiaron, no la de la ejecución, así que quedan sin hora y solo con la duración.

## Cortes históricos (segunda pasada, 2026-12-08 entre 00:46 y 01:07)

Con esta pasada `performance_snapshots.csv` pasa a tener 796 filas, de las cuales **59 tienen ventana** (`target_window`):

| Plataforma | 1 h | 24 h | 72 h | 7 d | 30 d |
|---|---|---|---|---|---|
| YouTube (21 publicaciones) | 21 | 15 | 9 | 4 | — |
| TikTok (18 publicaciones) | 8 | 2 | — | — | — |
| Instagram (20 publicaciones) | — | — | — | — | — |

Ninguna publicación tiene todavía 30 días. Las que faltan en 72 h y 7 d son publicaciones que aún no llegaban a esa edad.

**YouTube.** Los cortes salen de la curva acumulada «Desde que se publicó». Al pasar el ratón por el gráfico, el panel muestra la fecha, el tiempo desde la publicación («Primeros 1 días y 0 horas») y las vistas. Recorrí cada gráfico píxel a píxel y guardé los puntos que caían en cada ventana.

- **Resolución:** la serie va por minutos en los videos de menos de un día y por horas en los demás, siempre contada desde la publicación.
- **Coincidencia:** los 49 cortes cayeron exactos, con 0 minutos de diferencia.
- **Hora de publicación:** el primer punto de cada curva se llama «Publicación del video», así que confirma la hora de publicación que ya estaba en `publications.csv`.
- **Qué fecha lleva cada corte:**
  - `target_at` es la publicación más la ventana.
  - `observed_at` es el instante al que se refiere el punto del panel.
  - La hora en que lo leí va en `notes`.

**TikTok.** El gráfico «Visualizaciones del vídeo» cambia según la edad de la publicación:

- **Publicaciones de más de unos 2 días** (las 10 anteriores al 6 de diciembre): vistas por **día del calendario** durante los primeros 7 días. El primer día solo cubre desde la hora de publicación, así que no son ventanas de 24 h. Se guardan como `metric_scope = intervalo_dia_calendario` y **sin** ventana.
- **Publicaciones recientes** (las 8 desde el 6 de diciembre): vistas **por hora desde la publicación**, en casillas «0h, 1h, 2h…».
  - Comprobé en las 8 que la casilla «Nh» cubre de la hora N−1 a la N, y que «0h» es el instante de publicación, siempre a 0.
  - Cada casilla se guarda como intervalo (`intervalo_hora_desde_publicacion`).
  - Los cortes de 1 h y 24 h salen de sumar las casillas, así que llevan `source_type = derivado_de_panel`.
  - Si la última casilla no estaba completa cuando la leí, se marca como incompleta y no da corte.
- **Las cifras del gráfico de TikTok no cuadran con las de la cabecera.** La suma de la serie es mayor que el total «Visualizaciones» en las 18 publicaciones (carrito: 9.049 frente a 7.750; «Si te deja en visto»: 268 frente a 191).
  - Por eso la serie va como una métrica aparte, `tiktok_views_chart`, y **no se debe comparar ni sumar con `tiktok_views`**.
  - No sé qué cuenta TikTok distinto en cada sitio; puede que el gráfico incluya repeticiones.

**Ventanas que se cumplían justo después de la consulta.** «El puto chicle» cumplía 24 h a la 01:13 en TikTok y a la 01:18 en YouTube. Esos cortes se pueden leer ahora mismo de la misma forma.

**Cómo tomarlos en adelante.** YouTube conserva la curva, así que los cortes de 72 h, 7 d y 30 d de YouTube se pueden leer más tarde con este mismo método. TikTok, en cambio, pasa a la serie diaria pasados unos 2 días, e Instagram no guarda curva. En esas dos redes, las ventanas de 1 h y 24 h hay que consultarlas a su hora.

## Tanda 2 publicada (U2_EP012–EP016, ING-021 a ING-025), 2026-12-08

Publicada la mañana del 2026-12-08: TikTok 07:30–07:34, Instagram 07:35–07:43, YouTube 07:45–07:50 (horas exactas en `publications.csv`, ING-PUB-060 a 074). Paneles leídos solo leyendo, sin cambiar nada en las cuentas.

**Cambios en `construir_historico.py`:** IDs nuevos en `TT_MAP`, `YT_MAP` e `IG_MAP`; ING-021..025 pasan a `publicado`. Las capturas van ahora por **lotes** (`LOTES`): cada lote tiene sus JSON de cabecera, curvas y series, y añade sus filas **al final**, así que la numeración ING-PUB y las filas antiguas no cambian. Un registro puede llevar `observed` (hora exacta de lectura) y `target_window`: la lectura de cabecera solo recibe la ventana si está a ≤ 15 min (`TOLERANCIA_VENTANA_MIN`); si no, queda como observación fuera de ventana. Una publicación que reaparece en un lote posterior conserva su `publication_id`.

**Lote de 1 h** (`raw/*_2026-12-08_tanda2_1h.json`): 15 publicaciones nuevas y 149 filas de métricas, 107 con ventana `1h`. Regenerado: las 59 publicaciones y las 796 filas de métricas anteriores son idénticas.

| Video | TikTok (cabecera) | Instagram | YouTube (curva) |
|---|---|---|---|
| ING-021 Ascensor | 94 | 1407 | 228 |
| ING-022 Yogur | 0 | 538 | 348 |
| ING-023 «ok» a tu madre | 0 | 1241 | 235 |
| ING-024 Wifi | 2 | 951 | 172 |
| ING-025 Sopa | 1 | 1300 | 269 |

- En TikTok, solo el primero recibió alcance. Los cinco se subieron en 3 minutos; EP013 y EP014 además pasaron por «Contenido en revisión». Los cinco están en «Todo el mundo». Decisión del propietario: espaciar las subidas a TikTok en las próximas tandas y decidir con el corte de 24 h si se resube algo.
- Los comentarios cuentan el de la propia cuenta (pregunta al público), publicado hacia las 07:55–08:00 en las tres redes.
- La «Fuente de tráfico» de TikTok no se muestra por debajo de 100 vistas (`fyp_pct` nulo).

### PENDIENTE: corte de 24 h de la tanda 2 (mañana, 2026-12-09)

1. TikTok a partir de las 07:31–07:34 e Instagram a partir de las 07:36–07:43, con el mismo método (cabecera + serie horaria de TikTok, estadísticas del reel en Instagram), con `target_window: "24h"`.
2. Guardar como `raw/*_2026-12-09_tanda2_24h.json` y añadir un tercer lote a `LOTES`. YouTube se puede leer cuando se quiera en la curva («Primeros 1 días y 0 horas»).
3. Regenerar y comprobar que las filas anteriores no cambian.

## Motor, resolución y rendimiento (tercera pasada, 2026-12-08)

Sin renderizar nada ni abrir Blender: los MP4 se midieron con PyAV, y el motor y las muestras se sacaron de los scripts que hicieron cada máster.

**Qué motor se usó en cada video** (`videos.csv`, columnas `render_*` y `master_*`):

| Videos | Motor | Muestras | Render |
|---|---|---|---|
| U1 EP002 (24 fps), EP003, EP005, EP007 | EEVEE | 48 · 12 · 10 · sin dato | 1080 × 1920 |
| U1 EP004 | EEVEE | 16 | 720 × 1280 |
| Terror EXP001 | EEVEE | 10 | MP4 a 1080 × 1920; render sin confirmar |
| U1 EP008 · EP009 | EEVEE | 48 (con ray tracing) · 12 | 720 × 1280 |
| U2 EP001–EP006 | Cycles + OptiX | 32 | 720 × 1280 |
| U2 EP007–EP016 | EEVEE (`perfil_eevee`) | 16 | 720 × 1280 |

El recuerdo de que «los primeros eran Cycles a 1080» no cuadra con los scripts: todo U1 y Terror es EEVEE. Cycles solo se usó en U2 EP001–EP006, y siempre a 720.

**Columnas nuevas de `production_runs.csv`:**

- `engine`, `device`, `samples`, `res_x`, `res_y`.
  - Se rellenan solo cuando el script fija esos valores sin ambigüedad: renders finales, y fotos, láminas y parches de `corto.py`.
  - En U1 y Terror solo consta el motor, porque la resolución y las muestras cambian según el modo.
- `frames_processed`, `first_frame_number`, `last_frame_number`: fotogramas guardados según el log.
- `blender_sessions`: cuántas veces vuelven a cero las marcas de tiempo, es decir, cuántas sesiones de Blender junta el log.
  - `duration_seconds` suma las sesiones.
  - Con más de una sesión, `started_at` queda vacío.
- `startup_plus_first_frame_s`: segundos hasta el primer fotograma guardado. Junta la carga, la preparación y el primer fotograma, porque los logs viejos no permiten separarlos.
- Segundos por fotograma:
  - `s_per_frame_total` = duración / fotogramas.
  - `s_per_frame_steady` = media de los intervalos entre guardados, sin el arranque.
  - `s_per_frame_median` = la mediana de esos intervalos.
- `overlapping_runs`: otros logs con hora que se solapan. `ninguno_registrado` no prueba que no hubiera otra carga, solo que no quedó ningún log.
- `energy_wh`, `energy_scope`, `energy_method`: vacíos en todo el histórico, porque nunca se midió.

**Renders finales sin log** (`source_type = anotacion_manual`): U2 EP001, EP002, EP004, EP005 y EP006. Llevan las cifras aproximadas que quedaron en `CLAUDE.md` y en los `PUBLICACION.md`. EP004 queda sin s/fotograma porque solo consta un rango (5–7 s).

**No hay ningún dato de tiempo** para los finales de U1 EP002, EP005 y EP007, Terror, EP008 y EP009, ni para U2 EP003.

**Lecturas a tomar con cuidado:**
- El final de U2 EP007 (6,6 s/fotograma en EEVEE) se solapó con las láminas de EP010 y EP011, así que no es comparable.
- EP011 (3,6 s) y EP009 (2,5 s) no tienen solapes registrados, pero son más lentos que el resto de la tanda 2 (0,6–1,5 s). Puede deberse a la escena o a una carga que no dejó log.

## Qué falta y por qué

| Falta | Motivo | ¿Se puede recuperar? |
|---|---|---|
| Cortes históricos en Instagram y en los TikTok de antes del 6 de diciembre | Instagram no muestra una curva por publicación. Los TikTok más viejos solo tienen vistas por día del calendario | No con lo que muestran hoy los paneles. Ver la sección «Cortes históricos» |
| `created_at` y `approved_at` | Los documentos solo dan el día (por ejemplo, «aprobado el 2026-12-02») | Las fechas por día quedan anotadas en `source_ref`. La hora no consta |
| Costos | ElevenLabs se pagó el 2026-12-07, pero no hay importe en el proyecto. El resto de importes que aparecen son precios de la tienda | Sí, con una factura o un recibo que me pases |
| Tiempos de render de U2_EP001 a EP005 | Esos logs se borraron después de publicar. Solo quedan las cifras de `CLAUDE.md` y de los `PUBLICACION.md`, por ejemplo «2 h 12 min» o «~3,4 s por fotograma» | Hecho en la tercera pasada: entran como `anotacion_manual` (EP003 no tiene ninguna cifra) |
| Retención por segundo | TikTok mostraba «NaN» en muchos videos e Instagram no la da en esta vista | No, por ahora |
| Una cifra sin etiqueta en Instagram | La cabecera de cada reel muestra un tiempo «0:0X» sin nombre, probablemente el tiempo medio de reproducción | Se guardó en el JSON crudo, pero no entra en los CSV hasta confirmar qué es |

## Avisos que vi en los paneles

- TikTok · «Las putas papas con arena»: «Tu vídeo no está disponible para algunos espectadores».
- TikTok · «La Fórmula Súper»: sus estadísticas dicen «Actualizado el 7/12/2026», no «en tiempo real».
- YouTube · Wuhan completo (video normal): 1 vista y 58 impresiones con un CTR del 0 %. Las tres partes en Shorts suman unas 3 K vistas.
