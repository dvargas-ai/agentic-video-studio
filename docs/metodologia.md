# Metodología, decisiones y limitaciones

## Captura

Los datos salen de los paneles nativos con mi sesión, **solo en modo lectura**: no se cambia nada en las cuentas ni se usan credenciales en el código. Se guarda el texto visible de cada panel tal cual (`data/raw/<fecha>/`) y los parsers lo convierten en métricas. Así cualquier cifra se puede volver a comprobar contra su texto original.

| Fuente | Qué se guarda |
|---|---|
| YouTube Studio · lista de contenido | vistas exactas y comentarios de cada Short |
| YouTube Studio · resumen del video, «Desde que se publicó» | vistas (abreviadas), horas, suscriptores, retención, me gusta, tráfico de 48 h, tipo de público |
| YouTube Studio · resumen del canal | totales de 28 días y suscriptores |
| TikTok Studio · estadísticas de la publicación | cabecera, tiempos de visualización, % completo, seguidores, tráfico |
| TikTok Studio · estadísticas de la cuenta | 7 días y seguidores |
| Instagram · estadísticas del reel | visualizaciones, espectadores, interacciones, perfil |
| Instagram · datos del reel en la web | `taken_at`, `play_count` (control cruzado) y reposts |

## Decisiones

1. **Hora de publicación.** En TikTok, el ID guarda el instante de *creación*. Las publicaciones programadas se crean días antes, así que se compara con la hora de la lista de Publicaciones. Si no coinciden se usa la de la lista y la hora de subida queda en la nota.
2. **Ventanas sin interpolar.** Una lectura solo cuenta como «24 h» si cae a ±15 min del objetivo. Si no, se guarda como observación adicional con su edad en horas. Interpolar sería inventar cifras.
3. **Dos cifras de vistas en YouTube.** La lista de contenido da la cifra exacta y el panel del video la abreviada («27.6 k»). Se guardan las dos con nombres distintos y la abreviada lleva la marca `redondeado`.
4. **Formato numérico por plataforma.** Instagram escribe los miles con punto («102.041») y los porcentajes con punto decimal. El parser lo distingue por la unidad, y el control cruzado con `play_count` lo vigila (si difieren más de un 5 %, salta un aviso).
5. **Asignación publicación → video.** Cada episodio tiene un patrón de texto en `data/catalog/episodes.csv`. Hace falta **exactamente una** coincidencia: con dos o ninguna, la ingesta se detiene. Las resubidas con otro texto se asignan a mano en `post_overrides.csv`, siempre con su evidencia.
6. **Publicaciones borradas.** Cuatro publicaciones de TikTok borradas el 2026-12-08 salieron del modelo (ver el informe de recuperación). Sus resubidas son publicaciones nuevas.
7. **Idempotencia.** La clave natural de cada tabla impide duplicar filas. Para corregir un parser se borran las filas de esa captura y se vuelve a importar.

## Calendario de recolección

- **Un corte completo por semana**, el mismo día para las tres redes.
- Los videos se comparan por su lectura a los **7 días**, no por el total del momento.
- El proyecto se cierra con el **último corte el 28 de febrero de 2027**, y solo entran los videos publicados hasta el **14 de febrero**: así todos tienen al menos dos semanas.

## Limitaciones conocidas

- **Pocas lecturas por publicación.** Hay tres cortes generales (2026-12-08, 2026-12-17 y 2026-12-19) y algunas series horarias o diarias de los gráficos. Las curvas de vida completas empiezan con la recolección periódica (fase 2).
- **Datos atrasados en TikTok.** Las publicaciones antiguas muestran «Actualizado el 16/12/2026»: la cifra es de un día antes de la lectura. Va anotado en `notes`.
- **Cifras abreviadas.** Las vistas de 28 días de TikTok y YouTube llegan abreviadas («15.4K»): no sirven para diferencias pequeñas.
- **Hora del perfil de Instagram.** Los seguidores y publicaciones de la cuenta se leyeron a mano. Su hora es aproximada (la de la última lectura de estadísticas).
- **Muestra pequeña.** 53 videos publicados y 3 redes. Cualquier modelo predictivo es experimental y se validará con validación cruzada temporal, nunca aleatoria.
- **Energía.** Sin medidor en el enchufe ni telemetría integrada, `energy_wh` queda en NULL.

## Privacidad

No se guardan datos personales del público, solo agregados de los paneles. Las credenciales, cookies y tokens nunca entran en el repositorio. Los IDs de las publicaciones y del canal son públicos.
