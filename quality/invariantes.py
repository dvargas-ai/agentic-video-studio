"""Protege lo que no se toca: cámara, encuadre, posiciones, pared, vegetación y colores aprobados.

  -- guardar      escribe Scripts/invariantes_base.json (solo en la etapa 0)
  -- comprobar    compara el .blend actual con la base y falla si algo cambió
"""
import json
import sys
from pathlib import Path

import bpy

ESCENA = 'U2 · r02 · Patio y reparto'
BASE = Path(__file__).resolve().parent / 'invariantes_base.json'
PATIO = ('Yeso de cal', 'Hojas ·', 'Rama de olivo', 'Barro cocido')


def r(v):
    return [round(float(x), 5) for x in v]


def color(mat):
    n = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if mat and mat.use_nodes else None
    return r(n.inputs['Base Color'].default_value) if n else None


def leer():
    s = bpy.data.scenes[ESCENA]
    s.frame_set(1)
    bpy.context.view_layer.update()
    cam = s.camera
    d = {
        'camara': [r(row) for row in cam.matrix_world] + [[cam.data.type, round(cam.data.ortho_scale, 5),
                                                          round(cam.data.shift_x, 5), round(cam.data.shift_y, 5)]],
        'resolucion': [s.render.resolution_x, s.render.resolution_y],
        'posiciones': {},
        'colores_ropa_patio': {},
        'patio': {m.name: color(m) for m in bpy.data.materials if m.name.startswith(PATIO)},
        'luces': {o.name: r(o.location) + [round(o.data.energy, 4)] for o in s.objects if o.type == 'LIGHT'},
    }
    for name in ('Nico', 'Bruno', 'Vera'):
        actor = bpy.data.collections[f'{name} · rostro A']
        rig = next(o for o in actor.all_objects if o.type == 'ARMATURE')
        d['posiciones'][name] = [r(row) for row in rig.matrix_world]
        atuendos = next(c for c in actor.children if c.name.startswith('Atuendos'))
        patio = next(c for c in atuendos.children if c.get('look') == 'patio')
        for o in patio.objects:
            if o.type == 'MESH' and 'prenda' in o:
                d['colores_ropa_patio'][o['prenda']] = color(o.active_material)
    return d


def comparar(a, b, ruta=''):
    errores = []
    if isinstance(a, dict):
        for k in set(a) | set(b):
            if k not in a or k not in b:
                errores.append(f'{ruta}/{k}: falta en uno de los dos')
            else:
                errores += comparar(a[k], b[k], f'{ruta}/{k}')
    elif isinstance(a, list) and a and isinstance(a[0], (list, dict, float, int)) and not isinstance(a[0], bool):
        if len(a) != len(b):
            return [f'{ruta}: longitud distinta']
        for i, (x, y) in enumerate(zip(a, b)):
            if isinstance(x, float) and isinstance(y, (int, float)):
                if abs(x - y) > 1e-4:
                    errores.append(f'{ruta}[{i}]: {x} -> {y}')
            else:
                errores += comparar(x, y, f'{ruta}[{i}]')
    elif a != b:
        errores.append(f'{ruta}: {a} -> {b}')
    return errores


if __name__ == '__main__':
    modo = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'comprobar'
    actual = leer()
    if modo == 'guardar':
        BASE.write_text(json.dumps(actual, indent=1, ensure_ascii=False), encoding='utf-8')
        print('INVARIANTES guardados', BASE)
    else:
        errores = comparar(json.loads(BASE.read_text(encoding='utf-8')), actual)
        for e in errores:
            print('CAMBIO PROTEGIDO', e)
        if errores:
            raise SystemExit(1)
        print('INVARIANTES OK')
