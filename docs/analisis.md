# Análisis estadístico (fase 6)

Corte del 2026-12-19. Pregunta: de lo que se ve en el [dashboard](dashboard.md), ¿qué aguanta un contraste y qué puede ser casualidad?

**En corto**

1. **En YouTube, la retención es lo que más va con las vistas** (Spearman 0,82). La relación se mantiene al descontar la fecha y la duración.
2. **«Si te pasa…» y «Cuando…» y los temas de familia y vergüenza tienen muchas más vistas en YouTube.** Todavía no se puede saber cuál de los dos, formato o tema, pesa más, porque casi siempre fueron juntos.
3. **Cada red va por su lado.** En Instagram y TikTok no se detecta diferencia entre formatos.
4. **No se detecta relación entre gastar más, o renderizar más tiempo, y tener más vistas.**

Los puntos 1 y 2 son **hipótesis fuertes, no conclusiones**: salieron de mirar estos mismos datos. Se ponen a prueba con las tandas 8 y 9 ([predicciones](#predicciones-escritas-de-antemano)).

![Retención y vistas en YouTube](img/fase6_retencion.png)

## Contrastes principales

Muestra: videos desde U2_EP007 (la etapa de formatos) con 7 días o más en la red analizada.

| Pregunta | n | Efecto | IC 95 % | p (Holm) | Lectura |
|---|---|---|---|---|---|
| YouTube: ¿más retención va con más vistas? | 28 | Spearman 0,82 | 0,60 a 0,92 | 0,0003 | Sí, relación fuerte |
| YouTube: ¿«Si te pasa…/Cuando…» frente al resto? | 9 y 19 | mediana ×9,0 | ×2,2 a ×13,8 | 0,0005 | Sí, tamaño muy incierto |
| YouTube: ¿familia y vergüenza frente al resto? | 7 y 21 | mediana ×9,1 | ×4,3 a ×13,8 | 0,0008 | Sí, tamaño muy incierto |
| ¿Lo que funciona en YouTube funciona en Instagram? | 26 | Spearman 0,49 | 0,08 a 0,79 | 0,037 | Algo, relación moderada |
| TikTok: ¿los largos se ven menos veces enteros? | 24 | Spearman −0,46 | −0,75 a −0,05 | 0,050 | En el límite: no concluyente |
| YouTube: ¿los largos retienen menos? | 28 | Spearman −0,35 | −0,62 a 0,03 | 0,071 | No concluyente |

## ¿Aguantan?

| Comprobación | Retención | Formato | Tema |
|---|---|---|---|
| Muestra ampliada (4 días o más, 39 videos) | 0,82 | ×4,4 | ×5,8 |
| Quitando un video cualquiera | 0,80 a 0,85 | ×7,9 a ×9,7 | ×8,5 a ×9,7 |
| Con control | 0,79 sin fecha ni duración | ×6,9 dentro de la misma tanda | ×6,8 dentro de la misma tanda |

- El efecto del formato **baja a la mitad** al añadir los videos de 4 a 7 días: la dirección es estable, el «×9» no.
- El control por fecha importa, porque los videos recientes tienen más vistas (Spearman 0,47) y el formato «Si te pasa…» se usó más al final.
- «Si te pasa…/Cuando…» también retiene más (mediana del 82 % frente al 63 %). Descontada la retención, el formato conserva relación con las vistas (0,56).
- Dentro de los demás formatos, la retención sigue yendo con las vistas (0,67). No es solo un efecto del formato.

### Formato y tema van pegados

Videos de YouTube con 4 días o más:

| | Familia o vergüenza | Otros temas |
|---|---|---|
| **«Si te pasa…/Cuando…»** | 15 videos · mediana 18 972 | 3 videos · mediana 6 810 |
| **Otros formatos** | 1 video · 28 178 | 20 videos · mediana 3 006 |

Con 3 videos y 1 video en las casillas cruzadas, separar los dos efectos sería adivinar.

## Cada red por su lado

![Vistas por red y formato](img/fase6_redes.png)

- **Instagram** da casi lo mismo a todo: la mitad central de los videos está entre 1 687 y 1 987 vistas.
- **TikTok** es muy irregular: la mitad central va de 27 a 315. La relación con YouTube es nula (−0,04), aunque con 23 videos el intervalo es amplio (−0,60 a 0,47).
- **Pocas publicaciones concentran las vistas.** Contando todos los videos publicados, los 5 más vistos suman el 34 % en YouTube, el 58 % en Instagram y el 74 % en TikTok.

## Coste y trabajo (exploratorio, YouTube)

| Con más vistas, ¿va…? | Spearman | p sin corregir |
|---|---|---|
| gastar más | 0,23 | 0,24 |
| más mensajes del director | 0,31 | 0,11 |
| más minutos de render | −0,06 | 0,75 |

No detectar relación no demuestra que no exista: con 28 videos solo se ven efectos grandes.

## Predicciones escritas de antemano

Escritas el 2026-12-19. De los 14 videos de las tandas 8 y 9, solo uno (U2_EP057) estaba publicado en la lista de YouTube, con su primera hora de datos. Se evalúan cuando los 14 tengan 7 días:

| Predicción en YouTube | Se cumple si |
|---|---|
| Más retención irá con más vistas | Spearman > 0,4 |
| «Si te pasa…/Cuando…» (5 videos) superará a los otros formatos (9) | razón de medianas > 1,5 |
| Familia y vergüenza (8 videos) superarán a los otros temas (6) | razón de medianas > 1,5 |

Estas tandas mezclan mejor formato y tema: 4 videos son de familia o vergüenza **sin** el formato «Cuando…», y ayudarán a separar los dos efectos. Mientras tanto quedan fuera de todos los contrastes. El estado está en [`predictions.csv`](../data/analysis/predictions.csv).

## Método

- **Rangos, medianas y logaritmos**, porque las vistas tienen cola larga y unos pocos videos dominarían cualquier media.
- **Valores p por permutación** (20 000) e **intervalos por bootstrap** (10 000), con semilla fija. No se supone normalidad. En los grupos, p contrasta la media de log(vistas) y el efecto que se muestra es la razón de medianas.
- **Corrección de Holm** en las 6 preguntas principales. Controles y exploración llevan p sin corregir.
- **Un video, una fila por red.** Si se publicó dos veces, cuenta la publicación con más vistas.
- Los tests comprueban que el método **no encuentra efectos donde no los hay** y que las cifras publicadas corresponden a los datos actuales.

## Límites

- **Es observacional.** Formato, tema, fecha y calidad cambiaron a la vez: nada de esto prueba causas.
- **Retención y vistas se miden a la vez.** No se sabe cuál empuja a cuál.
- **Las vistas son las del corte, no las del día 7 exacto.** En los dos últimos cortes casi no crecían (mediana por debajo del 0,2 % diario en todas las edades), así que la diferencia de edad pesa poco. Con más cortes se usará la lectura del día 7.
- **Los videos no son independientes del todo**: comparten canal, días y tanda. Los intervalos reales son algo más anchos.

## Reproducir

```bash
pip install -e ".[analysis]"
python -m hitl_analytics stats      # → data/analysis/ (unos 2 minutos)
python -m hitl_analytics.figures    # → docs/img/fase6_*.png
```
