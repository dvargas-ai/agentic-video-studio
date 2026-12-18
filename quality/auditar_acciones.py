"""Auditoría automática de TODAS las acciones horneadas de un personaje, fotograma a fotograma.

    blender -b Personajes/JOSUE.blend -P Scripts/auditar_acciones.py -- <carpeta> [filtro]

Por acción y fotograma (cada 2, que es el paso del horneado):
  * choques entre cápsulas propias (antebrazos, manos, tronco, cabeza, piernas) y brazos que se cruzan;
  * penetración REAL malla contra malla (mano/antebrazo dentro del tronco, la cabeza o el muslo; piernas entre sí),
    cada 6 fotogramas: es la que cuenta, las cápsulas solo avisan;
  * límites articulares: codo/rodilla doblados al revés (hiperextensión), flexión excesiva, muñeca y cuello forzados;
  * pies: hundidos en el suelo, patinando mientras apoyan, o los dos en el aire mucho rato sin ser un salto;
  * tirones (aceleración de los huesos) y bucles que no cierran;
  * dedos que se atraviesan entre sí;
  * malla del cuerpo: aristas estiradas o aplastadas respecto al reposo (deformaciones anatómicas, «caramelo» en
    muñecas y codos).
Escribe <carpeta>/<PERSONAJE>_acciones.json y un resumen en consola. No modifica el maestro.
"""
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.dont_write_bytecode = True
import acciones as AC
import auditar as AU
import cuerpo as CU

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sal = Path(args[0]).resolve() if args else AQUI.parent / 'Auditoria' / '3 acciones'
filtro = args[1] if len(args) > 1 else ''
sal.mkdir(parents=True, exist_ok=True)

rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.name.endswith('_RIG'))
Q = rig.name[:-4]
cu_obj = bpy.data.objects[Q + '_cuerpo']
cu = CU.Cuerpo(rig)
s = bpy.context.scene

# solo esqueleto y cuerpo (sin subdivisión, máscara ni suavizados): la deformación del esqueleto tal cual
for o in bpy.data.objects:
    if o not in (rig, cu_obj):
        o.hide_viewport = True
for m in cu_obj.modifiers:
    m.show_viewport = m.type == 'ARMATURE'

me = cu_obj.data
E = np.zeros(len(me.edges) * 2, np.int64)
me.edges.foreach_get('vertices', E)
E = E.reshape(-1, 2)


def coords():
    dg = bpy.context.evaluated_depsgraph_get()
    ev = cu_obj.evaluated_get(dg)
    X = np.empty(len(ev.data.vertices) * 3, np.float32)
    ev.data.vertices.foreach_get('co', X)
    return X.reshape(-1, 3)


# zona de cada vértice: el hueso de más peso (para decir DÓNDE está una deformación)
G = {g.index: g.name for g in cu_obj.vertex_groups}
DEF = {b.name for b in rig.data.bones if b.use_deform}
zona = np.array([G.get(max([x for x in v.groups if G.get(x.group) in DEF] or [None], key=lambda x: x.weight if x else 0).group, '?')
                 if any(G.get(x.group) in DEF for x in v.groups) else '?' for v in me.vertices])
cara = np.array([any(k in z for k in ('head', 'jaw', 'eye', 'tongue', 'teeth', 'oris', 'levator', 'risorius', 'nose', 'cheek', 'brow', 'lid', 'temporalis', 'special', 'oculi', 'orbicularis', 'ear')) for z in zona])
ok_aristas = ~(cara[E[:, 0]] | cara[E[:, 1]])                         # la cara la audita expresiones
con_cara = np.zeros(len(me.vertices), bool)                          # sin los vértices sueltos (ayudantes de MakeHuman)
for pl in me.polygons:
    con_cara[list(pl.vertices)] = True
ok_aristas &= con_cara[E[:, 0]] & con_cara[E[:, 1]]
s.frame_set(0)
rig.animation_data_create()
rig.animation_data.action = None
for pb in rig.pose.bones:
    pb.matrix_basis.identity()
bpy.context.view_layer.update()
X0 = coords()
L0 = np.linalg.norm(X0[E[:, 0]] - X0[E[:, 1]], axis=1)
ok_aristas &= L0 > .005                     # las aristas de 2–4 mm (entrepierna, pliegues) exageran el cociente
pie_v = np.array([('foot' in z or 'toe' in z) for z in zona])
suelo0 = float(X0[pie_v, 2].min())

DEDOS = [[f'finger{k}-{j}.{l}' for j in (1, 2, 3)] for k in range(1, 6) for l in 'LR']
DEDOS = [d for d in DEDOS if all(b in rig.pose.bones for b in d)]
PB = rig.pose.bones
MW = rig.matrix_world


def huesos():
    H = {}
    for pb in PB:
        H[pb.name] = np.array(MW @ pb.head)
        H[pb.name + ':t'] = np.array(MW @ pb.tail)
        H[pb.name + ':x'] = np.array((MW.to_3x3() @ pb.matrix.to_3x3()).col[0])
    return H


def ang(a, b):
    return math.degrees(math.acos(float(np.clip(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12), -1, 1))))


def nor(v):
    return v / (np.linalg.norm(v) + 1e-12)


def bisagras(H):
    """Flexión y sentido de flexión de codos y rodillas: el sentido es el signo del eje de giro sobre el eje X del
    hueso superior (se calibra con todo el catálogo: el signo minoritario con flexión > 12° es hiperextensión)."""
    out = {}
    for l in 'LR':
        for nom, a, b, c in (('codo', 'upperarm01', 'lowerarm01', 'wrist'), ('rodilla', 'upperleg01', 'lowerleg01', 'foot')):
            u = H[f'{b}.{l}'] - H[f'{a}.{l}']
            f = H[f'{c}.{l}'] - H[f'{b}.{l}']
            fl = ang(u, f)
            sg = float(np.sign(np.cross(u, f) @ H[f'{a}.{l}:x']))
            out[f'{nom}.{l}'] = (fl, sg)
        u = H[f'wrist.{l}'] - H[f'lowerarm01.{l}']
        h = H[f'finger3-1.{l}'] - H[f'wrist.{l}']
        out[f'muñeca.{l}'] = (ang(u, h), 0)
    out['cuello'] = (ang(H['neck01:t'] - H['neck01'], H['spine01:t'] - H['spine01']) if 'spine01' in H else 0, 0)
    out['cabeza'] = (ang(H['head:t'] - H['head'], H['neck01:t'] - H['neck01']), 0)
    return out


def dedos(H):
    """Mínima distancia entre dedos vecinos de la misma mano (segmentos de las tres falanges)."""
    peor = (1.0, '')
    for l in 'LR':
        F = {k: [H[f'finger{k}-{j}.{l}'] for j in (1, 2, 3)] + [H[f'finger{k}-3.{l}:t']] for k in range(1, 6) if f'finger{k}-1.{l}' in H}
        for k in range(1, 5):
            if k not in F or k + 1 not in F:
                continue
            for i in range(1 if k > 1 else 0, 3):           # sin la base (los metacarpos nacen juntos)
                for j in range(1, 3):
                    d = AU.dist(F[k][i], F[k][i + 1], F[k + 1][j], F[k + 1][j + 1])
                    if d < peor[0]:
                        peor = (d, f'{l}: dedo {k}-{i + 1} × dedo {k + 1}-{j + 1}')
    return peor


def capsulas(H):
    r = []
    for a, b in AU.PROPIOS + [('brazo.L', 'brazo.R'), ('antebrazo.L', 'brazo.R'), ('brazo.L', 'antebrazo.R'), ('antebrazo.L', 'cabeza'), ('antebrazo.R', 'cabeza')]:
        A, B = AU.CAPS[a], AU.CAPS[b]
        x = (A[2] + B[2]) * cu.e - AU.dist(H[A[0]], H[A[1]], H[B[0]], H[B[1]])
        r.append((x, f'{a} × {b}'))
    return max(r)


# penetración real malla contra malla (las cápsulas son gruesas: el tronco no es un cilindro)
def _grupo(f):
    return np.array([f(z) for z in zona])


PARTES = {
    'tronco': _grupo(lambda z: z.startswith(('spine', 'pelvis', 'clavicle', 'breast', 'neck', 'root'))),
    'cabeza': cara | _grupo(lambda z: z == 'head'),
}
for l in 'LR':
    PARTES['mano.' + l] = _grupo(lambda z, l=l: z.endswith('.' + l) and z.startswith(('lowerarm', 'wrist', 'finger', 'metacarpal')))
    PARTES['muslo.' + l] = _grupo(lambda z, l=l: z.endswith('.' + l) and z.startswith('upperleg'))
    PARTES['pierna.' + l] = _grupo(lambda z, l=l: z.endswith('.' + l) and z.startswith(('lowerleg', 'foot', 'toe')))
PARES = [('mano.L', 'tronco'), ('mano.R', 'tronco'), ('mano.L', 'cabeza'), ('mano.R', 'cabeza'), ('mano.L', 'mano.R'),
         ('mano.L', 'muslo.L'), ('mano.R', 'muslo.R'), ('mano.L', 'muslo.R'), ('mano.R', 'muslo.L'), ('pierna.L', 'pierna.R'), ('muslo.L', 'muslo.R')]
CARAS = [list(p.vertices) for p in me.polygons]
CARAS_DE = {}
for k, m in PARTES.items():
    CARAS_DE[k] = [c for c in CARAS if m[c].all()]


def penetra(X):
    """La parte A hundida dentro de la B: profundidad máxima (m) de un vértice de A bajo la superficie de B."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    peor = (0.0, '')
    arboles = {}
    V = None
    for a, b in PARES:
        ia = np.flatnonzero(PARTES[a] & con_cara)[::4]
        ib = PARTES[b]
        if not len(ia) or not ib.any():
            continue
        lo, hi = X[ib].min(0) - .06, X[ib].max(0) + .06            # cajas que ni se acercan: nada que medir
        ia = ia[((X[ia] > lo) & (X[ia] < hi)).all(1)]
        if not len(ia):
            continue
        if b not in arboles:
            V = V or [tuple(map(float, x)) for x in X]
            arboles[b] = BVHTree.FromPolygons(V, CARAS_DE[b], all_triangles=False)
        T = arboles[b]
        for i in ia:
            p = Vector(map(float, X[i]))
            h = T.find_nearest(p, .06)
            if h[0] is None:
                continue
            d = (p - h[0]).dot(h[1])
            # dentro de verdad: el punto más cercano es su proyección sobre la cara (vector paralelo a la normal); junto al
            # borde de la parte (cadera abierta hacia el muslo, cuello…) el más cercano cae en una arista y la normal engaña
            if d < -peor[0] and abs(d) > .85 * h[3]:
                peor = (-d, f'{a} dentro de {b}')
    return peor


acciones = []
with bpy.data.libraries.load(str(AQUI.parent / 'Acciones' / f'{Q}.blend')) as (a, b):
    b.actions = [n for n in a.actions if '_FACE_' not in n and filtro in n]
acciones = sorted(b.actions, key=lambda x: x.name)
print('ACCIONES', Q, len(acciones), flush=True)

CAT = AC.de(Q)
res = {}
signos = {}
t0 = time.time()
for ac in acciones:
    rig.animation_data.action = ac
    if ac.slots:
        rig.animation_data.action_slot = ac.slots[0]
    f0, f1 = int(ac.frame_range[0]), int(ac.frame_range[1])
    F = list(range(f0, f1 + 1, 2)) or [f0]
    J, B, Mx = [], [], []
    peor_def = (1.0, 1.0, '', '')
    ded = (1.0, '', 0)
    cap = (-1.0, '', 0)
    pen = (0.0, 0)
    mal = (0.0, '', 0)
    est = (0.0, '', 0, 0)            # estiramiento que se ve: cm ganados por una arista que más que dobla su largo
    for f in F:
        s.frame_set(f)
        H = huesos()
        J.append(H)
        B.append(bisagras(H))
        X = coords()
        L = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1)
        r = np.where(ok_aristas, L / np.maximum(L0, 1e-6), 1)
        i_max, i_min = int(r.argmax()), int(r.argmin())
        if r[i_max] > peor_def[0] or r[i_min] < peor_def[1]:
            peor_def = (max(peor_def[0], float(r[i_max])), min(peor_def[1], float(r[i_min])),
                        zona[E[i_max, 0]] if r[i_max] > peor_def[0] else peor_def[2], zona[E[i_min, 0]] if r[i_min] < peor_def[1] else peor_def[3])
        Mx.append((float(r.max()), float(r.min()), f))
        g_ = np.where(ok_aristas & (r > 1.8), L - L0, 0)
        if g_.max() > est[0]:
            est = (float(g_.max()), zona[E[int(g_.argmax()), 0]], f, int((g_ > .01).sum()))
        d = dedos(H)
        if d[0] < ded[0]:
            ded = (d[0], d[1], f)
        c = capsulas(H)
        if c[0] > cap[0]:
            cap = (c[0], c[1], f)
        if (f - f0) % 6 == 0 or f == F[-1]:
            m_ = penetra(X)
            if m_[0] > mal[0]:
                mal = (m_[0], m_[1], f)
        z = float(X[pie_v, 2].min()) - suelo0
        if z < pen[0]:
            pen = (z, f)
    # pies: patinan (apoyado y moviéndose) o flotan
    pat = (0.0, 0)
    aire = 0
    # en el sitio: el director mueve el objeto a |vel|·e m/s hacia −Y (o +Y hacia atrás); el pie apoyado debe
    # retroceder justo eso en el espacio del esqueleto
    a_ = CAT.get(ac.name)
    esp = np.zeros(2)
    if a_ is not None and a_.vel and not a_.raiz:
        esp = np.array([0, np.sign(a_.vel) * abs(a_.vel) * cu.e / s.render.fps])
    for l in 'LR':
        for i in range(1, len(J)):
            v = []
            for k in (f'toe2-1.{l}', f'foot.{l}'):
                z0 = cu.H[k][2]
                if J[i][k][2] < z0 + .012 and J[i - 1][k][2] < z0 + .012:
                    v.append(np.linalg.norm((J[i][k] - J[i - 1][k])[:2] / 2 - esp))        # por fotograma
            if v and min(v) > pat[0]:
                pat = (min(v), F[i])
    for H in J:
        if min(H[f'toe2-1.{l}'][2] - cu.H[f'toe2-1.{l}'][2] for l in 'LR') > .03 and min(H[f'foot.{l}'][2] - cu.H[f'foot.{l}'][2] for l in 'LR') > .03:
            aire += 1
    # tirones: aceleración por fotograma² de los huesos principales
    tir = (0.0, '', 0)
    if len(J) > 2:
        for b_ in AU.HUESOS:
            P = np.array([H[b_] for H in J])
            acc = np.linalg.norm(P[2:] - 2 * P[1:-1] + P[:-2], axis=1) / 4
            i = int(acc.argmax())
            if acc[i] > tir[0]:
                tir = (float(acc[i]), b_, F[i + 1])
    # cierre del bucle
    cierre = None
    if ac.use_cyclic and len(J) > 2:
        cierre = max(float(np.linalg.norm(J[0][b_] - J[-1][b_] - (J[0]['root'] - J[-1]['root']))) for b_ in AU.HUESOS if b_ != 'root')
    for k, (fl, sg) in B[0].items():
        if sg:
            for bb in B:
                if bb[k][0] > 12:
                    signos.setdefault(k, []).append(bb[k][1])
    res[ac.name] = dict(
        fotogramas=[f0, f1], ciclica=bool(ac.use_cyclic),
        estira=round(peor_def[0], 2), estira_zona=peor_def[2], aplasta=round(peor_def[1], 2), aplasta_zona=peor_def[3],
        estira_f=max(Mx)[2], aplasta_f=min(Mx, key=lambda x: x[1])[2],
        dedos_mm=round(ded[0] * 1000, 1), dedos_donde=ded[1], dedos_f=ded[2],
        cruce_cm=round(cap[0] * 100, 1), cruce=cap[1], cruce_f=cap[2],
        estira_cm=round(est[0] * 100, 1), estira_cm_zona=est[1], estira_cm_f=est[2], estira_aristas=est[3],
        penetra_cm=round(mal[0] * 100, 1), penetra=mal[1], penetra_f=mal[2],
        hunde_mm=round(pen[0] * 1000, 1), hunde_f=pen[1], patina_mm_f=round(pat[0] * 1000, 1), patina_f=pat[1],
        en_el_aire=round(aire / max(1, len(J)), 2), tiron_mm_f2=round(tir[0] * 1000, 1), tiron_hueso=tir[1], tiron_f=tir[2],
        cierre_mm=None if cierre is None else round(cierre * 1000, 1),
        flexion={k: round(max(bb[k][0] for bb in B), 1) for k in B[0]},
        _sentidos={k: [bb[k][1] for bb in B if bb[k][0] > 12] for k in B[0] if B[0][k][1] or True},
    )
    print(f'{ac.name:34} estira {peor_def[0]:.2f} aplasta {peor_def[1]:.2f} dedos {ded[0]*1000:5.1f}mm cruce {cap[0]*100:5.1f}cm penetra {mal[0]*100:4.1f}cm {mal[1]} '
          f'hunde {pen[0]*1000:6.1f}mm patina {pat[0]*1000:5.1f}mm/f tirón {tir[0]*1000:5.1f} | {peor_def[2]}/{peor_def[3]} {ded[1]} {cap[1]}', flush=True)

# hiperextensión: el sentido de flexión minoritario del catálogo
normal = {k: (1 if sum(1 for x in v if x > 0) >= sum(1 for x in v if x < 0) else -1) for k, v in signos.items()}
for n, r in res.items():
    S = r.pop('_sentidos')
    r['hiperextension'] = sorted(k for k, v in S.items() if k in normal and any(x == -normal[k] for x in v))
(sal / f'{Q}_acciones.json').write_text(json.dumps(dict(personaje=Q, sentido_normal=normal, acciones=res), ensure_ascii=False, indent=1, default=float), encoding='utf-8')
print('HECHO', Q, len(res), f'{time.time() - t0:.0f}s', flush=True)
