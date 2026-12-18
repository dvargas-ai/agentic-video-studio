"""Motor de acciones de Josué, Danilo y Zule: curvas, manera de moverse de cada quien, caminatas y reposos.

Cada acción es una función del tiempo que devuelve una pose (ver cuerpo.py). Sirve igual para los tres: el tamaño lo pone el
esqueleto y la manera de moverse la pone ESTILO. Los identificadores son PERSONAJE_ACCIÓN (DANILO_REACTION_SHOCK).
Las acciones por poses clave están en biblioteca.py.
"""
import math

import numpy as np

from cuerpo import BASE, MANOS

PI2 = 2 * math.pi
sua = lambda x: (lambda u: u * u * (3 - 2 * u))(min(1, max(0, x)))


# ---------------------------------------------------------------- curvas
def curva(claves):
    """[(t, valor)] → función suave que no se pasa de las claves (como el Bézier automático de Blender)."""
    T = np.array([c[0] for c in claves], float)
    V = np.array([c[1] for c in claves], float)
    if len(T) == 1:
        return lambda t: V[0]
    h = np.diff(T)
    d = np.diff(V, axis=0) / h[:, None]
    m = np.zeros_like(V)
    for i in range(1, len(T) - 1):
        a, b = d[i - 1], d[i]
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        k = a * b > 0
        m[i][k] = (w1 + w2) / (w1 / a[k] + w2 / b[k])

    def f(t):
        if t <= T[0]:
            return V[0]
        if t >= T[-1]:
            return V[-1]
        i = int(np.searchsorted(T, t, 'right')) - 1
        u = (t - T[i]) / h[i]
        return ((1 + 2 * u) * (1 - u) ** 2 * V[i] + u * (1 - u) ** 2 * h[i] * m[i]
                + u * u * (3 - 2 * u) * V[i + 1] + u * u * (u - 1) * h[i] * m[i + 1])
    return f


# ---------------------------------------------------------------- manera de moverse de cada quien
ESTILO = {
    # energia: amplitud de los gestos · muneca: quiebre delicado · cadera: contrapeso en reposo
    # abre_brazo: grados que se separa el brazo del cuerpo cuando cuelga junto a la cadera (Zule tiene la cadera
    #             ancha: sin esto, al correr o al sentarse la mano se hunde en la cadera y el muslo)
    'JOSUE': dict(energia=1.12, muneca=22, cadera=1.0, abre_brazo=0),
    'DANILO': dict(energia=1.0, muneca=8, cadera=.7, abre_brazo=0),
    'ZULE': dict(energia=.86, muneca=6, cadera=.8, abre_brazo=10),
}
ACCIONES = {}


class Accion:
    def __init__(self, id, nombre, tipo, dur, f, bucle=False, marcos=('pecho', 'pecho'), cara=None, vel=0, quien=None, nota='', raiz=None, pies=True):
        self.id, self.nombre, self.tipo, self.dur, self.f, self.bucle = id, nombre, tipo, dur, f, bucle
        self.marcos, self.cara, self.vel, self.quien, self.nota, self.raiz, self.pies = marcos, cara, vel, quien, nota, raiz, pies
        ACCIONES[id] = self

    def pose(self, t, quien):
        t = t % self.dur if self.bucle else min(max(t, 0), self.dur)
        p = self.f(t, ESTILO[quien], quien)
        ab = ESTILO[quien].get('abre_brazo', 0)
        if ab:                     # brazo que cuelga junto a la cadera: se separa lo que pide la anatomía de cada quien
            for l in 'LR':
                v = np.array(p.get('bra.' + l, BASE['bra.' + l]), float)
                cuelga = float(np.clip(1 - max(v[0], 0) / 70, 0, 1)) * (1 + .6 * float(np.clip(-v[0] / 30, 0, 1)))   # detrás: junto a la nalga
                v[1] += ab * cuelga * float(np.clip(1 - (v[1] - 20) / 40, 0, 1))
                p['bra.' + l] = v
        return p


def valor(k, v):
    if v is None:
        return BASE[k]
    if isinstance(v, str):
        return MANOS[v]
    b = BASE[k].copy()
    v = np.atleast_1d(np.array(v, float))
    b[:len(v)] = v
    return b


ESPEJO = {'ik': (1, -1, 1, 1), 'ori': (-1, 1, 1, -1, 1, 1), 'polo': (-1, 1, 1), 'pie': (-1, 1, 1, 1, -1)}


def fija(**kw):
    """Valores constantes de una pose, con nombres de mano permitidos."""
    return {k: valor(k, v) for k, v in kw.items()}


def A(id, nombre, tipo, dur, claves, bucle=False, marcos=('pecho', 'pecho'), cara=None, nota='', raiz=None, quien=None, pies=True):
    """Acción por poses clave. Canal sin lado («bra») = los dos lados en espejo; None = pose base."""
    C = {}
    for k, L in claves.items():
        if not isinstance(L, list):
            L = [(0, L)]
        for kk in ([k] if k in BASE else [k + '.L', k + '.R']):
            L2 = []
            for t, v in L:
                x = valor(kk, v)
                if v is not None and k not in BASE and kk.endswith('.R') and k in ESPEJO:
                    x = valor(k + '.L', v) * ESPEJO[k]
                L2.append((t, x))
            C[kk] = curva(L2)

    def f(t, es, quien):
        p = {}
        for k, c in C.items():
            v = np.array(c(t), float)
            if k in ('tor', 'cab', 'hom.L', 'hom.R') or k.startswith('bra'):
                v = BASE[k] + (v - BASE[k]) * ((es['energia'] - 1) * .5 + 1)
            if k.startswith('bra'):
                v[5] -= es['muneca'] * min(1, abs(v[0] - BASE[k][0]) / 60) * (1 if abs(v[5]) < 5 else .3)
            p[k] = v
        return p
    return Accion(id, nombre, tipo, dur, f, bucle, marcos, cara, 0, quien, nota, curva(raiz) if raiz else None, pies)


# ---------------------------------------------------------------- caminar y correr
def paso(id, nombre, quien=None, T=1.06, zan=.62, duty=.6, ancho=.075, vaiven=.02, ladeo=5, giro=7, bote=.016, baja=.012, alto=.07, talon=20, punta=38, puntillas=0,
         pecho=0, contra=.9, hombro=6, hombros_alt=2, cabeza=(0, 0, 0), cab_lado=0, cab_giro=0, brazo=26, codo=(18, 14), abre=10, rot=8, pron=14, muneca=0, mano=('REPOSO', 'REPOSO'),
         patada=0, pies_giro=6, atras=False, fijo=None, marcos=('pecho', 'pecho'), extra=None, cara=None, nota=''):
    """Ciclo de dos pasos en el sitio. El pie apoyado retrocede a velocidad constante (vel), así que al avanzar a esa velocidad no patina."""
    v = zan / (duty * T)

    def f(t, es, q):
        ph = t / T
        if atras:
            ph = -ph
        ph %= 1
        c = lambda a, n=1: math.cos(PI2 * n * (ph - a))
        p = {}
        ap = duty / 2
        for l, s, o in (('L', 1, 0), ('R', -1, .5)):
            u = (ph + o) % 1
            if u < duty:
                k = u / duty
                y, z = -zan / 2 + zan * k, 0
                pit = -talon * (1 - sua(k / .16)) + punta * sua((k - .62) / .38) ** 1.3
            else:
                k = (u - duty) / (1 - duty)
                m = zan * (1 - duty) / duty
                y = (2 * k ** 3 - 3 * k * k + 1) * zan / 2 + (k ** 3 - 2 * k * k + k) * m - (3 * k * k - 2 * k ** 3) * zan / 2 + (k ** 3 - k * k) * m
                z = alto * math.sin(math.pi * k) ** 1.2 + patada * math.sin(math.pi * min(1, k * 1.25)) ** 2
                pit = punta * (1 - sua(k / .6)) - talon * sua((k - .5) / .5)
            if puntillas:
                pit = max(pit, puntillas)
            p['pie.' + l] = np.array([s * ancho, y, z, pit, s * pies_giro])
            w = c(ap + (0 if s > 0 else .5))                          # 1 cuando este pie sostiene el peso
            fase = c(0) * s                                         # 1 cuando este pie está delante
            p['bra.' + l] = np.array([4 - brazo * fase, abre + abs(fase) * 1.5, rot, codo[0] + codo[1] * max(0, -fase), pron, muneca, 0.])
            p['hom.' + l] = np.array([hombros_alt * w, -hombro * .35 * fase])
            p['man.' + l] = MANOS[mano[0 if s > 0 else 1]]
        p['cad'] = np.array([vaiven * c(ap), 0, -baja + puntillas * .0016 - bote * c(.04, 2)])
        p['cadr'] = np.array([pecho * .25, -ladeo * c(ap), -giro * c(0)])
        p['tor'] = np.array([pecho * .75, ladeo * contra * c(ap), giro * 1.05 * c(0) + hombro * c(0)])
        p['cab'] = np.array([cabeza[0] + 1.2 * c(.12, 2), cabeza[1] + cab_lado * c(ap + .08), cabeza[2] + cab_giro * c(.1)])
        if fijo:
            p.update(fija(**fijo))
        if extra:
            extra(p, ph, c)
        return p
    return Accion(id, nombre, 'locomoción', T, f, True, marcos, cara, -v if atras else v, quien, nota)


CADERA_R = {'ik.R': (1, -.215, -.012, .075), 'ori.R': (.55, -.75, -.35, .8, .5, -.2), 'polo.R': (-1, .35, -.1), 'man.R': 'CADERA'}
CADERA_L = {'ik.L': (1, .215, -.012, .075), 'ori.L': (-.55, -.75, -.35, -.8, .5, -.2), 'polo.L': (1, .35, -.1), 'man.L': 'CADERA'}
ANCHA = lambda d: {k: (v[0], v[1] + .045 * (1 if v[1] > 0 else -1), v[2] - .015, v[3]) if k[:2] == 'ik' else v for k, v in d.items()}   # por fuera de una camiseta suelta


def _josue(p, ph, c):
    # antebrazos en alto y muñecas quebradas, que aletean a destiempo de la cadera
    for l, s in (('L', 1), ('R', -1)):
        fase = c(.04) * s
        p['bra.' + l] = np.array([16 - 17 * fase, 24 + 5 * fase, -34 - 8 * fase, 98 + 12 * fase, 55, -38 + 26 * c(.2) * s, 10 * fase])
        p['hom.' + l] = np.array([5 * c(.36 if s > 0 else .86), -3 * fase])


def _danilo(p, ph, c):
    # una mano en la cintura y la otra saludando a su público, con los hombros a contratiempo
    p['bra.L'] = np.array([34 + 7 * c(0, 2), 40, -38 + 22 * c(.1), 108 + 8 * c(.1, 2), 70, -14 + 24 * c(.05, 2), 14 * c(.1)])
    for l, s in (('L', 1), ('R', -1)):
        p['hom.' + l] = np.array([7 * c(0, 2) * s + 3, 6 * c(.25, 2) * s])


def _panico(p, ph, c):
    for l, s in (('L', 1), ('R', -1)):
        f = c(0) * s
        p['bra.' + l] = np.array([128 + 22 * f, 34 + 14 * c(.15, 2), -10 * s * f, 46 + 30 * c(.1, 2) * s, 20, -20 * f, 18 * c(.2, 2)])
        p['hom.' + l] = np.array([10., 0])


paso('WALK', 'caminata', T=1.08, zan=.62)
paso('WALK_SLOW', 'caminata lenta', T=1.36, zan=.48, brazo=15, bote=.011, giro=5, talon=15)
paso('WALK_FAST', 'caminata rápida', T=.84, zan=.72, brazo=36, codo=(38, 26), bote=.02, pecho=5, giro=10, abre=12)
paso('WALK_BACK', 'caminar hacia atrás', T=1.2, zan=.42, atras=True, brazo=12, pecho=-2, talon=10, punta=28)
paso('RUN', 'carrera', T=.68, zan=.62, duty=.34, bote=-.032, baja=.045, alto=.11, patada=.16, talon=8, punta=48, pecho=13, brazo=48, codo=(88, 12), abre=14, rot=16, giro=10, ladeo=4,
     mano=('PUNO', 'PUNO'), cabeza=(2, 0, 0), ancho=.06)
paso('RUN_PANIC', 'carrera desesperada', T=.54, zan=.5, duty=.34, bote=-.036, baja=.05, alto=.14, patada=.24, talon=5, punta=48, pecho=-7, ladeo=7, giro=13, extra=_panico,
     mano=('ABIERTA', 'ABIERTA'), cabeza=(-12, 0, 0), cab_lado=7, cara={'PANIC': 1}, ancho=.07)
paso('WALK_COMEDIC_J', 'caminata exagerada y teatral', quien='JOSUE', T=1.10, zan=.70, duty=.62, ancho=.024, vaiven=.046, ladeo=13, giro=17, bote=.022, baja=.03, alto=.09, talon=8, punta=46,
     pecho=-7, contra=1.15, hombro=10, extra=_josue, mano=('DELICADA', 'DELICADA'), cabeza=(-7, 0, 0), cab_lado=-7, cab_giro=9, pies_giro=3, cara={'SMUG': .6},
     nota='pasarela: un pie delante del otro, cadera muy marcada y muñecas quebradas')
paso('WALK_COMEDIC_D', 'caminata exagerada y saltarina', quien='DANILO', T=.80, zan=.40, duty=.58, ancho=.035, vaiven=.03, ladeo=10, giro=22, bote=.028, baja=.02, alto=.10, talon=0, punta=42,
     puntillas=17, pecho=-10, contra=1.0, hombro=-14, extra=_danilo, fijo=ANCHA(CADERA_R), marcos=('pecho', 'cadera'), mano=('ABIERTA', 'CADERA'), cabeza=(-4, 0, 0), cab_lado=10, cab_giro=-7, pies_giro=-3,
     cara={'SMILE_BIG': .6}, nota='de puntillas, pasos cortos y rápidos, mano en la cintura y la otra saludando')
paso('WALK_RELAXED', 'caminata relajada', quien='ZULE', T=1.14, zan=.60, ancho=.045, vaiven=.024, ladeo=6.5, giro=8, bote=.014, brazo=20, abre=12, hombro=5, cabeza=(-1, 0, 0), cab_lado=-1.5, pies_giro=4,
     cara={'SMILE': .3})


# ---------------------------------------------------------------- reposo
def _reposo(t, es, q):
    r, w, k = math.sin(PI2 * t / 4), math.sin(PI2 * t / 8), es['cadera']
    p = {'cad': np.array([.022 * k + .006 * w, .0, -.006 - .002 * r]), 'cadr': np.array([0, -4.5 * k - w, 4 * k]), 'tor': np.array([-1.5 - .8 * r, 4.5 * k + w, -3 * k + w]),
         'cab': np.array([.6 * r, -2 * k + w, -2 * k + 2 * w]), 'hom.L': np.array([1.2 * r, 0]), 'hom.R': np.array([1.2 * r, 0]),
         'pie.R': np.array([-.135, -.05 * k, 0, 0, -16]), 'pie.L': np.array([.10, .02, 0, 0, 8])}
    if q == 'JOSUE':                                                  # una mano en la cadera y la otra muñeca quebrada
        p.update(fija(**ANCHA(CADERA_L)))
        p['bra.R'] = np.array([8, 16, 4, 108 + 2 * r, 62, 48 + 5 * w, 0])
        p['man.R'] = MANOS['DELICADA']
    elif q == 'DANILO':
        p['bra.L'] = np.array([4, 12, 14, 22 + r, 20, 4, 0])
        p['bra.R'] = np.array([2, 13, 10, 18 + r, 16, 4, 0])
    else:
        p['bra.L'] = np.array([0, 12, 10, 14 + r, 10, 2, 0])
        p.update(fija(**ANCHA(CADERA_R)))
    return p


def _quieto(t, es, q):
    r = math.sin(PI2 * t / 4)
    return {'tor': np.array([-.8 * r, 0, 0]), 'hom.L': np.array([1.2 * r, 0]), 'hom.R': np.array([1.2 * r, 0])}


Accion('IDLE', 'reposo natural', 'locomoción', 8, _reposo, True, ('cadera', 'cadera'))
Accion('STAND', 'reposo neutro', 'locomoción', 4, _quieto, True)


POSES = {  # instantes congelados de una acción, para usarlos como pose
    'SIT': ('SIT_IDLE', 0, 'sentado'), 'CROUCH': ('CROUCH', .95, 'agachado'), 'CROSS_ARMS': ('CROSS_ARMS', 1.5, 'brazos cruzados'), 'HANDS_HEAD': ('HANDS_HEAD', 1, 'manos a la cabeza'),
    'COVER_FACE': ('COVER_FACE', .9, 'cara tapada'), 'POINT': ('POINT', .9, 'señalando'), 'SHRUG': ('SHRUG', .7, 'hombros encogidos'), 'ARMS_UP': ('ARMS_UP', .8, 'brazos en alto'),
    'HOLD_ONE': ('HOLD_ONE', 0, 'objeto en una mano'), 'HOLD_BOTH': ('HOLD_BOTH', 0, 'objeto con las dos manos'), 'HIPS': ('HANDS_HIPS', 0, 'manos en la cintura'), 'BEHIND': ('WHISTLE_OFF', 0, 'manos a la espalda'),
    'FALLEN': ('FALL', 2.6, 'sentado en el suelo'), 'SCARED': ('REACTION_SCARE', .5, 'encogido de susto'), 'SHAME': ('REACTION_SHAME', 1.2, 'mano en la nuca'), 'PUSH': ('PUSH', 1.1, 'empujando')}


def de(quien):
    """Acciones de un personaje: {identificador completo: acción}."""
    import biblioteca  # noqa: F401  (registra las acciones por claves)
    for k, (a, t, n) in POSES.items():
        if 'POSE_' + k not in ACCIONES:
            o = ACCIONES[a]
            Accion('POSE_' + k, n, o.tipo, 2, lambda _, es, q, o=o, t=t: o.f(t, es, q), True, o.marcos, o.cara, nota=o.nota, pies=o.pies)
    return {f"{quien}_{k.replace('COMEDIC_J', 'COMEDIC').replace('COMEDIC_D', 'COMEDIC')}": a for k, a in ACCIONES.items() if a.quien in (None, quien)}
