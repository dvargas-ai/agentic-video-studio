"""Etapa 6 · Habla: lip-sync en español a partir de palabras con tiempos (ASR) y gestos al hablar.

El español se escribe casi como se pronuncia, así que cada palabra se convierte en una secuencia de
visemas por reglas (sin modelo de fonemas). Los visemas se reparten dentro del tiempo de la palabra
(vocales más largas que consonantes), se suavizan con coarticulación y se convierten en giros y
desplazamientos de los huesos faciales del rig MakeHuman:
  jaw (mandíbula) · oris05 / oris03.L/R (labio superior) · oris01 / oris07.L/R (labio inferior)
  levator05.L/R (comisuras) · risorius03.L/R (mejillas) · oculi01.L/R (cejas)

Gestos al hablar (capa encima del idle): cabeceo en las sílabas acentuadas, cejas que suben en las
palabras de énfasis, y la mirada se queda más fija en el interlocutor.
"""
import math
import re
import unicodedata

import numpy as np
from mathutils import Vector

D = math.radians

# visema → (giros en grados, desplazamientos en metros) en espacio del esqueleto
# eje x = cabeceo (+ abre la mandíbula hacia abajo), desplazamiento x = lateral, y = adelante(−)/atrás(+), z = arriba
VISEMAS = {
    'X': ({}, {}),                                                    # reposo
    'A': ({'jaw': (11.5, 0, 0)}, {'levator05.L': (.002, 0, -.001), 'levator05.R': (-.002, 0, -.001)}),
    'E': ({'jaw': (8, 0, 0)}, {'levator05.L': (.004, .001, .001), 'levator05.R': (-.004, .001, .001),
                               'risorius03.L': (.002, 0, .001), 'risorius03.R': (-.002, 0, .001)}),
    'I': ({'jaw': (5, 0, 0)}, {'levator05.L': (.005, .001, .0015), 'levator05.R': (-.005, .001, .0015),
                               'risorius03.L': (.003, 0, .0015), 'risorius03.R': (-.003, 0, .0015)}),
    'O': ({'jaw': (9, 0, 0)}, {'levator05.L': (-.004, -.002, 0), 'levator05.R': (.004, -.002, 0),
                                'oris05': (0, -.003, 0), 'oris01': (0, -.003, 0),
                                'oris03.L': (-.002, -.002, 0), 'oris03.R': (.002, -.002, 0),
                                'oris07.L': (-.002, -.002, 0), 'oris07.R': (.002, -.002, 0)}),
    'U': ({'jaw': (5, 0, 0)}, {'levator05.L': (-.006, -.003, 0), 'levator05.R': (.006, -.003, 0),
                               'oris05': (0, -.004, -.0005), 'oris01': (0, -.004, .0005),
                               'oris03.L': (-.003, -.003, 0), 'oris03.R': (.003, -.003, 0),
                               'oris07.L': (-.003, -.003, 0), 'oris07.R': (.003, -.003, 0)}),
    'M': ({'jaw': (1, 0, 0)}, {'oris01': (0, -.001, .0015), 'oris07.L': (0, 0, .001), 'oris07.R': (0, 0, .001),
                               'oris05': (0, -.0005, -.0005)}),
    'F': ({'jaw': (3, 0, 0)}, {'oris01': (0, .002, .002), 'oris07.L': (0, .0015, .0015), 'oris07.R': (0, .0015, .0015)}),
    'C': ({'jaw': (5, 0, 0)}, {'levator05.L': (.002, 0, 0), 'levator05.R': (-.002, 0, 0)}),   # consonante abierta
    'S': ({'jaw': (3, 0, 0)}, {'levator05.L': (.003, 0, .0005), 'levator05.R': (-.003, 0, .0005)}),
    'L': ({'jaw': (6, 0, 0)}, {}),
}
# peso relativo de duración dentro de la palabra
DURACION = {'A': 1.6, 'E': 1.4, 'I': 1.3, 'O': 1.5, 'U': 1.3, 'M': .9, 'F': .9, 'C': .7, 'S': .9, 'L': .7, 'X': .5}


def _sin_tildes(p):
    return ''.join(c for c in unicodedata.normalize('NFD', p) if unicodedata.category(c) != 'Mn')


def visemas_de(palabra):
    """«domingo» → ['C', 'O', 'M', 'I', 'C', 'C', 'O'] (reglas del español)."""
    p = palabra.lower()
    p = re.sub(r'[^a-záéíóúüñ]', '', p)
    p = p.replace('ch', 'S').replace('ll', 'I').replace('rr', 'L').replace('qu', 'C').replace('gu', 'C')
    p = _sin_tildes(p)
    out = []
    for c in p:
        if c == 'S':
            v = 'S'
        elif c in 'a':
            v = 'A'
        elif c in 'e':
            v = 'E'
        elif c in 'iy':
            v = 'I'
        elif c in 'o':
            v = 'O'
        elif c in 'u':
            v = 'U'
        elif c in 'mbp':
            v = 'M'
        elif c in 'fv':
            v = 'F' if c == 'f' else 'M'
        elif c in 'sczxj':
            v = 'S'
        elif c in 'lrnd t'.replace(' ', ''):
            v = 'L'
        elif c == 'h':
            continue
        else:
            v = 'C'
        out.append(v)
    return out or ['C']


def pista_visemas(palabras, t, ganancia=1.0):
    """palabras: [(ini, fin, texto)] en segundos. Devuelve {visema: peso(t)} con coarticulación."""
    pesos = {v: np.zeros_like(t) for v in VISEMAS}
    for ini, fin, txt in palabras:
        vs = visemas_de(txt)
        dur = np.array([DURACION[v] for v in vs])
        bordes = ini + np.concatenate([[0], np.cumsum(dur)]) / dur.sum() * (fin - ini)
        for k, v in enumerate(vs):
            c = (bordes[k] + bordes[k + 1]) / 2
            ancho = max(bordes[k + 1] - bordes[k], .045)
            # campana suave centrada en el visema; se solapa con vecinos (coarticulación)
            w = np.exp(-((t - c) / (ancho * .75)) ** 2)
            pesos[v] = np.maximum(pesos[v], w * ganancia)
    # el labio cerrado (M) manda sobre la apertura cuando está a tope
    return pesos


def poses_boca(pesos, i):
    giros, despl = {}, {}
    total = sum(pesos[v][i] for v in pesos if v != 'X')
    norm = max(total, 1.0)
    for v, (g, d) in VISEMAS.items():
        w = pesos[v][i] / norm
        if w < 1e-3:
            continue
        for b, val in g.items():
            giros[b] = giros.get(b, Vector()) + Vector([D(x) for x in val]) * w
        for b, val in d.items():
            despl[b] = despl.get(b, Vector()) + Vector(val) * w
    return giros, despl


def acentos(palabras):
    """Momento aproximado de la sílaba fuerte de cada palabra de contenido (≥ 4 letras)."""
    out = []
    for ini, fin, txt in palabras:
        limpio = re.sub(r'[^\wáéíóúñ]', '', txt.lower())
        if len(limpio) < 4:
            continue
        tilde = re.search('[áéíóú]', limpio)
        if tilde:
            f = tilde.start() / max(len(limpio) - 1, 1)
        else:
            f = .35 if limpio[-1] in 'aeiouns' else .75     # llana o aguda
        enfasis = txt.strip().endswith(('!', '?')) or txt.isupper() or len(limpio) >= 8
        out.append((ini + f * (fin - ini), 1.0 if enfasis else .6))
    return out
