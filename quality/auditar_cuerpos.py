"""Auditoría de contacto cuerpo a cuerpo (más estricta que auditar_brazos): cada personaje es un conjunto de
cápsulas (tronco, cuello, cabeza, brazo, antebrazo, mano) y se mide la distancia entre las de personajes
distintos. Si se solapan, hay «unión»: una extremidad metida en otro cuerpo.

  -P Scripts/auditar_cuerpos.py -- [t0 t1] [paso] [todos]
"""
import sys
from pathlib import Path

import bpy
from mathutils.geometry import intersect_line_line

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_config as rc

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
todos = 'todos' in args                 # 'todos': incluye a Vera (en EP001 no actuaba)
args = [a for a in args if a != 'todos']
s = bpy.data.scenes[rc.ESCENA]
fps = s.render.fps
f0 = int(float(args[0]) * fps) + 1 if args else s.frame_start
f1 = int(float(args[1]) * fps) + 1 if len(args) > 1 else s.frame_end
paso = int(args[2]) if len(args) > 2 else 2
rigs = [o for o in s.objects if o.type == 'ARMATURE' and o.name.endswith(' A · plantilla de postura')
        and o.animation_data and o.animation_data.action and (todos or o.name.split(' A ·')[0] != 'Vera')]
nombre = lambda r: r.name.replace(' A · plantilla de postura', '')


def dist_seg(a, b, c, d):
    """Distancia mínima entre los segmentos ab y cd (muestreo fino, robusto)."""
    best = 9.0
    for i in range(9):
        p = a.lerp(b, i / 8)
        cd = d - c
        L = cd.length_squared
        u = 0 if L < 1e-9 else max(0, min(1, (p - c).dot(cd) / L))
        best = min(best, (p - c.lerp(d, u)).length)
    for i in range(9):
        p = c.lerp(d, i / 8)
        ab = b - a
        L = ab.length_squared
        u = 0 if L < 1e-9 else max(0, min(1, (p - a).dot(ab) / L))
        best = min(best, (p - a.lerp(b, u)).length)
    return best


def capsulas(r):
    W = r.matrix_world
    pb = r.pose.bones
    g = lambda b, cola=False: W @ (pb[b].tail if cola else pb[b].head)
    cap = {'tronco': (g('spine05'), g('spine01'), .13), 'cuello': (g('neck01'), g('head'), .06),
           'cabeza': (g('head'), g('head', True), .1)}
    for l in 'LR':
        cap[f'brazo {l}'] = (g(f'upperarm01.{l}'), g(f'lowerarm01.{l}'), .045)
        cap[f'antebrazo {l}'] = (g(f'lowerarm01.{l}'), g(f'wrist.{l}'), .038)
        cap[f'mano {l}'] = (g(f'wrist.{l}'), g(f'finger3-1.{l}'), .035)
    return cap


problemas = []
for f in range(f0, f1 + 1, paso):
    s.frame_set(f)
    t = (f - 1) / fps
    C = {r: capsulas(r) for r in rigs}
    for i, r in enumerate(rigs):
        for q in rigs[i + 1:]:
            if (C[r]['cabeza'][0] - C[q]['cabeza'][0]).length > 1.6:
                continue
            for n1, (a, b, r1) in C[r].items():
                for n2, (c, d, r2) in C[q].items():
                    if n1 in ('tronco', 'cuello', 'cabeza') and n2 in ('tronco', 'cuello', 'cabeza') and False:
                        continue
                    pen = r1 + r2 - dist_seg(a, b, c, d)
                    if pen > .015:
                        problemas.append((t, f'{nombre(r)} {n1} ↔ {nombre(q)} {n2}', pen))
vistos = {}
for t, clave, pen in problemas:
    if clave not in vistos or t - vistos[clave][-1][1] > .3:
        vistos.setdefault(clave, []).append([t, t, pen])
    else:
        vistos[clave][-1][1] = t
        vistos[clave][-1][2] = max(vistos[clave][-1][2], pen)
for clave, tramos in sorted(vistos.items(), key=lambda kv: kv[1][0][0]):
    for a, b, pen in tramos:
        print(f'UNION {a:6.2f}–{b:6.2f} s  {clave}  ({pen * 100:.1f} cm)', flush=True)
print(f'AUDITORIA_CUERPOS {len(problemas)} muestras, {sum(len(v) for v in vistos.values())} tramos', flush=True)
