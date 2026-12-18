"""Auditoría automática de brazos: ¿alguna mano o antebrazo se mete en la cabeza o el pecho de OTRO
personaje? ¿algún brazo queda totalmente recto? Recorre el episodio cada 2 fotogramas.

  -P Scripts/auditar_brazos.py -- [t0 t1]
Imprime una línea por choque/brazo recto (tiempo, quién, con quién, profundidad) y un resumen.
"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_config as rc

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
todos = 'todos' in args                 # 'todos': incluye a Vera
args = [a for a in args if a != 'todos']
s = bpy.data.scenes[rc.ESCENA]
fps = s.render.fps
f0 = int(float(args[0]) * fps) + 1 if args else s.frame_start
f1 = int(float(args[1]) * fps) + 1 if len(args) > 1 else s.frame_end
rigs = [o for o in s.objects if o.type == 'ARMATURE' and o.name.endswith(' A · plantilla de postura')
        and o.animation_data and o.animation_data.action and (todos or o.name.split(' A ·')[0] != 'Vera')]
print('RIGS', len(rigs), [o.name.split(' A ·')[0] for o in rigs], flush=True)
nombre = lambda r: r.name.replace(' A · plantilla de postura', '')
problemas = []
for f in range(f0, f1 + 1, 2):
    s.frame_set(f)
    t = (f - 1) / fps
    cuerpos = {}
    brazos = {}
    for r in rigs:
        W = r.matrix_world
        pb = r.pose.bones
        cab = W @ ((pb['head'].head + pb['head'].tail) / 2)
        pecho = W @ pb['spine01'].head
        cuerpos[r] = [(cab, .1), (pecho, .13)]
        for l in 'LR':
            H = W @ pb[f'upperarm01.{l}'].head
            K = W @ pb[f'lowerarm01.{l}'].head
            A = W @ pb[f'wrist.{l}'].head
            M = W @ pb[f'finger3-1.{l}'].head
            brazos[(r, l)] = (H, K, A, M)
            recto = (A - H).length / ((K - H).length + (A - K).length)
            if recto > .985:
                problemas.append((t, f'{nombre(r)} brazo {l} recto ({recto:.3f})'))
    for (r, l), (H, K, A, M) in brazos.items():
        pts = [K.lerp(A, u) for u in (.3, .6, 1.0)] + [A.lerp(M, .5), M]
        for otro, esferas in cuerpos.items():
            if otro is r:
                continue
            for c, rad in esferas:
                d = min((p - c).length for p in pts)
                if d < rad:
                    problemas.append((t, f'{nombre(r)} mano/antebrazo {l} dentro de {nombre(otro)} ({(rad - d) * 100:.1f} cm)'))
vistos = {}
for t, txt in problemas:
    clave = txt.split(' (')[0]
    if clave not in vistos or t - vistos[clave][-1][0] > .3:
        vistos.setdefault(clave, []).append([t, t])
    else:
        vistos[clave][-1][1] = t
for clave, tramos in sorted(vistos.items()):
    for a, b in tramos:
        print(f'PROBLEMA {a:6.2f}–{b:6.2f} s  {clave}', flush=True)
print(f'AUDITORIA {len(problemas)} muestras con problema, {sum(len(v) for v in vistos.values())} tramos', flush=True)
