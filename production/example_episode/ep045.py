"""U2_EP045 «El hermano del medio» (21,32 s de voz con 1,1 s de pausa + 2 s). Dato inútil.

    blender -b -P ep045.py -- guardar | fotos [carpeta] [P01,P02] | video <carpeta> [%]
Comedor navideño en el origen: mesa a lo largo de X; detrás (mirando a −Y) el hermano mayor (x = −0,72) y Josué (x = 0).
Mamá en la cabecera izquierda (mira a +X), papá (extra) en la derecha. El satélite cae sobre la parte derecha de la mesa.
Espacio en y = +600; reentrada en y = +900; tejado por fuera en x = +150. Firma: Danilo asa una salchicha en el satélite.
Giro 0 mira a −Y; 90 a +X; −90 a −X. Manos en coordenadas locales (delante = −Y, derecha = −X).
"""
import math
import random
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / 'Base' / 'Scripts'))
import corto as C
from corto import V, R_, fr, tf, principled, emisivo, caja, cilindro, esfera, torno, vacio, texto, mostrar, todo, claves
import tanda2 as T2
import tanda3 as T3
import tanda7 as T
import navidad as NV
import bpy
import numpy as np
from mathutils import Matrix, Euler

T_FIN = 23.4
s = C.iniciar(T_FIN, AQUI)
rr = random.Random(45)
P = dict(sabias=(0, 1.32), medio=(1.32, 2.36), silla=(2.36, 3.82), cena=(3.82, 4.94), hora=(4.94, 6.32), cuentas=(6.32, 7.62),
         satelite=(7.62, 8.96), kilos=(8.96, 10.8), giraba=(10.8, 13.04), techo=(13.04, 14.1), cae=(14.1, 15.5), plato=(15.5, 16.38),
         pausa=(16.38, 17.6), probable=(17.6, 19.52), espera=(19.52, 20.2), hermano=(20.2, 21.4), danilo=(21.4, T_FIN + .1))
tr = lambda *k: [P[x] for x in k]
CASA = [k for k in P if k not in ('satelite', 'kilos', 'giraba', 'techo')]
T_CAE = 14.1

# ================================================================ comedor
K = C.col('comedor')
S = NV.salon(K, (0, 0, 0), muebles=False)
techo = [o for o in K.objects if o.name.split('.')[0] == 'techo'][0]
NV.arbol('árbol', (-2.5, 1.85, 0), K, alto=2.1)
MZ = (.28, .3)
T.mesa('mesa', (0, MZ[1], 0), 2.6, .95, K, comensales=[(-.72, .3), (0, .3), (-1.12, 0)], vela=False)
PJ = V((0, .6, .776))                                         # el plato de Josué
T.silla('silla', (-.72, 1.09, 0), 0, K)
SC = T.silla('silla coja', (0, 1.09, 0), 0, K)
for o in SC:                                                  # cojea: gira alrededor de la pata buena
    o.rotation_mode = 'XYZ'
    base_rot = o.rotation_euler.copy()
    p0 = o.location.copy()
    for t in np.arange(0, T_FIN + .2, .1):
        a = R_(2.2) * max(0, math.sin(t * 6.5))
        M = Matrix.Translation((-.22, .22, 0)) @ Euler((0, a, 0)).to_matrix().to_4x4() @ Matrix.Translation((.22, -.22, 0))
        o.location = M @ p0 - V((0, 0, 0))
        o.rotation_euler = (base_rot.x, base_rot.y + a, base_rot.z)
        o.keyframe_insert('location', frame=fr(t)); o.keyframe_insert('rotation_euler', frame=fr(t))
caja('libro calzo', (.16, .22, .03), (.22, .87, .015), T.mat('libro', (.5, .05, .06), .5), K, bisel=.004)
texto('libro t', 'EL HERMANO\nDEL MEDIO', (.22, .755, .018), .018, T.mat('dorado', (.75, .58, .2), .3, metal=1), K)
# pavo y fuentes
m_pv = C.relieve(principled('pavo', (.45, .18, .05), .35, coat=.6), 50, .4)
PV = V((-.35, .2, .776))
torno('fuente', [(0, 0), (.24, 0), (.27, .03), (0, .01)], PV, T.mat('loza', (.9, .9, .88), .25), K, seg=32)
esfera('pavo', 1, PV + V((0, 0, .1)), m_pv, K, esc=(.16, .12, .09))
for sx in (-1, 1):
    cilindro('pata pavo', PV + V((sx * .06, -.08, .12)), PV + V((sx * .09, -.19, .17)), .035, m_pv, K, r2=.015)
for k in range(10):
    esfera('patata', .028, PV + V((.19 * math.cos(k * .63), .15 * math.sin(k * .63), .03)), T.mat('patata', (.75, .5, .15), .6), K)
# reloj 19:42
caja('reloj', (.5, .06, .22), (1.4, 2.47, 2.1), T.mat('negro', (.02, .02, .02), .5), K, bisel=.02)
texto('reloj hora', '19:42', (1.4, 2.435, 2.05), .14, emisivo('led rojo', (1, .08, .05), 12), K)
# techo con agujero (desde que cae)
KT = C.col('techo roto')
ag = (.55, 1.55, -.45, .75)                                   # x0, x1, y0, y1 del agujero
mt = principled('techo', (.75, .73, .7), .9)
for x0, x1, y0, y1 in ((-3.5, ag[0], -3.5, 3.5), (ag[1], 3.5, -3.5, 3.5), (ag[0], ag[1], -3.5, ag[2]), (ag[0], ag[1], ag[3], 3.5)):
    caja('techo roto', (x1 - x0, y1 - y0, .1), ((x0 + x1) / 2, (y0 + y1) / 2, 2.8), mt, KT)
m_es = C.relieve(principled('yeso', (.6, .58, .55), .9), 30, .5)
for k in range(26):
    q = k / 26 * 4
    side = int(q)
    u = q - side
    p = (V((ag[0] + u * (ag[1] - ag[0]), ag[2], 2.76)), V((ag[1], ag[2] + u * (ag[3] - ag[2]), 2.76)), V((ag[1] - u * (ag[1] - ag[0]), ag[3], 2.76)), V((ag[0], ag[3] - u * (ag[3] - ag[2]), 2.76)))[side]
    caja('borde roto', (rr.uniform(.08, .22), rr.uniform(.08, .2), .1), p, m_es, KT, rot=(rr.uniform(-.5, .5), rr.uniform(-.5, .5), rr.uniform(0, 3)))
    if k % 3 == 0:
        cilindro('viga', p, p + V((rr.uniform(-.2, .2), rr.uniform(-.2, .2), -.25)), .02, T.mat('madera viga', (.3, .2, .1), .8), KT)
for k in range(30):                                           # escombros sobre la mesa y el suelo
    x, y = rr.uniform(.3, 1.6), rr.uniform(-.6, .8)
    z = .8 if (abs(x) < 1.3 and -.2 < y < .78) else 0
    caja('escombro', (rr.uniform(.03, .12),) * 2 + (.03,), (x, y, z + .02), m_es, KT, rot=(rr.uniform(-.4, .4), rr.uniform(-.4, .4), rr.uniform(0, 3)))
caja('cielo agujero', (1.2, 1.4, .05), ((ag[0] + ag[1]) / 2, (ag[2] + ag[3]) / 2, 3.6), emisivo('noche agujero', (.05, .08, .2), 1.5), KT)
# el satélite en la mesa
SAT, SAT_O, SAT_P = T.satelite('satélite mesa', KT, 'SAT-19')
SAT.location = (1.05, .05, 1.2)
SAT.rotation_euler = (R_(25), R_(68), R_(12))
m_rojo = emisivo('metal al rojo', (1, .25, .05), 6)
for k in range(5):
    esfera('al rojo', .1, SAT.location + V((rr.uniform(-.35, .35), rr.uniform(-.4, .2), rr.uniform(.0, .45))), m_rojo, KT, esc=(1.3, 1.3, .3))
m_humo = principled('humo', (.45, .45, .48), 1, alfa=.18)
HUMO = []
for k in range(14):
    h = esfera('humo', .1 + .03 * k, (0, 0, 0), m_humo, KT)
    x0, y0 = 1.0 + rr.uniform(-.2, .2), .05 + rr.uniform(-.2, .2)
    for t in np.arange(T_CAE, T_FIN + .2, .25):
        u = ((t - T_CAE) * .35 + k / 14) % 1
        h.location = (x0 + .2 * math.sin(t + k), y0, 1.6 + 1.3 * u)
        h.scale = (1 + u,) * 3
        h.keyframe_insert('location', frame=fr(t)); h.keyframe_insert('scale', frame=fr(t))
    HUMO.append(h)
POLVO = NV.copos('polvo', (1.05, .15, 0), KT, tam=(1.0, 1.2, 2.8), k=140, periodo=6., r=.006)

# ================================================================ espacio y reentrada
X2, X3 = V((0, 600, 0)), V((0, 900, 0))
KE = C.col('espacio')
T.espacio(KE, X2)
SA2, _, _ = T.satelite('satélite órbita', KE, 'SAT-19')
for t in (7.6, 10.8):
    SA2.location = X2 + V((-.6 + .4 * (t - 7.6), 0, 0))
    SA2.rotation_euler = (R_(10 + 3 * t), R_(-15), R_(25 + 6 * (t - 7.6)))
    SA2.keyframe_insert('location', frame=fr(t)); SA2.keyframe_insert('rotation_euler', frame=fr(t))
KR = C.col('reentrada')
T.espacio(KR, X3, semilla=8)
SA3, _, _ = T.satelite('satélite cae', KR, 'SAT-19')
SA3.location, SA3.rotation_euler = X3, (R_(30), R_(20), R_(40))
for t in np.arange(10.8, 13.1, .1):
    SA3.location = X3 + V((.03 * math.sin(t * 40), 0, .03 * math.cos(t * 33)))
    SA3.keyframe_insert('location', frame=fr(t))
FU = []
for k in range(8):                                            # cola de fuego
    FU.append(torno('fuego', [(0, 0), (.9 - .08 * k, .3), (0, 4 + .8 * k)], X3 + V((0, 0, .4 + .1 * k)), emisivo(f'fuego {k}', (1, .55 - .05 * k, .15), 9 - k), KR, seg=20,
                    rot=(R_(-35 + rr.uniform(-4, 4)), R_(rr.uniform(-4, 4)), 0)))

# ================================================================ el tejado (x = +150)
X4 = V((150, 0, 0))
KF = C.col('fuera')
E = NV.exterior(KF, X4)
SA4, _, _ = T.satelite('satélite tejado', KF, 'SAT-19')
claves(SA4, 'location', [(13.04, E['cumbrera'] + V((-6, -3, 9))), (13.5, E['cumbrera'] + V((0, -1, .3)))], 'LINEAR')
SA4.rotation_euler = (R_(30), R_(20), R_(40))
F4 = [torno('fuego tejado', [(0, 0), (1.0, .3), (0, 5)], (0, 0, 0), emisivo('fuego 0', (1, .55, .15), 9), KF, seg=20)]
F4[0].parent = SA4
F4[0].location, F4[0].rotation_euler = (.6, .3, .9), (R_(-50), 0, R_(-60))
ESC = T2.escombros('teja', E['cumbrera'] + V((0, -1, 0)), 13.5, 40, KF, [principled('tejas', (.18, .08, .06), .7), NV.nieve()], vel=(5, 3, 6), tam=(.15, .4), dur=1.)
FL = C.luz('fogonazo', 'POINT', 0, (1, .6, .25), E['cumbrera'] + V((0, -2, 1.5)), KF, radio=.5)
claves(FL.data, 'energy', [(13.45, 0), (13.52, 9000), (14.1, 2500)])

# ================================================================ extras
KX = C.col('extras')
EX = T.extras(['Lucas', 'Bea'], KX, de_pie=False)
PAPA = NV.instancia(EX['Lucas'], (1.58, .3, -.37), -90, KX)
HERMANA = NV.instancia(EX['Bea'], (-.4, -.42, -.37), 180, KX)

# ================================================================ reparto
R = C.Reparto(s)
j = T.Actor(R, 'JOSUE')
h = T.Actor(R, 'JOSUE', 'HERMANO', colores=((.1, .2, .42), (.75, .35, .05), (.8, .78, .7)))
m = T.Actor(R, 'JOSUE', 'MAMÁ', **T.MAMA)
d = T.Actor(R, 'DANILO')
JS, HS, MS = V((0, 1.05, .12)), V((-.72, 1.05, .12)), V((-1.55, .3, .12))
j.en(0, JS, 0)
h.en(0, HS, 0)
m.en(0, MS, 90)
d.fuera(0).en(21.4, (.95, -.85, 0), -20)
for a in (j, h, m, d):
    a.listo()
for a in (j, h, m):
    a.hacer('POSE_SIT', 0, T_FIN, entra=.02, sale=.02)
OH, OJ = HS + V((0, -.05, 1.08)), JS + V((0, -.05, 1.08))
# el hermano habla todo el rato
h.mano('R', lambda t: (-.24 + .06 * math.sin(t * 3), -.42, .8 + .08 * math.sin(t * 2.3)), 0, T_FIN, 'HAND_GESTURE', (0, -1, .3), (.3, 0, 1), .1)
h.manos_mesa(0, T_FIN, alto=.67, y=-.44, dx=.2, lados='L')
h.cara({'HAPPY': .8, 'SMUG': .7}, 0, T_FIN).mira(MS + V((0, 0, 1.1)), 0, T_FIN, .5)
h.habla([(.2 + .32 * k, .4 + .32 * k, 'ba') for k in range(int((T_FIN - .4) / .32)) if not (16.3 < .2 + .32 * k < 17.7)])
m.cara({'HAPPY': .9, 'SMILE': .6}, 0, 19.5).mira(OH, 0, 19.5, .6)
m.manos_mesa(0, 19.5, alto=.67, y=-.44, dx=.18)
m.mano('L', (.2, -.6, 1.0), 19.5, 21.4, 'HAND_OPEN', (.3, -.3, 1), (0, -1, 0), .08).manos_mesa(19.5, 21.4, alto=.67, y=-.44, dx=.18, lados='R')
m.cara({'SERIOUS': .8, 'JUDGE': .6}, 19.5, 20.3).mira(OJ, 19.5, 20.3, .6).cara({'HAPPY': .9}, 20.3, T_FIN).mira(OH, 20.3, T_FIN, .6)
m.habla([(19.54, 19.9, 'espera'), (19.95, 20.1, 'que'), (20.2, 20.6, 'está'), (20.6, 21.0, 'hablando'), (21.0, 21.3, 'tu')])
# Josué
j.manos_mesa(0, 6.32, alto=.67, y=-.44, dx=.18)
j.cara({'NEUTRAL': .6, 'SAD': .3}, 0, 6.32).mira(OH, 0, 1.3, .5).mira((0, -3, 1.2), 1.3, 2.4, .5).mira(OH, 2.4, 6.32, .5)
j.mano('R', (-.12, -.36, 1.12), 6.32, 7.62, 'HAND_POINT', (0, -.3, 1), (0, -1, 0), .12).manos_mesa(6.32, 16.38, alto=.67, y=-.44, dx=.18, lados='L')
j.cara({'HAPPY': .5, 'INNOCENT': .5}, 6.32, 7.62).mira(MS + V((0, 0, 1.1)), 6.32, 7.62, .5)
j.habla([(6.4, 6.6, 'yo'), (6.7, 6.9, 'hoy'), (7.0, 7.2, 'me')])
j.manos_mesa(7.62, 16.38, alto=.67, y=-.44, dx=.18, lados='R')
j.cara({'NEUTRAL': .7}, 7.62, 14.1).mira(MS + V((0, 0, 1.1)), 7.62, 14.1, .5)
j.cara({'SURPRISE': 1.3, 'FEAR': .6}, 14.1, 17.6, .03).mira((1.0, .1, 1.2), 14.1, 17.6, .7)
j.mano('R', (-.12, -.36, 1.12), 17.6, 19.52, 'HAND_POINT', (0, -.3, 1), (0, -1, 0), .12).manos_mesa(16.38, T_FIN, alto=.67, y=-.44, dx=.18, lados='L')
j.cara({'AWKWARD': .8, 'INNOCENT': .6}, 17.6, 19.52).mira(MS + V((0, 0, 1.1)), 17.6, 19.52, .5)
j.manos_mesa(19.52, T_FIN, alto=.67, y=-.44, dx=.18, lados='R')
j.cara({'SAD': .9, 'SHAME': .5}, 19.52, T_FIN).mira(PJ, 19.52, T_FIN, .6)
# Danilo y la salchicha
d.mano('R', (-.1, -.5, 1.2), 21.4, T_FIN, 'HAND_GRIP', (.2, -1, .1), (0, 0, -1), .05).mano('L', (.25, -.2, 1.0), 21.4, T_FIN, 'HAND_REST', (-.3, -.5, -.3), None, .05)
d.cara({'HAPPY': .9, 'SMUG': .6}, 21.4, T_FIN).mira(SAT.location, 21.4, 22.6, .6).mira((.4, -4, 1.5), 22.6, T_FIN, .5)
T.hornear(R, j, h, m, d)

# ================================================================ después de hornear
OB = C.col('objetos')
M_P = T.senora(m, OB, pelo=T.PELO_MAMA, moño=True, falda=(.14, .1, .12))
POLV = T.peluca('polvo pelo', OB, (.42, .41, .4), semilla=3, r=.1, bolas=500)
T.pegar(POLV, j, 'head', T_CAE, T_FIN, T.PELUCA)
TE = vacio('tenedor', (0, 0, 0), OB)
cilindro('tenedor mango', (0, 0, 0), (0, -.55, 0), .006, T.mat('cromo', (.7, .7, .72), .15, metal=1), OB).parent = TE
for x in (-.01, 0, .01):
    cilindro('púa', (x, -.55, 0), (x, -.62, 0), .002, T.mat('cromo', (.7, .7, .72), .15, metal=1), OB).parent = TE
cilindro('salchicha', (0, -.6, 0), (0, -.72, 0), .016, C.relieve(principled('salchicha', (.5, .15, .07), .3, coat=.6), 80, .3), OB).parent = TE
for f in range(fr(21.4), fr(T_FIN) + 1):
    W = T2.hueso(d.p, 'wrist.R', f)
    TE.location = W @ V((.03, .08, -.02))
    TE.rotation_euler = (R_(-20), 0, R_(-20 + 8 * math.sin(tf(f) * 6)))
    TE.keyframe_insert('location', frame=f); TE.keyframe_insert('rotation_euler', frame=f)

# ================================================================ visibilidad
mostrar(todo(K), [P[k] for k in CASA])
mostrar([techo], [(0, T_CAE)])
mostrar(todo(KT), [(T_CAE, T_FIN + .1)])
mostrar([PAPA], [P[k] for k in CASA])
mostrar([HERMANA], [(-5, -4)])                                # fuera: de espaldas a cámara tapaba P01, P02, P11, P13 y P15
mostrar(todo(KE), tr('satelite', 'kilos'))
mostrar(todo(KR), tr('giraba'))
mostrar(todo(KF), tr('techo'))
mostrar([POLV], [(T_CAE, T_FIN + .1)])
mostrar(list(TE.children), tr('danilo'))

# ================================================================ luces
LS = C.col('luces comedor')
NV.luces_salon(LS, dict(S, sofa=V((0, .8, 1.25)), arbol=V((-2.5, 1.85, 0))), clave=88, contorno=140, relleno=40)
mostrar(todo(LS), [P[k] for k in CASA])
LH = C.col('luz agujero')
T.copa_luz('luna agujero', LH, (1.05, .15, 3.6), (1.0, .1, .8), 260, (.6, .72, 1), 70)
lr = C.luz('brasa', 'POINT', 70, (1, .35, .1), (1.0, -.3, 1.3), LH, radio=.2)
mostrar(todo(LH), [(T_CAE, T_FIN + .1)])
LE = C.col('luces espacio')
C.luz('sol espacio', 'SUN', 3.2, (1, .96, .9), X2 + V((-10, -14, 9)), LE, mira=X2)
C.luz('rebote tierra', 'AREA', 260, (.4, .6, 1), X2 + V((0, -2, -6)), LE, mira=X2, tam=5)
mostrar(todo(LE), tr('satelite', 'kilos'))
LR = C.col('luces reentrada')
C.luz('fuego luz', 'POINT', 900, (1, .5, .15), X3 + V((0, -1, 1.5)), LR, radio=.6)
C.luz('sol reentrada', 'SUN', 1.5, (1, .9, .8), X3 + V((-10, -14, 9)), LR, mira=X3)
mostrar(todo(LR), tr('giraba'))
LF = C.col('luces fuera')
NV.luces_exterior(LF, E)
mostrar(todo(LF), tr('techo'))
LS = C.col('luz silla')                                       # bajo el mantel la silla coja salía casi negra
C.luz('luz silla', 'AREA', 30, (1, .85, .7), (.45, .15, .55), LS, mira=(0, 1.05, .2), tam=.4)
mostrar(todo(LS), tr('silla'))
C.mundo((.05, .08, .17), .3)

# ================================================================ cámara
c_ = T.cara
GEN = (V((.15, -2.6, 1.7)), V((-.1, .55, 1.05)), 26)
PLANOS = [
    (*P['sabias'], 'P01 la cena', *GEN, [.7]),
    (*P['medio'], 'P02 el hermano del medio', V((-.36, -1.25, 1.35)), V((-.36, 1.0, 1.18)), 36, [1.9]),
    (*P['silla'], 'P03 la silla que cojea', V((.55, -.2, .32)), V((.05, 1.0, .25)), 26, [2.9, 3.5]),
    (*P['cena'], 'P04 en plena cena', V((-.25, -.45, 1.75)), V((-.3, .35, .8)), 30, [4.4]),
    (*P['hora'], 'P05 a las 19:42', V((1.1, 1.0, 1.95)), V((1.4, 2.47, 2.07)), 34, [5.6]),
    (*P['cuentas'], 'P06 intentas contar algo', *c_(j, 7.0, .8, aire=.12), [7.0]),
    (*P['satelite'], 'P07 un satélite', X2 + V((.6, -9, 2.6)), X2 + V((0, 0, .1)), 30, [8.3]),
    (*P['kilos'], 'P08 2.300 kilos', lambda t: X2 + V((1.6 - .1 * (t - 9), -4.6, 1.0)), X2 + V((0, 0, .2)), 30, [9.9]),
    (*P['giraba'], 'P09 a 28.000 km/h', X3 + V((-3, -9, -2)), X3 + V((0, 0, 1.2)), 28, [11.5, 12.6]),
    (*P['techo'], 'P10 atraviesa el techo', X4 + V((2, -16, 3.5)), E['cumbrera'] + V((-1, -1, 1)), 26, [13.3, 13.7]),
    (*P['cae'], 'P11 cae a cuarenta centímetros', V((-1.0, -1.9, 2.0)), V((.1, .6, .85)), 26, [14.7]),
    (*P['plato'], 'P12 de tu plato', *c_(j, 15.9, .9, ang=-25, aire=.15), [15.9]),
    (*P['pausa'], 'P13 nadie lo mira', *GEN, [17.0]),
    (*P['probable'], 'P14 lo más probable', *c_(j, 18.5, .62, aire=.1), [17.7, 18.5]),   # a 1,3 m la cámara quedaba detrás de la pared: más cerca (1,08 m)
    (*P['espera'], 'P15 espera', V((-.7, -.55, 1.32)), V((-1.55, .3, 1.2)), 32, [19.9]),
    (*P['hermano'], 'P16 está hablando tu hermano', *c_(h, 20.8, .85, ang=10), [20.8]),
    (*P['danilo'], 'P17 Danilo y la salchicha', V((.1, -2.3, 1.55)), V((.95, -.2, 1.25)), 28, [21.9, 22.9]),
]
C.s.frame_set(1)
C.planos(PLANOS, fstop=8)
C.sacudir_camara(14.1, 14.5, .025)
C.configurar(ambiente=1.2, look='AgX - Medium High Contrast', exposicion=-.45)
C.salida(PLANOS)
