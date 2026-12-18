"""Presets de render de r05 (Cycles + OptiX, pensados para la RTX 2050).

Modos:
  prueba   -> imagen de revisión de cada etapa: 64 muestras, resolución al 50 %.
  preview  -> video de revisión: 16 muestras, resolución al 50 %.
  final    -> entrega: 32 muestras, resolución al 100 %.

Uso dentro de Blender:
  & $blender -b 'Universo2_Patio_r05.blend' --disable-autoexec --python-exit-code 1 `
      -P 'Scripts/render_config.py' -- prueba [fotograma] [nombre_png]
Sin argumentos extra solo aplica el preset y no guarda nada.

Medido el 2026-12-01 en el patio (963k píxeles ≈ 720x1280):
  Cycles 512 (Codex)        ~53 s/fotograma
  Cycles 64, sin persistente ~20 s
  Cycles 32, persistente      ~4.6 s  (desde el 2.º fotograma; el 1.º ~19 s)
  Cycles 64, persistente      ~6.9 s
Con personajes animados el tiempo sube porque hay que reconstruir mallas y pelo.
"""
import sys
import time
from pathlib import Path

import bpy

ESCENA = 'U2 · r02 · Patio y reparto'

PRESETS = {
    'prueba':  dict(samples=64, threshold=.03, percent=50),
    'preview': dict(samples=16, threshold=.08, percent=50),
    'final':   dict(samples=32, threshold=.05, percent=100),
}


def gpu():
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = d in devs
                return backend
        except (RuntimeError, TypeError):
            pass
    return 'CPU'


def aplicar(scene, modo):
    p = PRESETS[modo]
    backend = gpu()
    scene.render.engine = 'CYCLES'
    c = scene.cycles
    c.device = 'CPU' if backend == 'CPU' else 'GPU'
    c.samples = p['samples']
    c.use_adaptive_sampling = True
    c.adaptive_threshold = p['threshold']
    c.use_denoising = True
    c.denoiser = 'OPTIX' if backend == 'OPTIX' else 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 8, 3, 3, 4
    c.sample_clamp_indirect = 10
    c.use_light_tree = True
    # Lo que más ahorra en animación: no reconstruir la escena en cada fotograma.
    scene.render.use_persistent_data = True
    scene.render.resolution_percentage = p['percent']
    return backend


if __name__ == '__main__' and '--' in sys.argv:
    args = sys.argv[sys.argv.index('--') + 1:]
    modo = args[0] if args else 'prueba'
    s = bpy.data.scenes[ESCENA]
    bpy.context.window.scene = s
    backend = aplicar(s, modo)
    if len(args) >= 2:
        frame = int(args[1])
        nombre = args[2] if len(args) >= 3 else f'{modo}_f{frame:04d}.png'
        s.frame_set(frame)
        s.render.filepath = str(Path(bpy.data.filepath).parent / 'Pruebas' / nombre)
        t = time.perf_counter()
        bpy.ops.render.render(scene=s.name, write_still=True)
        print(f'TIEMPO {modo} {backend} f{frame} {time.perf_counter() - t:.2f} s', flush=True)
