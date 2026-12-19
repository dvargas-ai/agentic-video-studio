# Predicción experimental (fase 7)

Corte del 2026-12-19. Pregunta: con lo que se sabe de un video **antes de publicarlo**, ¿se pueden estimar sus vistas en YouTube?

**En corto: da una pista, no una cifra.** El modelo se equivoca de media en un factor de 2,4; decir siempre la mediana, en uno de 3,2. La mejora **todavía puede ser casualidad**. Queda un [pronóstico congelado](#pronóstico-congelado) de las tandas 8 y 9 para comprobarlo con videos nuevos.

![Predicho y real](img/fase7_validacion.png)

## Resultados

Validación temporal: para predecir una tanda solo se entrena con las anteriores. 29 videos de las tandas 3 a 7, con 4 días o más.

| Modelo | Se equivoca en un factor de | Aciertos entre la mitad y el doble | Mejora frente a la mediana (log10, IC 95 %) |
|---|---|---|---|
| Referencia: mediana de todo lo anterior | 3,2 | 34 % | — |
| Referencia: mediana de la tanda anterior | 2,8 | 48 % | 0,07 (0,01 a 0,12) |
| **Ridge: situación, tema social y duración** (principal) | **2,4** | **59 %** | **0,14 (−0,03 a 0,31)** |
| Ridge: todos los formatos y temas, y duración | 2,3 | 59 % | 0,15 (−0,002 a 0,293) |
| Bosque aleatorio: lo mismo | 3,4 | 34 % | −0,02 (−0,12 a 0,09) |
| *Diagnóstico: el principal más la retención* | 2,3 | 55 % | 0,15 (−0,003 a 0,294) |

- **El intervalo del modelo principal incluye el cero**: no está demostrado que gane a la mediana. Frente a la mediana de la tanda anterior la ventaja es menor aún (0,07, de −0,09 a 0,24).
- El modelo principal se eligió **antes** de ver la tabla y se mantiene, aunque otro quede un poco mejor. Cambiarlo ahora sería elegir por suerte.
- El bosque aleatorio no gana: con entre 10 y 33 videos para entrenar, lo simple funciona mejor.
- Con solo los videos de 7 días o más (18 predichos) el resultado es parecido: 2,4 frente a 4,0.
- **Los mayores fallos son videos atípicos**: U2_EP027 (7,6 s) tuvo muchas más vistas de lo previsto y U2_EP026, muchas menos.

## Pronóstico congelado

[`forecast.csv`](../data/analysis/forecast.csv) tiene la estimación de los 14 videos de las tandas 8 y 9, escrita el 2026-12-19. El código **no la sobrescribe**. Ejemplos:

| Video | Formato y tema | Estimación | Intervalo del 80 % |
|---|---|---|---|
| U2_EP055 | «Cuando…» · familia | 16 482 | 4 507 a 60 279 |
| U2_EP048 | falso consejo · familia | 9 245 | 2 528 a 33 810 |
| U2_EP054 | «¿Sabías que…?» · dato | 2 391 | 654 a 8 746 |

- El intervalo es ancho (entre 3,7 veces menos y 3,7 veces más) porque sale de los errores reales de la validación.
- **Criterio de éxito:** que el error medio de los 14 sea menor que el de la referencia guardada en el mismo archivo (6 156 vistas para todos). Se sabrá cuando todos tengan 7 días.
- U2_EP057 ya llevaba una hora publicado al escribirlo. El modelo no usa ese dato.
- El resultado se irá llenando en [`forecast_result.csv`](../data/analysis/forecast_result.csv).

## Por qué no usa las primeras horas

Era la idea inicial, pero los datos no alcanzan: solo 10 de los 39 videos tienen lectura de la primera hora, todos de las tandas 1 y 2, y ninguno la tiene a las 24 h. Rellenar esos huecos sería inventar. Haría falta leer YouTube de forma automática con su API.

## Método

- **Objetivo:** log10 de las vistas en YouTube Shorts. El error se lee como un factor: 2 significa equivocarse al doble o a la mitad.
- **Datos que usa:** si es «Si te pasa…/Cuando…», si el tema es familia o vergüenza, y la duración.
- **Sin ajuste de parámetros.** Se fijaron de entrada (Ridge con alfa 1; bosque de 500 árboles). Buscarlos con tan pocos datos sería sobreajustar.
- Los tests comprueban que cambiar el futuro no altera lo predicho, que el modelo principal no ve la retención y que el pronóstico no se sobrescribe.

## Límites

- **La validación es algo optimista.** Las agrupaciones «situación» y «tema social» salieron de mirar estos mismos videos ([fase 6](analisis.md)). Además, las tandas salieron casi seguidas: en la vida real, la anterior no tendría aún sus vistas definitivas.
- **La retención no sirve para predecir**: se mide a la vez que las vistas. Por eso ese modelo va solo como diagnóstico.
- **Solo YouTube.** Instagram da casi lo mismo a todo y TikTok es demasiado irregular.
- El modelo aprende de este canal y de estas semanas. No vale para otros canales.

## Reproducir

```bash
pip install -e ".[analysis]"
python -m hitl_analytics predict
python -m hitl_analytics.figures
```
