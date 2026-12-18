# Control de calidad: auditorías automáticas + revisión humana

Un video generado por código falla de formas propias: una mano que atraviesa una cabeza, un brazo que se cruza con el otro, un objeto que parpadea durante un fotograma, un personaje oscuro sobre un fondo oscuro. Estas auditorías los buscan **antes** de que el director vea las láminas. Lo que pasa las auditorías lo revisa una persona.

| Auditoría | Qué detecta | Cómo |
|---|---|---|
| `auditar_cuerpos.py` | Extremidades metidas en el cuerpo de **otro** personaje | Cada personaje es un conjunto de cápsulas (tronco, cuello, cabeza, brazo, antebrazo, mano); se mide la distancia segmento a segmento en todo el episodio. |
| `auditar_brazos.py` | Manos o antebrazos dentro de la cabeza o el pecho de otro; brazos totalmente rectos (poco naturales) | Recorrido cada 2 fotogramas. |
| `auditar_acciones.py` | Problemas en **cada una** de las acciones del catálogo | Choques entre cápsulas propias, penetración real malla contra malla, bisagras fuera de rango y dedos imposibles, fotograma a fotograma. |
| `comprobar.py` | Lo que «parpadea» o «salta» en un video | Evalúa la escena real: objetos que aparecen y desaparecen, saltos de posición, objetos agarrados que se separan de la mano. |
| `invariantes.py` | Cambios en lo que no se puede tocar | Compara cámara, encuadre, posiciones y colores aprobados contra una base guardada; falla si algo cambió. |
| `auditar_contraste.py` | Personajes que se confunden con el fondo | Contraste de luminancia entre la banda central y los márgenes de cada lámina (≥ 3:1 deseable); es una alarma barata. |
| `auditar_video.py` | Problemas del MP4 final | Formato, duración, pista de audio y fotogramas de control por toma. |

## La parte humana

El director revisa cada episodio en tres puntos de control: **láminas** de cada plano → *(preview en 144p, hasta el 13-dic)* → **render final**. Nada se publica sin su aprobación explícita.

Sus correcciones no se pierden: las que se repiten se convierten en reglas para los agentes. Algunos ejemplos:

- en una seña de «tres pasos», plano medio con los tres dedos visibles;
- iluminación sin quemar (menos exposición, más contraste, menos saturación);
- subtítulos al 70 % de la altura.

Las revisiones registradas están en `data/processed/quality_audits.csv`, y los mensajes del director por video, en la vista `v_video_hitl`.
