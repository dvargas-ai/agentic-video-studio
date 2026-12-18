# Producción: de un guion a un video 3D, por código

Cada episodio es un **script de Python que construye la escena entera en Blender**: decorado, personajes, actuación, cámaras, luz y render. No se anima nada a mano. El agente de producción (Claude Code) escribe el script de cada episodio usando estas librerías, y el director humano aprueba las láminas antes del render final.

> Código de referencia: hace falta Blender 5.3 y los modelos maestros de los personajes (`.blend`), que no se publican (ver [docs/etica_y_licencias.md](../docs/etica_y_licencias.md)).

## Personajes ([`characters/`](characters/))

| Módulo | Qué hace |
|---|---|
| `personajes.py` | **Director por órdenes.** `R.entra('JOSUE', (0, 4))`, `j.caminar(...)`, `j.mirar(d)`, `j.cara({'FEAR': .4})`, `j.coger(copa, t=3)`. Traduce cada orden a curvas del esqueleto, con transiciones y capas. |
| `acciones.py` | Motor de acciones: cada acción es una función del tiempo que devuelve una pose. La forma de moverse de cada personaje sale de su `ESTILO`. |
| `expresiones.py` | Recetas de cara sobre los controles faciales, mezclables (`mezclar({'FACE_ANGRY': .6, ...})`), con mirada, lágrimas y temblor. |
| `agarres.py` | Perfiles de agarre por tipo de objeto (copa, botella, móvil, herramienta, bolsa…): altura de la mano, orientación y cierre de dedos según el grosor. |
| `rostro.py` | Transfiere un rostro externo a la malla animable de MakeHuman: puntos de referencia → deformación suave → ajuste a la superficie → textura. |
| [`CATALOGO.md`](characters/CATALOGO.md) | Catálogo generado de **360 entradas**: caminatas, acciones cotidianas, reacciones, gestos, poses, manos y expresiones. |

```python
from personajes import Reparto
R = Reparto(bpy.context.scene)
j = R.entra('JOSUE', (0, 4)); d = R.entra('DANILO', (1, 4))
llega = j.caminar([(0, 0)], t=0, accion='JOSUE_WALK_COMEDIC')
j.mirar(d, t=.5, dur=2)
j.cara({'FEAR': .4, 'AWKWARD': .5}, t=.5)
d.accion('DANILO_SHRUG', t=llega)
```

## Pipeline ([`pipeline/`](pipeline/))

| Paso | Módulo | Qué hace |
|---|---|---|
| Orquestación | `ep.ps1` | Lanzador por pasos: `asr · construir · animatic · preview · final · montar-*`. |
| Transcripción | `asr.py` | faster-whisper → tiempos por palabra; corrige la ortografía contra el guion. |
| Lip-sync | `habla.py` | Español → visemas **por reglas** (el español se escribe casi como se pronuncia), con coarticulación y gestos al hablar. Sin modelo de fonemas. |
| Escena | `corto.py` | Base común: modelado, materiales procedurales, visibilidad por tramos, cámara por planos, luz y render. |
| Render | `perfil_eevee.py`, `render_config.py` | Perfil EEVEE (~1–2 s/fotograma a 720p en una RTX 2050) que compensa lo que EEVEE hace peor que Cycles. Presets de Cycles + OptiX. |
| Montaje | `montaje_corto.py` | Fotogramas + voz + efectos + música con *ducking* + subtítulos palabra a palabra + pregunta final → MP4 720 × 1280 con PyAV. |
| Rehacer la voz | `recolocar_voz.py` | Encaja una voz regrabada en los tiempos de la anterior, frase a frase, **sin volver a renderizar**. |

## Episodio de ejemplo ([`example_episode/`](example_episode/))

U2_EP045, *«¿Sabías que si eres el hermano del medio…?»*: el guion (`guion.txt`), el plan de planos (`plan.json`), el script que construye la escena (`ep045.py`), el montaje (`montaje.py`) y cuatro láminas de revisión.

| | | | |
|---|---|---|---|
| ![P01](example_episode/laminas/P01_00.70.jpg) | ![P04](example_episode/laminas/P04_04.40.jpg) | ![P07](example_episode/laminas/P07_08.30.jpg) | ![P10](example_episode/laminas/P10_13.70.jpg) |

Resultado: 23,4 s, 703 fotogramas, render final de 34 min, ~27 600 vistas en YouTube a los tres días.
