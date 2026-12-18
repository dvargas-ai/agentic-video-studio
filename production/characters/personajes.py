"""Director de personajes: Josué, Danilo y Zule actuando a partir de órdenes sencillas.

    import sys; sys.path.insert(0, '…/Universo 2/Personajes/Scripts')
    from personajes import Reparto
    R = Reparto(bpy.context.scene)                       # 30 fps
    j = R.entra('JOSUE', (0, 0), giro=0)                 # giro 0 = mira hacia −Y; + = hacia su izquierda
    d = R.entra('DANILO', (1, 0))
    fin = j.caminar([(0, -2)], t=0, accion='JOSUE_WALK_COMEDIC')
    j.mirar(d, t=.5); j.cara('WORRIED' …, t=1); j.sujetar(taza, 'R', t=0, grosor=.07)
    j.hacer('JOSUE_REACTION_SHOCK', t=fin)
    R.hornear(1, 240)

Todo se suma por capas en cada fotograma: cuerpo → brazos → manos → objetos → mirada → cara → habla. Nada toca los maestros.
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parents[1] / 'Base' / 'Scripts')]
import acciones as AC
import auditar
import cuerpo as CU
import expresiones as EX

sua = AC.sua
FPS = 30
CAPAS = {'todo': None, 'arriba': ('tor', 'cab', 'hom', 'bra', 'man'), 'brazos': ('hom', 'bra', 'man'), 'cabeza': ('cab',), 'piernas': ('cad', 'cadr', 'pie', 'rod')}
VISEMA = {  # boca de cada sonido sobre los controles de la cara
    'A': {'boca_abre': .55}, 'E': {'boca_abre': .34, 'boca_estira': .22, 'labios_separa': .2}, 'I': {'boca_abre': .16, 'boca_estira': .36, 'labios_separa': .3},
    'O': {'boca_abre': .36, 'labios_pico': .45}, 'U': {'boca_abre': .14, 'labios_pico': .75}, 'M': {'labios_aprieta': .55}, 'F': {'labio_sup_sube': .18, 'labios_separa': .2, 'boca_abre': .04},
    'C': {'boca_abre': .20, 'labios_separa': .2}, 'S': {'boca_abre': .07, 'boca_estira': .18, 'labios_separa': .35}, 'L': {'boca_abre': .24, 'labios_separa': .2}}


def rampa(t, a, b, entra, sale):
    """0→1→0 suave entre a y b (b None = se queda)."""
    w = sua((t - a) / entra) if entra > 0 else float(t >= a)
    if b is not None:
        w *= 1 - sua((t - b + sale) / max(sale, 1e-6))
    return w if t >= a else 0


def grosor_mano(base, grosor):
    """Cierra los dedos según el diámetro del objeto (5 cm = la pose tal cual)."""
    f = float(np.clip(1.24 - (grosor - .03) * 11, .38, 1.35))
    m = CU.MANOS[base].copy()
    m[:10] *= f
    return m


def curvas(idb, accion, camino, V, f0, paso=1, grupo='', tol=1e-5):
    """Escribe V (fotogramas × canales) como curvas lineales; un canal quieto ocupa una sola clave."""
    V = np.asarray(V, float)
    for i in range(V.shape[1]):
        y = V[:, i]
        x = f0 + np.arange(len(y)) * paso
        if np.ptp(y) < tol:
            x, y = x[:1], y[:1]
        fc = accion.fcurve_ensure_for_datablock(idb, camino, index=i, group_name=grupo) if V.shape[1] > 1 else accion.fcurve_ensure_for_datablock(idb, camino, group_name=grupo)
        kp = fc.keyframe_points
        kp.clear()
        kp.add(len(x))
        kp.foreach_set('co', np.stack([x, y], 1).astype(np.float32).ravel())
        kp.foreach_set('interpolation', np.ones(len(x), np.int32))
        fc.update()


def asigna(idb, nombre):
    """Acción nueva y propia para un bloque de datos."""
    ad = idb.animation_data or idb.animation_data_create()
    ad.action = bpy.data.actions.new(nombre)
    return ad.action


def continuos(Q):
    """Evita saltos de signo entre cuaterniones seguidos."""
    for i in range(1, len(Q)):
        if Q[i] @ Q[i - 1] < 0:
            Q[i] = -Q[i]
    return Q


RITMO = dict(JOSUE=.27, DANILO=.24, ZULE=.29)                          # respiraciones por segundo en calma
INCLINA_CADERA = .55                                                   # reparto de `inclinar` entre cadera y espalda
AGITA = {'RUN_PANIC': 1, 'RUN': .8, 'PANIC': 1, 'WALK_FAST': .3, 'LIFT': .4, 'PUSH': .4, 'PULL': .4, 'SCREAM': .8, 'FURIOUS': .7, 'CRY': .6, 'FEAR': .5, 'DESPERATE': .6}


class Personaje:
    def __init__(self, R, nombre, pos, giro, reposo):
        self.R, self.n = R, nombre
        with bpy.data.libraries.load(str(AQUI.parent / f'{nombre}.blend')) as (a, b):
            b.collections = [nombre]
        self.col = b.collections[0]
        R.s.collection.children.link(self.col)
        O = {o.name.split('.0')[0]: o for o in self.col.objects}
        self.rig = O[nombre + '_RIG']
        self.malla = O.get(nombre + '_cara') or O[nombre + '_cuerpo']
        self.llaves = self.malla.data.shape_keys
        self.cu = CU.Cuerpo(self.rig)
        self.acc = AC.de(nombre)
        self.e = self.cu.e
        self.pos0, self.giro0 = np.array(pos, float)[:2], float(giro)
        self.reposo = reposo
        self.clips, self.rutas, self.giros, self.caras, self.miras, self.manos, self.toques, self.cosas, self.palabras = [], [], [], [], [], [], [], [], []
        self.inclinas = []
        self.parpadeos, self.vis = [], None
        self.rng = random.Random(sum(map(ord, nombre)))

    # ------------------------------------------------------------ órdenes
    def accion(self, id):
        id = id if id.startswith(self.n + '_') else f'{self.n}_{id}'
        if id not in self.acc:
            raise KeyError(f'{id} no existe; mira CATALOGO.md')
        return self.acc[id]

    def hacer(self, id, t=0, dur=None, fuerza=1, ritmo=1, entra=.22, sale=.28, capa='todo', cara=True, desde=0):
        """Acción del catálogo. `dur` mayor que la acción = se queda en la última pose (o repite, si es ciclo). Devuelve cuándo acaba."""
        ac = self.accion(id)
        d = dur if dur is not None else (ac.dur - desde) / ritmo
        self.clips.append(dict(ac=ac, t=t, fin=t + d, fuerza=fuerza, ritmo=ritmo, entra=entra, sale=sale, capa=capa, desde=desde))
        if ac.cara and cara:
            p = {ac.cara: 1} if isinstance(ac.cara, str) else ac.cara
            self.caras.append(dict(p={k: v * fuerza for k, v in p.items()}, t=t, fin=t + d, entra=.22, sale=.35, auto=True))
        return t + d

    def caminar(self, puntos, t=0, accion='WALK', ritmo=1, entra=.35, sale=.35, mira=None):
        """Camina por los puntos (x, y) a la velocidad propia de la acción, así los pies no patinan. Devuelve la hora de llegada."""
        ac = self.accion(accion)
        v = abs(ac.vel) * self.e * ritmo
        self.rutas.append(dict(p=[np.array(q, float)[:2] for q in (puntos if hasattr(puntos[0], '__len__') else [puntos])], t=t, v=v, atras=ac.vel < 0, entra=entra, sale=sale, fin=None))
        r = self.rutas[-1]
        ini = self.donde(t)[0]
        P = [ini] + r['p']
        largo = sum(np.linalg.norm(b - a) for a, b in zip(P, P[1:]))
        r['fin'] = t + largo / v + (entra + sale) / 2
        r['P'] = P
        self.hacer(accion, t, r['fin'] - t, ritmo=ritmo, entra=entra, sale=sale, desde=ac.dur * .31)
        return r['fin']

    def girar(self, hacia, t=0, dur=.7):
        """Gira el cuerpo hacia grados, un punto u otro personaje; los pies dan los pasitos solos."""
        self.giros.append(dict(h=hacia, t=t, dur=dur))
        return t + dur

    def cara(self, pesos, t=0, fuerza=1, entra=.25, dur=None, sale=.35):
        """'ANGRY' o {'ANGRY': .6, 'SURPRISE': .4}; sin `dur` se queda hasta la siguiente."""
        p = {pesos: 1} if isinstance(pesos, str) else pesos
        self.caras.append(dict(p={k: v * fuerza for k, v in p.items()}, t=t, fin=None if dur is None else t + dur, entra=entra, sale=sale, auto=False))

    def mirar(self, a, t=0, dur=None, cabeza=.75, entra=.28, sale=.35):
        """Mira a un punto, objeto o personaje con ojos y cabeza (`cabeza` = qué parte hace el cuello)."""
        self.miras.append(dict(a=a, t=t, fin=None if dur is None else t + dur, cab=cabeza, entra=entra, sale=sale))

    def mano(self, pose, lado='R', t=0, dur=None, entra=.18, sale=.2, grosor=None):
        m = grosor_mano(pose, grosor) if grosor else CU.MANOS[pose]
        for l in lado:
            self.manos.append(dict(m=m, l=l, t=t, fin=None if dur is None else t + dur, entra=entra, sale=sale))

    def tocar(self, a, lado='R', t=0, dur=1, dedos=(0, -1, .1), palma=(0, 0, -1), codo=None, entra=.35, sale=.35):
        """Lleva la muñeca a un punto del mundo, un objeto o (personaje, hueso). Direcciones en el espacio del personaje."""
        s = 1 if lado == 'L' else -1
        self.toques.append(dict(a=a, l=lado, ori=np.array([*dedos, *palma], float), polo=np.array(codo or (s * .6, .4, -1), float), t=t, fin=t + dur, entra=entra, sale=sale))

    def sujetar(self, obj, lado='R', t=0, dur=None, grosor=None, agarre='CILINDRO', pos=(0, 0, 0), giro=(0, 0, 0), caer=None, punto=None, dejar=None, mezcla=.15):
        """Engancha un objeto a la mano (o a las dos con 'LR'). Su eje Z sale por el lado del pulgar.
        Con 'LR', grosor = ancho del objeto (usar con HOLD_BOTH). pos = (dedos, palma, pulgar) en metros · caer = altura del suelo si al soltarlo se cae.
        punto = punto de agarre en coordenadas del objeto (por defecto su origen) · dejar = (x, y, z) donde queda al soltarlo
        · mezcla = segundos en que el objeto pasa de donde estaba a su sitio en la mano (sin saltos).
        Mejor usar `coger` / `dejar`, que además llevan la mano al objeto."""
        grosor = grosor or (.22 if lado == 'LR' else .05)
        fin = None if dur is None else t + dur
        n0 = len(self.manos)
        if agarre:
            self.mano(agarre, lado, t - .12, None if dur is None else dur + .12, grosor=None if lado == 'LR' else grosor)
        c = dict(_manos=self.manos[n0:], o=obj, l=lado, t=t, fin=fin, gro=grosor, pos=np.array(pos, float), R=np.array(Euler([math.radians(x) for x in giro]).to_matrix()), caer=caer, K=[], v=None,
                 punto=np.zeros(3) if punto is None else np.array(punto, float), dejar=None if dejar is None else np.array(dejar, float), mezcla=mezcla, quien=self)
        self.cosas.append(c)
        return c

    def inclinar(self, grados, t=0, dur=1, entra=.4, sale=.45):
        """Inclina el tronco hacia delante (o atrás si es negativo) por encima de lo que haga la acción."""
        self.inclinas.append(dict(g=grados, t=t, fin=t + dur, entra=entra, sale=sale))

    def _alcance(self, f, l, t):
        """Grados de inclinación del tronco para que la muñeca llegue a f(t) con el brazo casi estirado (0 si llega)."""
        pos, g = self.donde(t)
        H, d = self.cu.H, self.cu.lado[l]
        brazo = sum(d['lb'])
        meta = self.a_local(f(t), pos, g)
        cad = ('spine05', 'spine04', 'spine03', 'spine02', 'spine01')
        for gr in range(0, 64, 2):
            # bisagra de cadera (55 %) + columna repartida en cinco vértebras (45 %), como en Cuerpo.resolver
            cg, tg = gr * INCLINA_CADERA, gr * (1 - INCLINA_CADERA)
            x = H['root'] + self.e * np.array([0, .06 * gr / 60, -.02 * gr / 60]) + CU.rx(cg) @ (H['spine05'] - H['root'])
            for i, b in enumerate(cad):
                sig = cad[i + 1] if i < 4 else f'upperarm01.{l}'
                x = x + CU.rx(cg + tg * (i + 1) / 5) @ (H[sig] - H[b])
            if np.linalg.norm(meta - x) < brazo * .95:
                return min(64, round(gr * 1.15))
        self.R.avisos = getattr(self.R, 'avisos', []) + [f'{self.n}: no llega a {np.round(f(t), 2)} ni inclinándose (t={t:.2f}); acércalo']
        return 62

    def coger(self, obj, lado='R', t=0, perfil='botella', alcance=.55, dur=None, caer=None, inclina=True, **cambios):
        """Va a por el objeto y lo coge: la muñeca llega al punto de agarre en `alcance` segundos (IK), los dedos se cierran
        según el grosor y el objeto queda en la mano a partir de `t` sin teletransportarse. Perfiles en agarres.PERFILES.
        inclina=False: no se inclina para llegar (cuando otra acción ya lo acerca, p. ej. CROUCH o sentado)."""
        import agarres as AG
        P = AG.resolver(obj, perfil, **cambios)
        lado = P.get('lado', lado) if lado != 'LR' else 'LR'
        punto = np.array(P['punto'], float) * np.array(obj.scale)
        bpy.context.view_layer.update()                                # matrix_world de objetos recién creados
        W0 = np.array(obj.matrix_world)
        meta = W0[:3, :3] / np.array(obj.scale) @ punto + W0[:3, 3]           # punto de agarre en el mundo
        R0 = W0[:3, :3] / np.array(obj.scale)
        acostado = lado != 'LR' and abs(R0[2, 2]) < .5 and P.get('agarre') in ('CILINDRO', 'HERRAMIENTA', 'PINZA') \
            and 'dedos' not in cambios and 'palma' not in cambios
        if acostado:
            # mango tumbado (herramienta en la mesa): se coge desde arriba, palma abajo, dedos rodeándolo de delante
            pos, g = self.donde(t)
            ax = self.a_local(R0[:, 2] + np.array([pos[0], pos[1], 0]), pos, g)   # eje del mango visto por el personaje
            ax = CU.nor(np.array([ax[0], ax[1], 0]))
            n = np.array([-ax[1], ax[0], 0])
            n = n if n[1] < 0 else -n
            if lado == 'L':
                n[0] = -n[0]                                            # los perfiles son de la mano derecha
            P = dict(P, dedos=tuple(n + [0, 0, -.25]), palma=(0, 0, -1))
        lados = 'LR' if lado == 'LR' else lado
        inc, fs = 0, []
        for l in lados:
            off = 0 if lado != 'LR' else (1 if l == 'L' else -1) * P['grosor'] / 2
            # a dos manos el ancho ya va en `off` (palma contra el costado): no se suma otra vez en _muñeca_para
            f = self._muñeca_para(meta, P if lado != 'LR' else dict(P, grosor=0), l, off)
            fs.append(f)
            inc = max(inc, self._alcance(f, l, t)) if inclina else 0
            # peso completo desde t − alcance·0,2 hasta t + 0,12 (la rampa de salida empieza DESPUÉS de cogerlo)
            esp = np.array([-1. if l == 'L' else 1., 1, 1])
            self.tocar(f, l, t=t - alcance, dur=alcance + .12 + .45, dedos=tuple(np.array(P['dedos']) * esp),
                       palma=tuple(np.array(P['palma']) * esp) if lado != 'LR' else ((-1 if l == 'L' else 1), 0, 0), entra=alcance * .8, sale=.45)
        if inc:                                                         # se inclina lo justo para llegar
            self.inclinar(inc, t - alcance, alcance + .15 + .55, entra=alcance * .85, sale=.55)
        c = self.sujetar(obj, lado, t, dur, P['grosor'], P['agarre'], P['pos'], P['giro'], caer, punto=P['punto'], mezcla=.18)
        c['afinar'] = (fs, meta)                                        # el reparto mide el error real y lo corrige
        c['conserva'] = P.get('conserva', True)                         # se coge como está, sin girarlo de golpe
        c['vertical'] = P.get('vertical', False)                        # copas y vasos: siempre derechos
        c['R_dejar'] = R0.copy() if acostado else None                  # al dejarlo vuelve a quedar como estaba (tumbado)
        c['_P'] = P
        if lado == 'LR':
            # a dos manos: tras cogerlo, las palmas siguen los costados del objeto mientras lo sube a la altura de carga
            # y lo lleva delante del cuerpo (las muñecas y el objeto van juntos: no hay hueco ni manos atravesándolo)
            c['llevar'] = self._llevar(c, meta, P, t, P.get('carga', (0, -.36, None)))
        return c

    def _llevar(self, c, meta0, P, t0, carga, sube=.7):
        H = self.cu.H
        zc = carga[2] if carga[2] is not None else H['upperarm01.R'][2] - .33
        loc = np.array([carga[0], carga[1], zc], float)

        def destino(t):
            pos, g = self.donde(t)
            k = sua((t - t0) / sube)
            return np.array(meta0) * (1 - k) + self.a_mundo(loc, pos, g) * k
        ts = []
        for l in 'LR':
            esp = np.array([-1. if l == 'L' else 1., 1, 1])
            off = (1 if l == 'L' else -1) * P['grosor'] / 2
            d = CU.nor(np.array(P['dedos'], float) * esp)
            pa = CU.nor(np.array(P['palma'], float) * esp)
            e = self.e

            def f(t, d=d, pa=pa, off=off):
                _, g = self.donde(t)
                M = CU.rz(g)
                return destino(t) - M @ (d * .083 * e + pa * .016) + M @ np.array([off, 0, 0])
            self.tocar(f, l, t=t0, dur=1e4, dedos=tuple(d), palma=((-1 if l == 'L' else 1), 0, 0), entra=.3, sale=.4)
            ts.append(self.toques[-1])
        return ts

    def dejar(self, obj, donde, t, alcance=.6, lado=None):
        """Lleva el objeto a `donde` (x, y, z del punto de apoyo de su base) y lo suelta en `t`. Termina el agarre que
        esté activo en ese momento."""
        c = next((c for c in reversed(self.cosas) if c['o'] == obj and c['t'] <= t and (c['fin'] is None or c['fin'] >= t)), None)
        if c is None:
            raise ValueError(f'{self.n} no tiene {obj.name} en la mano en t={t}')
        c['fin'], c['dejar'], c['_alc'] = t, np.array(donde, float), alcance
        for m in c.get('_manos', ()):                           # los dedos se abren al soltarlo y ya no vuelven a cerrarse
            m['fin'], m['sale'] = t + .05, .2
        # la muñeca va a donde tiene que estar para que el objeto apoye en `donde`
        import agarres as AG
        lo, hi = AG.caja(obj)
        sc = np.array(obj.scale)
        Rt = c.get('R_dejar') if c.get('R_dejar') is not None else np.eye(3)   # como quedará apoyado
        esq = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) * sc
        base = (esq @ Rt.T)[:, 2].min()
        gp = Rt @ (c['punto'] * sc)
        meta = np.array(donde, float) + np.array([gp[0], gp[1], gp[2] - base])   # el punto de agarre con el objeto apoyado
        if c.get('R_dejar') is not None:
            P = dict(c['_P'], grosor=c['gro'])
        else:
            P = dict(dedos=(0, -1, .1) if c['l'] != 'LR' else (0, -1, 0), palma=(1, 0, 0), grosor=c['gro'] if c['l'] != 'LR' else 0)
        for m in c.get('llevar', ()):                          # la carga a dos manos termina con la mano que lo apoya
            m['fin'] = t + .5
        inc = 0
        for l in (c['l'] if c['l'] != 'LR' else 'LR'):
            off = 0 if c['l'] != 'LR' else (1 if l == 'L' else -1) * c['gro'] / 2
            f = self._muñeca_para(meta, P, l, off)
            inc = max(inc, self._alcance(f, l, t))
            esp = np.array([-1. if l == 'L' else 1., 1, 1])
            self.tocar(f, l, t=t - alcance, dur=alcance + .1 + .4, dedos=tuple(np.array(P['dedos']) * esp),
                       palma=tuple(np.array(P['palma']) * esp) if c['l'] != 'LR' else ((-1 if l == 'L' else 1), 0, 0), entra=alcance * .8, sale=.4)
        if inc:
            self.inclinar(inc, t - alcance, alcance + .15 + .55, entra=alcance * .85, sale=.55)
        for l in c['l']:                                       # 'R', 'L' o las dos
            self.manos.append(dict(m=CU.MANOS['ABIERTA'], l=l, t=t, fin=t + .35, entra=.12, sale=.2))
        return c

    def _muñeca_para(self, meta, P, l, off):
        """Función t → posición de muñeca para que el centro del agarre caiga en `meta` con la mano orientada según
        P['dedos'] / P['palma'] (espacio del personaje, que gira con él)."""
        esp = np.array([-1. if l == 'L' else 1., 1, 1])                 # los perfiles son de la mano derecha
        d = CU.nor(np.array(P['dedos'], float) * esp)
        pa = CU.nor(np.array(P['palma'], float) * esp)
        e, gro = self.e, P['grosor']

        corr = np.zeros(3)                                              # corrección medida en la primera pasada

        def f(t):
            _, g = self.donde(t)
            M = CU.rz(g)
            return np.array(meta) - M @ (d * .083 * e + pa * (.016 + gro / 2)) + M @ np.array([off, 0, 0]) - corr
        f.corr, f.meta = corr, np.array(meta, float)
        return f

    def hablar(self, palabras):
        """[(inicio, fin, 'palabra')] en segundos: mueve la boca y cabecea en los acentos."""
        self.palabras += palabras

    # ------------------------------------------------------------ dónde está el cuerpo
    def donde(self, t):
        """(posición, giro en grados) del cuerpo en el instante t, según rutas, giros y acciones que avanzan."""
        pos, g = self.pos0.copy(), self.giro0
        ev = [('r', r['t'], r) for r in self.rutas if r['fin'] is not None] + [('g', r['t'], r) for r in self.giros] + [('c', c['t'], c) for c in self.clips if c['ac'].raiz]
        for tipo, t0, r in sorted(ev, key=lambda x: x[1]):
            if t < t0:
                break
            if tipo == 'g':
                h = r['h']
                if not isinstance(h, (int, float)):
                    q = self.R.punto(h, t)[:2] - pos
                    h = math.degrees(math.atan2(q[0], -q[1]))
                g += ((h - g + 180) % 360 - 180) * sua((t - t0) / r['dur'])
            elif tipo == 'c':
                x = r['ac'].raiz(min(t, r['fin']) * r['ritmo'] - t0 * r['ritmo'] + r['desde'])
                c, s = math.cos(math.radians(g)), math.sin(math.radians(g))
                x = np.array(x, float)
                pos += np.array([c * x[0] - s * x[1], s * x[0] + c * x[1]]) * self.e
                g += x[2]
            else:
                P, T = r['P'], r['fin'] - t0
                u = min(t - t0, T)
                en, sa = r['entra'], r['sale']
                F = lambda x: x ** 3 - x ** 4 / 2                      # integral de la rampa suave
                s = en * F(min(1, u / en)) + max(0, min(u, T - sa) - en)
                if u > T - sa:
                    s += sa * (.5 - F(1 - (u - T + sa) / sa))
                s *= r['v']
                i, a = 0, 0
                L = [np.linalg.norm(b - a_) for a_, b in zip(P, P[1:])]
                while i < len(L) - 1 and s > a + L[i]:
                    a += L[i]
                    i += 1
                k = min(1, (s - a) / max(L[i], 1e-6))
                pos = P[i] + (P[i + 1] - P[i]) * k
                rum = lambda j: math.degrees(math.atan2(*(lambda d: (d[0], -d[1]))(P[j + 1] - P[j]))) + (180 if r['atras'] else 0)
                # el giro en cada esquina se reparte en 70 cm
                gi = g + ((rum(0) - g + 180) % 360 - 180) * sua(u / max(.45, en))
                for j in range(len(L) - 1):
                    esq = sum(L[:j + 1])
                    gi += ((rum(j + 1) - rum(j) + 180) % 360 - 180) * sua((s - esq + .35) / .7)
                g = gi
        return pos, g

    def a_mundo(self, v, pos, g):
        c, s = math.cos(math.radians(g)), math.sin(math.radians(g))
        return np.array([c * v[0] - s * v[1] + pos[0], s * v[0] + c * v[1] + pos[1], v[2]])

    def a_local(self, v, pos, g):
        c, s = math.cos(math.radians(g)), math.sin(math.radians(g))
        x, y = v[0] - pos[0], v[1] - pos[1]
        return np.array([c * x + s * y, -s * x + c * y, v[2]])

    # ------------------------------------------------------------ una pose
    def prepara(self, t0, t1):
        self.pies = {l: dict(anc=None, off=np.zeros(3), off0=np.zeros(3), sube=-9, paso=None) for l in 'LR'}
        self.cabe, self.ojos, self.G = np.zeros(3), np.zeros(2), None
        self.agit, self.aire, self.respira = 0, self.rng.uniform(0, 6.28), 0
        t, self.parpadeos = t0 + self.rng.uniform(.6, 1.8), []
        while t < t1:
            self.parpadeos.append(t)
            t += .22 if self.rng.random() < .14 else self.rng.uniform(1.7, 4.2)
        self.fase = [self.rng.uniform(0, 6.28) for _ in range(6)]
        self.clips.sort(key=lambda c: c['t'])
        self.caras.sort(key=lambda c: (c['t'], not c['auto']))
        if self.palabras:
            import habla
            self.tt = np.arange(t0, t1 + 1 / FPS, 1 / FPS)
            self.vis = habla.pista_visemas(self.palabras, self.tt)
            self.ace = habla.acentos(self.palabras)

    def evalua(self, t, dt):
        B, n, f = CU.BASE, self.n, self.fase
        pos, g = self.donde(t)
        ac = self.accion(self.reposo)
        p = {**B, **ac.pose(t, n)}
        metas = {l: [(p['ik.' + l][0], ac.marcos[0 if l == 'L' else 1], p['ik.' + l][1:], p['ori.' + l], p['polo.' + l])] for l in 'LR'}
        libre, camina = 0, 0
        for c in self.clips:
            w = rampa(t, c['t'], c['fin'], c['entra'], c['sale'])
            if w <= 0:
                continue
            ac = c['ac']
            q = {**B, **ac.pose((t - c['t']) * c['ritmo'] + c['desde'], n)}
            capa = CAPAS.get(c['capa'], ('hom.' + c['capa'], 'bra.' + c['capa'], 'man.' + c['capa']))
            va = lambda k: capa is None or k in capa or k[:-2] in capa
            for k in p:
                if va(k) and k[:2] != 'ik' and k[:3] != 'ori' and k[:4] != 'polo':
                    x = q[k]
                    if c['fuerza'] != 1 and k[:3] in ('cad', 'tor', 'cab', 'hom', 'bra'):
                        x = B[k] + (x - B[k]) * c['fuerza']
                    p[k] = p[k] * (1 - w) + x * w
            for i, l in enumerate('LR'):
                if va('bra.' + l):
                    metas[l] = [(m[0] * (1 - w), *m[1:]) for m in metas[l]] + [(q['ik.' + l][0] * w, ac.marcos[i], q['ik.' + l][1:], q['ori.' + l], q['polo.' + l])]
            if capa is None:
                libre = libre * (1 - w) + (0 if ac.pies else w)
                camina = camina * (1 - w) + (w if ac.vel else 0)
        # vida: respiración y pequeños ajustes
        r = lambda a, b, i: a * math.sin(b * t + f[i])
        p['tor'] = p['tor'] + [r(.25, .8, 0), r(.4, .7, 1), r(.5, .53, 2)]
        agit = 0
        for c in self.clips:                                           # correr cansa; el pánico y el llanto aceleran
            agit = max(agit, rampa(t, c['t'], c['fin'], c['entra'], c['sale']) * next((x for k, x in AGITA.items() if k in c['ac'].id), 0))
        for c in self.caras:
            agit = max(agit, rampa(t, c['t'], c['fin'], c['entra'], c['sale']) * max(AGITA.get(k, 0) * x for k, x in c['p'].items()) if c['p'] else 0)
        self.agit += (agit - self.agit) * (1 - math.exp(-dt / (.7 if agit > self.agit else 4)))
        self.aire += dt * 2 * math.pi * RITMO[n] * (1 + 1.3 * self.agit)
        a = .5 - .5 * math.cos(self.aire + .45 * math.sin(self.aire))     # toma aire algo más rápido de lo que lo suelta
        self.respira = a * (1 + .6 * self.agit)
        for l in 'LR':
            p['hom.' + l] = p['hom.' + l] + [2.2 * self.respira, 0]
        p['tor'] = p['tor'] - [.8 * self.respira, 0, 0]
        for c in self.inclinas:
            w = rampa(t, c['t'], c['fin'], c['entra'], c['sale'])
            if w > 0:
                k = c['g'] * w
                p['cadr'] = p['cadr'] + [k * INCLINA_CADERA, 0, 0]          # se dobla por la cadera…
                p['tor'] = p['tor'] + [k * (1 - INCLINA_CADERA), 0, 0]      # …y por la espalda
                p['cad'] = p['cad'] + [0, .06 * k / 60, -.02 * k / 60]       # el culo va atrás para no caerse
        p['cab'] = p['cab'] + [.3 * self.respira, 0, 0]
        p['cab'] = p['cab'] + [r(.9, .9, 3), r(.8, .61, 4), r(1.1, .47, 5)]
        # manos y objetos
        for m in self.manos:
            w = rampa(t, m['t'], m['fin'], m['entra'], m['sale'])
            if w > 0:
                p['man.' + m['l']] = p['man.' + m['l']] * (1 - w) + m['m'] * w
        for m in self.toques:
            w = rampa(t, m['t'], m['fin'], m['entra'], m['sale'])
            if w > 0:
                x = self.a_local(self.R.punto(m['a'], t), pos, g) / self.e
                l = m['l']
                metas[l] = [(a[0] * (1 - w), *a[1:]) for a in metas[l]] + [(w, 'mundo', x, m['ori'], m['polo'])]
        for c in self.cosas:                                           # a dos manos, las palmas se separan según el ancho
            w = rampa(t, c['t'] - .3, c['fin'], .3, .3) if c['l'] == 'LR' and not c.get('llevar') else 0
            for l, s in (('L', 1), ('R', -1)) if w > 0 else ():
                metas[l] = [(a[0], a[1], np.array(a[2]) + [s * w * (c['gro'] - .22) / 2 / self.e, 0, 0], *a[3:]) for a in metas[l]]
        for l in 'LR':
            p['metas.' + l] = metas[l]
        # pies clavados en el suelo: lo que se apoya no se mueve; si queda lejos, da un pasito
        for l, s in (('L', 1), ('R', -1)):
            q, E = p['pie.' + l].copy(), self.pies[l]
            m = self.a_mundo([q[0] * self.e, q[1] * self.e, 0], pos, g)
            T = np.array([m[0], m[1], q[4] + g])
            otro = self.pies['R' if l == 'L' else 'L']
            if libre > .5:
                if E['anc'] is not None or E['paso']:
                    E['anc'], E['paso'], E['sube'], E['off0'] = None, None, t, E['ant'] - T
                E['off'] = E['off0'] * (1 - sua((t - E['sube']) / .3))
                sal = T + E['off']
            elif E['paso']:
                t0, de, d = E['paso']
                u = (t - t0) / d
                sal = de + (T - de) * sua(u)
                q[2] += .055 * math.sin(math.pi * min(u, 1))
                q[3] += 16 * math.sin(math.pi * min(u, 1)) * (1 - u)
                if u >= 1:
                    E['paso'], E['anc'], E['off'] = None, T.copy(), np.zeros(3)
            elif q[2] < .006:
                if E['anc'] is None:
                    E['anc'] = T + E['off']
                D = T - E['anc']
                lejos = math.hypot(D[0], D[1]) / self.e
                if camina < .5 and (lejos > .055 or abs(D[2]) > 14) and not otro['paso']:
                    E['paso'] = (t, E['anc'].copy(), .22 if lejos > .2 else .28)
                sal = E['anc']
                E['off'] = E['anc'] - T
            else:
                if E['anc'] is not None:
                    E['anc'], E['sube'], E['off0'] = None, t, E['off']
                E['off'] = E['off0'] * (1 - sua((t - E['sube']) / .26))
                sal = T + E['off']
                q[2] += .10 * min(.5, np.linalg.norm(E['off0'][:2])) * math.sin(math.pi * min(1, (t - E['sube']) / .26))
            if E['anc'] is None and E.get('ant') is not None and libre < .5:   # pie que avanza = pie que se levanta
                q[2] = max(q[2], min(.045, np.linalg.norm((sal - E['ant'])[:2]) / dt * .03))
            E['ant'] = sal
            x = self.a_local([sal[0], sal[1], 0], pos, g)
            q[0], q[1], q[4] = x[0] / self.e, x[1] / self.e, sal[2] - g
            p['pie.' + l] = q
        # cara
        pesos, au = {}, {}
        for c in self.caras:
            w = rampa(t, c['t'], c['fin'], c['entra'], c['sale'])
            if w > 0:
                pesos = {k: v * (1 - w) for k, v in pesos.items()}
                for k, v in c['p'].items():
                    k = k.replace(n + '_', '').replace('FACE_', '')
                    pesos[k] = pesos.get(k, 0) + v * w
        v, ap = EX.mezclar(pesos, n)
        if self.vis is not None:
            i = min(int(round((t - self.tt[0]) * FPS)), len(self.tt) - 1)
            W = {k: x[i] for k, x in self.vis.items() if k != 'X'}
            tot = sum(W.values())
            if tot > .02:
                h = min(1, tot)
                for k in ('labios_aprieta', 'boca_abre', 'labios_pico', 'labios_beso'):
                    v[k] = v.get(k, 0) * (1 - .65 * h)
                for k, x in W.items():
                    for c, y in VISEMA[k].items():
                        for cc in ([c] if c in EX.SIN_LADO else [c + '_L', c + '_R']):
                            v[cc] = v.get(cc, 0) + y * x / max(tot, 1)
            ce = min(1, 1.9 * W['M'] / max(tot, 1))                       # m, b, p: los labios se tocan de verdad
            v['boca_abre'] = v.get('boca_abre', 0) * (1 - ce)
            v['labios_aprieta'] = v.get('labios_aprieta', 0) + .25 * ce
            for a, e in self.ace:
                p['cab'] = p['cab'] + [4.5 * e * math.exp(-((t - a) / .11) ** 2), 0, 0]
        if ap['tiembla'] > 0:
            z = ap['tiembla']
            v['labio_inf_baja_L'] = v.get('labio_inf_baja_L', 0) + .10 * z * math.sin(t * 47)
            v['labio_inf_baja_R'] = v.get('labio_inf_baja_R', 0) + .10 * z * math.sin(t * 43 + 1)
            v['boca_abre'] = v.get('boca_abre', 0) + .05 * z * math.sin(t * 39)
            p['cab'] = p['cab'] + [.7 * z * math.sin(t * 41), 0, .5 * z * math.sin(t * 37)]
        for k in self.parpadeos:
            c = 1 - abs(t - k - .07) / .085
            if c > 0:
                for l in 'LR':
                    v['ojo_cierra_' + l] = max(v.get('ojo_cierra_' + l, 0), min(1, c * 1.35))
                    v['ojo_abre_' + l] = v.get('ojo_abre_' + l, 0) * (1 - min(1, c * 1.35))
                    v['ojo_entorna_' + l] = v.get('ojo_entorna_' + l, 0) * (1 - min(1, c * 1.35))
        # mirada: la cabeza llega con retraso, los ojos primero
        dest, wm, cabm = None, 0, 0
        for m in self.miras:
            w = rampa(t, m['t'], m['fin'], m['entra'], m['sale'])
            if w > 0:
                x = self.a_local(self.R.punto(m['a'], t), pos, g)
                dest = x if dest is None else dest * (1 - w) + x * w
                wm, cabm = wm * (1 - w) + w, cabm * (1 - w) + m['cab'] * w
        meta = np.array(ap['cabeza'], float)
        if dest is not None:
            ojo = (self.cu.H['eye.L'] + self.cu.H['eye.R']) / 2 + np.array(p['cad']) * self.e if self.G is None else self.ojo
            d = dest - ojo
            ya, pi = math.degrees(math.atan2(d[0], -d[1])), math.degrees(math.atan2(-d[2], math.hypot(d[0], d[1])))
            # mirando casi en vertical (inclinado sobre lo que mira) la guiñada no está definida y salta de lado a lado:
            # se atenúa con la distancia horizontal
            ya *= float(np.clip(math.hypot(d[0], d[1]) / (.45 * np.linalg.norm(d) + 1e-9), 0, 1)) ** 2
            meta = meta * .6 + np.array([np.clip(pi * cabm, -30, 38), 0, np.clip(ya * cabm, -62, 62) - .5 * self.tor]) * wm
            p['cab'] = p['cab'] * (1 - .6 * wm)
        self.cabe = meta if self.G is None else self.cabe + (meta - self.cabe) * (1 - math.exp(-dt / .10))
        p['cab'] = p['cab'] + self.cabe
        p['cab'][2] = np.clip(p['cab'][2], -72, 72)
        Q, loc, (G, P) = self.cu.resolver(p)
        self.tor = math.degrees(math.atan2(-G['spine01'][0, 1], G['spine01'][1, 1]))
        self.G, self.P = G, P
        self.ojo = (P['eye.L'] + P['eye.R']) / 2
        mo = np.array(ap['mirada'], float)
        if dest is not None:
            d = G['head'].T @ (dest - self.ojo)
            e_ = np.array([np.clip(math.degrees(math.atan2(-d[2], math.hypot(d[0], d[1]))), -18, 22), np.clip(math.degrees(math.atan2(d[0], -d[1])), -27, 27)])
            mo = mo * (1 - wm) + e_ * wm
        else:                                                          # sin orden: pequeños saltos de mirada
            k = int(t / 1.3 + f[0])
            rr = random.Random(k * 7 + len(n))
            mo = mo + [rr.uniform(-2, 3), rr.uniform(-6, 6)]
        self.ojos = mo if not self.ojos.any() else self.ojos + (mo - self.ojos) * (1 - math.exp(-dt / .025))
        for l in 'LR':
            b = 'eye.' + l
            pa = self.cu.padre[b]
            R0 = self.cu.M0[b]
            Q[b] = CU.a_q(R0.T @ G[pa].T @ (G[pa] @ CU.rz(self.ojos[1]) @ CU.rx(self.ojos[0])) @ R0)
            ab = self.ojos[0]                                          # el párpado acompaña a la mirada
            v['ojo_cierra_' + l] = min(1, v.get('ojo_cierra_' + l, 0) + max(0, ab - 3) * .014)
            v['ojo_abre_' + l] = v.get('ojo_abre_' + l, 0) + max(0, -ab - 3) * .012
        self.lugar = (pos, g)
        self.lagrimas = ap['lagrimas']
        return Q, loc, v

    def en_mundo(self, hueso):
        return self.a_mundo(self.P[hueso], *self.lugar)

    def agarre(self, lado, gro):
        """Centro y ejes (dedos, palma, pulgar) de la mano en el mundo."""
        d, G = self.cu.lado[lado], self.G['wrist.' + lado]
        gi = CU.rz(self.lugar[1])
        A = gi @ np.stack([G @ d['F'], G @ d['N'], G @ d['T']], 1)
        c = self.en_mundo('wrist.' + lado) + A[:, 0] * .083 * self.e + A[:, 1] * (.016 + gro / 2)
        return c, A


def _resorte(x, dt, frec=1.6, amort=.32):
    """Sigue a x (N×3) con un resorte amortiguado (el mismo de Base/Scripts/actuacion.py)."""
    w = 2 * math.pi * frec
    h = np.zeros_like(x)
    v = np.zeros(x.shape[1])
    h[0] = x[0]
    for i in range(1, len(x)):
        q = h[i - 1].copy()
        for _ in range(4):
            a = -w * w * (q - x[i]) - 2 * amort * w * v
            v = v + a * dt / 4
            q = q + v * dt / 4
        h[i] = q
    return h


def caja_min(o):
    import agarres as AG
    return AG.caja(o)[0]


class Reparto:
    def __init__(self, escena, fps=FPS):
        self.s, self.P = escena, {}
        escena.render.fps = fps

    def entra(self, nombre, pos=(0, 0), giro=0, reposo='IDLE'):
        self.P[nombre] = Personaje(self, nombre, pos, giro, reposo)
        return self.P[nombre]

    def punto(self, a, t):
        """Punto del mundo: (x, y, z), función de t, objeto, personaje (sus ojos) o (personaje, hueso)."""
        if isinstance(a, Personaje):
            if a.G is not None:
                return a.a_mundo(a.ojo, *a.lugar)
            p, g = a.donde(t)
            return np.array([p[0], p[1], a.cu.H['eye.L'][2]])
        if isinstance(a, bpy.types.Object):
            for q in self.P.values():                                  # si alguien lo lleva en la mano
                for c in q.cosas:
                    if c['o'] == a and c['K']:
                        return np.array(c['K'][-1][1])
            return np.array(a.matrix_world.translation)
        if callable(a):
            return np.array(a(t), float)
        if isinstance(a[0], Personaje):
            return a[0].en_mundo(a[1])
        return np.array(a, float)

    def _sostener(self):
        """Una acción de sostener (HOLD_…) que acaba ANTES de dejar el objeto deja caer el brazo y lo vuelve a subir
        para dejarlo (el objeto se balancea de golpe). Se alarga hasta que la mano de `dejar` toma el relevo."""
        av = []
        for p in self.P.values():
            for c in p.cosas:
                if c['fin'] is None or c.get('dejar') is None:
                    continue
                relevo = c['fin'] - c.get('_alc', .6) * .2              # la mano de `dejar` ya manda del todo
                for k in p.clips:
                    if 'HOLD' not in k['ac'].id:
                        continue
                    lados = {'todo': 'LR', 'arriba': 'LR', 'brazos': 'LR', 'R': 'R', 'L': 'L'}.get(k['capa'], '')
                    if not set(c['l']) & set(lados):
                        continue
                    if c['t'] - .5 <= k['fin'] < relevo:
                        av.append(f"{p.n}: {k['ac'].id} acababa en t={k['fin']:.2f} con {c['o'].name} aún en la mano; se alarga hasta t={relevo:.2f}")
                        k['fin'] = relevo
        return av

    def hornear(self, f0, f1, aviso=False, afinar=2):
        """Escribe toda la actuación como fotogramas clave normales en la escena. Con `coger`, hasta `afinar` pasadas:
        tras cada una mide dónde quedó de verdad el centro del agarre al cogerlo y corrige la meta de la muñeca."""
        alargadas = self._sostener()
        for pasada in range(max(1, afinar)):
            self.avisos = list(alargadas)
            self._pasada(f0, f1, aviso)
            peor = 0
            for p in self.P.values():
                for c in p.cosas:
                    if 'afinar' not in c or not c['K']:
                        continue
                    fs, meta = c['afinar']
                    fr, o, M = c['K'][0]
                    gc = o + M @ (c['punto'] * np.array(c['o'].scale))     # centro real del agarre ese fotograma
                    err = gc - meta
                    peor = max(peor, float(np.linalg.norm(err)))
                    for f in fs:
                        f.corr += err
            if peor < .01 or pasada == afinar - 1:
                break
            print(f'AFINAR pasada {pasada + 1}: error de agarre {peor * 100:.1f} cm, se corrige', flush=True)
            for p in self.P.values():
                for c in p.cosas:
                    c['K'], c['v'] = [], None
            for o, M in getattr(self, '_libres', {}).items():
                if o.animation_data:
                    o.animation_data.action = None
                o.matrix_world = M

    def _pasada(self, f0, f1, aviso=False):
        dt = 1 / self.s.render.fps
        G = list(self.P.values())
        D = {p: dict(Q={}, res=[], loc=[], ob=[], v=[], lag=[], cab=[], J=[]) for p in G}
        for p in G:
            p.prepara((f0 - 1) * dt, f1 * dt)
        for k in range(-8, 0):                                         # unas pasadas previas para asentar pies y mirada
            for p in G:
                p.evalua((f0 - 1) * dt, dt)
        for fr in range(f0, f1 + 1):
            t = (fr - 1) * dt
            for p in G:
                Q, loc, v = p.evalua(t, dt)
                d = D[p]
                for b, q in Q.items():
                    d['Q'].setdefault(b, []).append(q)
                d['loc'].append(loc)
                d['res'].append([p.respira])
                d['ob'].append((*p.lugar[0], 0, math.radians(p.lugar[1])))
                d['v'].append(v)
                d['lag'].append(p.lagrimas)
                d['cab'].append((p.G['head'], p.P['head']))
                d['J'].append({b: p.en_mundo(b) for b in auditar.HUESOS})
            for p in G:
                self._cosas(p, fr, t, dt)
        for p in G:
            d = D[p]
            a = asigna(p.rig, f'{p.n} · escena')
            for b, q in d['Q'].items():
                p.rig.pose.bones[b].rotation_mode = 'QUATERNION'
                curvas(p.rig, a, f'pose.bones["{b}"].rotation_quaternion', continuos(np.array(q)), f0, grupo=b)
            curvas(p.rig, a, 'pose.bones["root"].location', d['loc'], f0, grupo='root')
            ob = np.array(d['ob'])
            curvas(p.rig, a, 'location', ob[:, :3], f0)
            p.rig.rotation_mode = 'XYZ'
            r = np.zeros((len(ob), 3))
            r[:, 2] = np.unwrap(ob[:, 3])
            curvas(p.rig, a, 'rotation_euler', r, f0)
            p.rig.driver_remove('["respira"]')
            curvas(p.rig, a, '["respira"]', d['res'], f0)
            a = asigna(p.llaves, f'{p.n} · cara')
            for k in p.llaves.key_blocks:
                if k.name in (p.llaves.reference_key.name, 'respira'):
                    continue
                k.slider_min, k.slider_max = -1, 1.5
                curvas(p.llaves, a, f'key_blocks["{k.name}"].value', [[v.get(k.name, 0)] for v in d['v']], f0)
            if max(d['lag']) > .05:
                self._lagrimas(p, d, f0, dt)
            self._pelo(p, d, f0, dt)
        self._objetos(G, f0, f1, dt)
        self.s.frame_start, self.s.frame_end = f0, f1
        self.datos = D

    # ------------------------------------------------------------ inercia del pelo
    def _pelo(self, p, d, f0, dt):
        """Inercia del pelo de ESTA escena (resorte sobre el giro de la cabeza y del cuerpo), en el modificador
        «Inercia del pelo r05». Sustituye la acción vieja que traía el maestro (150 fotogramas de otra escena)."""
        from mathutils import Matrix, Quaternion
        GR = 'Inercia del pelo r05'
        pelos = [o for o in p.col.objects if o.type == 'CURVES' and GR in o.modifiers]
        if not pelos:
            return
        V = []
        for (G, _), ob in zip(d['cab'], d['ob']):
            q = Quaternion(Matrix((CU.rz(math.degrees(ob[3])) @ G).tolist()).to_quaternion())
            if q.w < 0:
                q.negate()
            a, an = q.to_axis_angle()
            V.append(np.array(a) * an)
        V = np.array(V)
        lag = _resorte(V, dt, 1.5, .3) - V
        grav = V.copy()
        grav[:, 2] = 0
        giro = lag * 2.5 - grav * .3
        yaw = np.array([ob[3] for ob in d['ob']])
        giro = np.array([CU.rz(-math.degrees(y)) @ g for y, g in zip(yaw, giro)])          # a espacio del esqueleto
        mag = np.linalg.norm(giro, axis=1, keepdims=True)
        tope = math.radians(6)
        giro = giro * (tope * np.tanh(mag / tope) / np.maximum(mag, 1e-9))
        rig = p.rig
        for o in pelos:
            m = o.modifiers[GR]
            ids = {i.name: i.identifier for i in m.node_group.interface.items_tree if getattr(i, 'in_out', '') == 'INPUT'}
            try:
                piv = [m[ids['Pivote']][k] for k in range(3)]
            except TypeError:                                   # Blender 5: las entradas no se leen como propiedades
                piv = [0., 0., 0.]
            if o.animation_data and o.animation_data.action:                          # pivote de la acción del maestro
                for l_ in o.animation_data.action.layers:
                    for st in l_.strips:
                        for cb in st.channelbags:
                            for fc in cb.fcurves:
                                if ids['Pivote'] in fc.data_path:
                                    piv[fc.array_index] = fc.keyframe_points[0].co[1]
            Pb = np.array(rig.data.bones['head'].matrix_local)[:3, :3]
            # de espacio del esqueleto al del pelo (colgado de la cabeza: relación fija)
            A = np.array(o.matrix_parent_inverse)[:3, :3] if o.parent_type == 'BONE' else np.eye(3)
            A = A @ np.linalg.inv(Pb) if o.parent_type == 'BONE' else np.array(o.matrix_world.inverted() @ rig.matrix_world)[:3, :3]
            gv = giro @ A.T
            a = asigna(o, f'Inercia · {o.name} · escena')
            curvas(o, a, f'modifiers["{GR}"]["{ids["Pivote"]}"]', np.tile(piv, (len(gv), 1)), f0, grupo='Inercia')
            curvas(o, a, f'modifiers["{GR}"]["{ids["Giro"]}"]', gv, f0, grupo='Inercia')

    # ------------------------------------------------------------ objetos en la mano
    def _cosas(self, p, fr, t, dt):
        for c in p.cosas:
            if t < c['t'] - 1e-6:
                continue
            if c['fin'] is None or t <= c['fin']:
                if c['l'] == 'LR':
                    (a, A), (b, B) = p.agarre('L', 0), p.agarre('R', 0)
                    x = CU.nor(a - b)
                    z = CU.nor(A[:, 2] + B[:, 2] + np.array([0, 0, .6]))
                    z = CU.nor(z - x * (z @ x))
                    M = np.stack([x, np.cross(z, x), z], 1)
                    o = (a + b) / 2 + M @ c['pos']
                else:
                    o, A = p.agarre(c['l'], c['gro'])
                    s = 1 if c['l'] == 'L' else -1
                    M = np.stack([A[:, 0], A[:, 1] * s, np.cross(A[:, 0], A[:, 1] * s)], 1)
                    if M[:, 2] @ A[:, 2] < 0:
                        M[:, 1:] *= -1
                    o = o + A @ c['pos']
                M = M @ c['R']
                o = o - M @ (c['punto'] * np.array(c['o'].scale))          # el punto de agarre, no el origen, en la mano
                c['K'].append((fr, o, M))

    def _objetos(self, G, f0, f1, dt):
        """Una sola línea de tiempo por objeto, con una clave en CADA fotograma de la escena (sin extrapolar):
        apoyado (su sitio o su animación previa) → cogido (pasa suave de donde estaba a la mano en `mezcla` s)
        → en la mano → soltado (se queda en `dejar`, cae hasta `caer`, o se queda donde se soltó, con aviso).
        Dos agarres del mismo objeto que se solapan: manda el último que empezó (cambio de manos, con mezcla)."""
        from mathutils import Matrix, Quaternion
        self.avisos = getattr(self, 'avisos', [])
        porobj = {}
        for p in G:
            for c in p.cosas:
                porobj.setdefault(c['o'], []).append(c)
        s = self.s
        bpy.context.view_layer.update()
        for o, C in porobj.items():
            C.sort(key=lambda c: c['t'])
            for a, b in zip(C, C[1:]):
                if a['fin'] is None or a['fin'] > b['t'] + 1e-6:
                    self.avisos.append(f"{o.name}: {a['quien'].n} aún lo sujeta cuando {b['quien'].n} lo coge (t={b['t']:.2f}); pasa a {b['quien'].n}")
            # pose libre de partida: la que tenga en f0 (con su animación previa, si la hay)
            ad = o.animation_data
            self._libres = getattr(self, '_libres', {})
            if o not in self._libres:                       # pose y animación de antes de la primera pasada
                self._libres[o] = o.matrix_world.copy()
                self._previas = getattr(self, '_previas', {})
                self._previas[o] = ad.action if ad and ad.action else None
            elif self._previas.get(o) is not None:
                ad.action = self._previas[o]
            previa = bool(ad and ad.action)
            libre = {}
            if previa:
                for fr in range(f0, f1 + 1):
                    s.frame_set(fr)
                    libre[fr] = np.array(o.matrix_world)
                ad.action = None
            else:
                libre = None
            W0 = np.array(o.matrix_world) if not previa else libre[f0]
            esc = np.array(o.matrix_world.to_scale())
            cur_p, cur_R = W0[:3, 3].copy(), W0[:3, :3] / esc
            vel, Ks, fuera = None, [], {}
            K = {c_i: {k[0]: k for k in c['K']} for c_i, c in enumerate(C)}
            suelto = None                                   # (modo, datos) tras soltar
            for fr in range(f0, f1 + 1):
                activos = [i for i, c in enumerate(C) if fr in K[i]]
                if activos:
                    i = activos[-1]
                    c = C[i]
                    _, hp, hR = K[i][fr]
                    pt = c['punto'] * esc
                    if c.get('_rel') is None:
                        # captura dónde estaba el objeto respecto a la mano: de ahí parte la mezcla
                        gc = hp + hR @ pt
                        dp = hR.T @ ((cur_p + cur_R @ pt) - gc)
                        rR = hR.T @ cur_R
                        c['_rel'] = (dp, rR, fr)
                        gap = float(np.linalg.norm(dp))
                        gir = math.degrees(math.acos(np.clip((np.trace(rR) - 1) / 2, -1, 1)))
                        if gap > .03 or (gir > 25 and not c.get('conserva')):
                            self.avisos.append(f"{o.name}: al cogerlo (f{fr}) la mano de {c['quien'].n} está a {gap * 100:.0f} cm del punto de agarre"
                                               + ('' if c.get('conserva') else f" y el objeto tiene que girar {gir:.0f}°"))
                    dp, rR, fc = c['_rel']
                    k = min(1, (fr - fc) / max(1, c['mezcla'] / dt))
                    k = k * k * (3 - 2 * k)
                    if c.get('conserva'):
                        relR = rR                                # se coge tal como está: conserva su giro respecto a la mano
                    else:
                        q0 = Quaternion(Matrix(rR.tolist()).to_quaternion())
                        relR = np.array(q0.slerp(Quaternion(), k).to_matrix())
                    cur_R = hR @ relR
                    if c.get('vertical'):
                        # copa o vaso: la muñeca lo mantiene derecho (solo sigue el rumbo de la mano)
                        # rumbo de la mano en el plano: con el eje casi vertical la proyección no sirve (gira de golpe):
                        # se usa el eje más horizontal, se conserva el rumbo anterior si ninguno vale y se limita el giro
                        px, py = cur_R[:2, 0], cur_R[:2, 1]
                        if np.linalg.norm(px) >= np.linalg.norm(py):
                            ru, fiable = math.atan2(px[1], px[0]), np.linalg.norm(px)
                        else:
                            ru, fiable = math.atan2(py[1], py[0]) - math.pi / 2, np.linalg.norm(py)
                        prev_ru = c.get('_rumbo')
                        if prev_ru is not None:
                            if fiable < .35:
                                ru = prev_ru
                            d_ = (ru - prev_ru + math.pi) % (2 * math.pi) - math.pi
                            ru = prev_ru + max(-math.radians(12), min(math.radians(12), d_))
                        c['_rumbo'] = ru
                        x_ = np.array([math.cos(ru), math.sin(ru), 0.])
                        recto = np.stack([x_, np.cross([0, 0, 1.], x_), [0, 0, 1.]], 1)
                        cur_R = np.array(Quaternion(Matrix(cur_R.tolist()).to_quaternion()).slerp(Quaternion(Matrix(recto.tolist()).to_quaternion()), k).to_matrix())
                    gp = hp + hR @ pt + hR @ (dp * (1 - k))      # el punto de agarre llega a la mano
                    cur_p = gp - cur_R @ pt
                    prev = Ks[-1][1] if Ks else cur_p
                    vel = (cur_p - prev) / dt
                    suelto = ('mano', c)
                else:
                    if suelto and suelto[0] == 'mano':
                        c = suelto[1]
                        if c['dejar'] is not None:
                            if c.get('R_dejar') is not None:
                                # tumbado (herramienta): vuelve al giro con que estaba; apoya su punto más bajo
                                import agarres as AG
                                lo_, hi_ = AG.caja(o)
                                esq = np.array([[x, y, z] for x in (lo_[0], hi_[0]) for y in (lo_[1], hi_[1]) for z in (lo_[2], hi_[2])]) * esc
                                bz = (esq @ c['R_dejar'].T)[:, 2].min()
                                suelto = ('dejar', (cur_p.copy(), cur_R.copy(), c['dejar'] - np.array([0, 0, bz]), fr, c['R_dejar']))
                            else:
                                lo = np.array(caja_min(o))
                                # el punto más bajo de la base apoya en `dejar`
                                base = cur_R @ (lo * esc)
                                suelto = ('dejar', (cur_p.copy(), cur_R.copy(), c['dejar'] - np.array([0, 0, base[2]]), fr, None))
                        elif c['caer'] is not None:
                            suelto = ('caer', c['caer'])
                        else:
                            suelto = ('quieto', None)
                            if previa is False:
                                self.avisos.append(f"{o.name}: {c['quien'].n} lo suelta en el aire en f{fr} sin `dejar` ni `caer`: se queda flotando")
                    if suelto is None:
                        if previa:
                            cur_p, cur_R = libre[fr][:3, 3].copy(), libre[fr][:3, :3] / esc
                    elif suelto[0] == 'dejar':
                        p0, R0, dest, fs, Rd = suelto[1]
                        q = Quaternion(Matrix(R0.tolist()).to_quaternion())
                        if Rd is None:
                            # se endereza: el eje Z del objeto vuelve a vertical al apoyarlo
                            recto = Quaternion((0, 0, 1), math.atan2(R0[1, 0], R0[0, 0]))
                        else:
                            recto = Matrix(Rd.tolist()).to_quaternion()
                        ang = math.degrees(q.rotation_difference(recto).angle)      # cuánto tiene que girar
                        k = min(1, (fr - fs) / (max(.12, ang / 220) / dt))
                        k = k * k * (3 - 2 * k)
                        cur_p = p0 + (dest - p0) * k
                        cur_R = np.array(q.slerp(recto, k).to_matrix())
                    elif suelto[0] == 'caer' and vel is not None:
                        vel = vel - np.array([0, 0, 9.8 * dt])
                        cur_p = cur_p + vel * dt
                        cur_R = CU.eje(np.array([1., .4, 0]), 260 * dt) @ cur_R
                        if cur_p[2] <= suelto[1]:
                            cur_p[2] = suelto[1]
                            vel = vel * [.35, .35, -.32]
                            if abs(vel[2]) < .5:
                                vel = None
                Ks.append((fr, cur_p.copy(), cur_R.copy()))
            for c in C:
                c.pop('_rel', None)
                c.pop('_rumbo', None)
            self._escribe(o, Ks, esc)
        for a in self.avisos:
            print('AVISO objetos:', a, flush=True)

    def _escribe(self, o, K, esc=None):
        if not K:
            return
        K.sort(key=lambda k: k[0])
        assert all(b[0] == a[0] + 1 for a, b in zip(K, K[1:])), f'{o.name}: fotogramas de objeto no consecutivos'
        if o.parent:                                   # las claves van en espacio del padre
            Pi = np.linalg.inv(np.array(o.parent.matrix_world @ o.matrix_parent_inverse))
            K = [(f, Pi[:3, :3] @ p + Pi[:3, 3], Pi[:3, :3] @ R) for f, p, R in K]
        o.rotation_mode = 'QUATERNION'
        if esc is not None:
            o.scale = [float(x) for x in esc]
        a = o.animation_data.action if o.animation_data and o.animation_data.action else asigna(o, o.name)
        curvas(o, a, 'location', [k[1] for k in K], K[0][0])
        curvas(o, a, 'rotation_quaternion', continuos(np.array([CU.a_q(k[2]) for k in K])), K[0][0])

    # ------------------------------------------------------------ lágrimas
    def _lagrimas(self, p, d, f0, dt):
        me = p.malla.data
        V = [v.co for v in me.shape_keys.reference_key.data]
        H = p.cu.H
        T = BVHTree.FromPolygons(V, [tuple(q.vertices) for q in me.polygons if any(V[i].z > H['head'][2] - .03 for i in q.vertices)])
        m = bpy.data.materials.get('lágrima') or bpy.data.materials.new('lágrima')
        m.use_nodes = True
        b = next(x for x in m.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
        b.inputs['Base Color'].default_value = (.86, .95, 1, 1)
        b.inputs['Roughness'].default_value = .04
        b.inputs['Transmission Weight'].default_value = 1
        b.inputs['IOR'].default_value = 1.33
        for l, s in (('L', 1), ('R', -1)):
            e = H['eye.' + l]
            cam = []
            for i in range(26):
                u = i / 25
                r = T.ray_cast(Vector((e[0] + s * (.002 + .008 * math.sin(u * 2.4)), e[1] - .25, e[2] - .016 * p.e - u * .075 * p.e)), Vector((0, 1, 0)), .5)
                if r[0] is not None:
                    cam.append((np.array(r[0]), np.array(r[1])))
            if len(cam) < 5:
                continue
            for j in range(4):
                import bmesh
                bm = bmesh.new()
                bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=.0024 * p.e)
                for v in bm.verts:
                    v.co.z *= 2.6 if v.co.z > 0 else 1.1
                me2 = bpy.data.meshes.new('lágrima')
                bm.to_mesh(me2)
                bm.free()
                me2.materials.append(m)
                me2.polygons.foreach_set('use_smooth', [True] * len(me2.polygons))
                o = bpy.data.objects.new(f'{p.n} · lágrima {l}{j}', me2)
                p.col.objects.link(o)
                o.parent = p.rig
                L, S_ = [], []
                for k, w in enumerate(d['lag']):
                    u = ((k * dt) / 2.1 + j / 4 + (.13 if s > 0 else 0)) % 1
                    x = u ** 1.6 * (len(cam) - 1)
                    i = min(int(x), len(cam) - 2)
                    q = cam[i][0] * (1 - x + i) + cam[i + 1][0] * (x - i)
                    q = q + cam[i][1] * .0008
                    Gh, Ph = d['cab'][k]
                    L.append(Ph + Gh @ (q - H['head']))
                    S_.append([max(1e-4, min(1, w * 1.3) * min(1, u * 8) * min(1, (1 - u) * 6))] * 3)
                a = asigna(o, o.name)
                curvas(o, a, 'location', L, f0)
                curvas(o, a, 'scale', S_, f0)
