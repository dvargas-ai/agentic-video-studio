"""Comprobaciones temporales de una escena ya horneada: lo que se ve «parpadear» o «saltar» en un vídeo.

    import comprobar as CO
    hallazgos = CO.temporal(bpy.context.scene, 1, 300, R)        # R = Reparto (opcional, para los agarres)
    CO.imprimir(hallazgos)

Busca, fotograma a fotograma (evaluando la escena de verdad, no las curvas):
  * objetos que aparecen/desaparecen (hide_render, visible_get, MASK y modificadores que se encienden/apagan);
  * saltos de posición o giro (más de `salto` m o `giro` grados de un fotograma al siguiente, y 2,5 veces más que
    en los fotogramas vecinos: un movimiento rápido y continuo no cuenta) y cambios de escala;
  * cambios de material asignado;
  * caras: claves de forma que saltan de golpe (más de 0,3 en un fotograma —0,7 en los párpados— y 2,5 veces más que
    en los fotogramas vecinos: una sorpresa rápida pero continua no cuenta);
  * objetos cogidos que resbalan en la mano (el punto de agarre se mueve respecto a la muñeca);
  * candidatos a z-fighting: caras de cajas de objetos estáticos en el mismo plano y solapadas.
"""
import math

import bpy
import numpy as np


def _estado(o):
    return (o.hide_render, o.visible_get() if hasattr(o, 'visible_get') else True,
            tuple((m.name, m.show_render) for m in getattr(o, 'modifiers', ())),
            tuple(s.material.name if s.material else '' for s in getattr(o, 'material_slots', ())))


ESCALA_LIBRE = ('lágrima',)          # crecen desde 0 a propósito (se forman y caen)


def temporal(s, f0, f1, R=None, salto=.12, giro=25., ignora=()):
    obs = [o for o in s.objects if o.type in ('MESH', 'CURVE', 'EMPTY', 'CURVES', 'FONT') and o.name not in ignora]
    H = []
    prev = {}
    M = {o.name: [] for o in obs}
    sujetos = []
    if R is not None:
        for p in R.P.values():
            for c in p.cosas:
                sujetos.append((p, c))
    agarre = {id(c): [] for _, c in sujetos}
    claves = {o.name: [] for o in obs if o.type == 'MESH' and o.data.shape_keys and len(o.data.shape_keys.key_blocks) > 1}
    for fr in range(f0, f1 + 1):
        s.frame_set(fr)
        for n in claves:                                   # caras: claves de forma que saltan de un fotograma al siguiente
            claves[n].append([k.value for k in s.objects[n].data.shape_keys.key_blocks])
        for o in obs:
            e = _estado(o)
            if o.name in prev and prev[o.name] != e:
                a, b = prev[o.name], e
                que = []
                if a[0] != b[0] or a[1] != b[1]:
                    que.append('visible ' + ('→ oculto' if not b[1] or b[0] else '→ visible'))
                if a[2] != b[2]:
                    que.append('modificadores ' + ', '.join(f'{n}:{"on" if r else "off"}' for (n, r), (_, r0) in zip(b[2], a[2]) if r != r0))
                if a[3] != b[3]:
                    que.append(f'material {a[3]} → {b[3]}')
                H.append(dict(tipo='cambio', obj=o.name, f=fr, que='; '.join(que)))
            prev[o.name] = e
            W = np.array(o.matrix_world)
            if o.type in ('MESH', 'CURVES', 'CURVE', 'FONT'):              # el centro de la geometría, no el origen
                c = np.mean(np.array([list(v) for v in o.bound_box]), 0)
                W = W.copy()
                W[:3, 3] = W[:3, :3] @ c + W[:3, 3]
            M[o.name].append(W)
        for p, c in sujetos:
            fps = s.render.fps
            if c['t'] * fps + 1 <= fr <= ((c['fin'] if c['fin'] is not None else 1e9) * fps + 1):
                rig = p.rig
                if c['l'] == 'LR':                                          # a dos manos: entre las dos muñecas
                    a_ = np.array(rig.matrix_world @ rig.pose.bones['wrist.L'].matrix)
                    b_ = np.array(rig.matrix_world @ rig.pose.bones['wrist.R'].matrix)
                    W = np.eye(4)
                    W[:3, 3] = (a_[:3, 3] + b_[:3, 3]) / 2
                else:
                    W = np.array(rig.matrix_world @ rig.pose.bones['wrist.' + c['l']].matrix)
                o = c['o']
                gp = np.array(o.matrix_world) @ np.array([*c['punto'], 1])
                agarre[id(c)].append((fr, np.linalg.inv(W) @ gp))
    for n, L in M.items():
        if len(L) < 2:
            continue
        A = np.array(L)
        P = A[:, :3, 3]
        d = np.linalg.norm(np.diff(P, axis=0), axis=1)
        vec = np.maximum(np.r_[0, d[:-1]], np.r_[d[1:], 0])      # lo que se mueve en los fotogramas de al lado
        for i in np.flatnonzero((d > salto) & (d > 2.5 * vec)):  # salto aislado: correr rápido no es saltar
            H.append(dict(tipo='salto', obj=n, f=f0 + int(i) + 1, que=f'{d[i] * 100:.0f} cm en un fotograma'))
        S = np.linalg.norm(A[:, :3, :3], axis=1)
        ds = np.abs(np.diff(S, axis=0)).max(1) / np.maximum(S[:-1].max(1), 1e-9)
        for i in np.flatnonzero(ds > .01) if not any(k in n for k in ESCALA_LIBRE) else ():
            H.append(dict(tipo='escala', obj=n, f=f0 + int(i) + 1, que=f'escala cambia {ds[i] * 100:.1f} %'))
        Rm = A[:, :3, :3] / np.maximum(S[:, None, :], 1e-9)
        for i in range(len(Rm) - 1):
            c_ = np.clip((np.trace(Rm[i].T @ Rm[i + 1]) - 1) / 2, -1, 1)
            g = math.degrees(math.acos(c_))
            if g > giro:
                H.append(dict(tipo='giro', obj=n, f=f0 + i + 1, que=f'{g:.0f}° en un fotograma'))
    for n, V in claves.items():
        V = np.array(V)
        if len(V) < 2:
            continue
        nombres = [k.name for k in s.objects[n].data.shape_keys.key_blocks]
        dv = np.abs(np.diff(V, axis=0))
        tope = np.array([.7 if 'ojo_cierra' in k else .3 for k in nombres])   # un parpadeo cierra en 2–3 fotogramas
        vec = np.maximum(np.vstack([dv[:1] * 0, dv[:-1]]), np.vstack([dv[1:], dv[:1] * 0]))   # lo que cambia al lado
        for i, j in zip(*np.nonzero((dv > tope) & (dv > 2.5 * vec))):   # un salto aislado, no una transición rápida
            H.append(dict(tipo='cara', obj=n, f=f0 + int(i) + 1, que=f'clave {nombres[j]} salta {V[i, j]:.2f} → {V[i + 1, j]:.2f}'))
    for (p, c) in sujetos:
        L = agarre[id(c)]
        n = int(c['mezcla'] * s.render.fps) + 2
        if len(L) > n + 2:
            X = np.array([x[1][:3] for x in L[n:]])
            dev = np.linalg.norm(X - X[0], axis=1).max()
            if dev > .01:
                H.append(dict(tipo='resbala', obj=c['o'].name, f=L[n][0], que=f'en la mano de {p.n} se mueve {dev * 100:.1f} cm respecto a la muñeca'))
    # z-fighting: cajas en el mismo plano (solo objetos que no se mueven)
    est = [o for o in obs if o.type == 'MESH' and len(M[o.name]) and np.ptp(np.array(M[o.name])[:, :3, 3], axis=0).max() < 1e-5 and o.visible_get()]
    cajas = {}
    for o in est:
        B = np.array([o.matrix_world @ __import__('mathutils').Vector(c) for c in o.bound_box])
        cajas[o.name] = (B.min(0), B.max(0))
    nombres = list(cajas)
    for i, a in enumerate(nombres):
        for b in nombres[i + 1:]:
            (a0, a1), (b0, b1) = cajas[a], cajas[b]
            sol = np.minimum(a1, b1) - np.maximum(a0, b0)
            for ax in range(3):
                otros = [k for k in range(3) if k != ax]
                if (sol[otros] > .01).all():
                    for pa, pb in ((a0[ax], b0[ax]), (a1[ax], b1[ax])):     # mismo lado: caras que se ven a la vez
                        if True:
                            if abs(pa - pb) < .0005:
                                H.append(dict(tipo='z-fighting', obj=f'{a} / {b}', f=f0, que=f'caras coplanares en el eje {"XYZ"[ax]} a {pa:.3f}'))
    return H


def imprimir(H, tope=60):
    """Agrupa los hallazgos seguidos del mismo tipo y objeto: «f120–f135 (16 fotogramas)»."""
    if not H:
        print('TEMPORAL: sin hallazgos', flush=True)
        return
    G = []
    for h in sorted(H, key=lambda h: (h['tipo'], h['obj'], h['f'])):
        g = G[-1] if G else None
        if g and g['tipo'] == h['tipo'] and g['obj'] == h['obj'] and h['f'] - g['f1'] <= 2:
            g['f1'], g['n'] = h['f'], g['n'] + 1
        else:
            G.append(dict(h, f1=h['f'], n=1))
    for g in G[:tope]:
        rango = f"f{g['f']}" if g['n'] == 1 else f"f{g['f']}–f{g['f1']} ({g['n']})"
        print(f"TEMPORAL {g['tipo']:10} {rango:18} {g['obj']}: {g['que']}", flush=True)
    if len(G) > tope:
        print(f'TEMPORAL … y {len(G) - tope} grupos más', flush=True)
