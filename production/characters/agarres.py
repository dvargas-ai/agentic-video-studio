"""Perfiles de agarre por tipo de objeto (copa, botella, móvil, herramienta, bolsa, toalla, objeto pequeño, objeto
grande a dos manos). Los usa `Personaje.coger` / `Personaje.dejar` del director.

Un perfil dice:
  agarre   pose de mano de `cuerpo.MANOS` (los dedos se cierran según el grosor)
  alto     a qué altura del objeto se coge (0 = base, 1 = arriba) · o `punto` fijo en coordenadas del objeto
  grosor   diámetro que abraza la mano (None = el ancho del objeto a esa altura)
  giro     giro del objeto respecto a la mano (grados XYZ; con 0 el eje Z del objeto sale por el pulgar)
  pos      desplazamiento en la mano (dedos, palma, pulgar) en metros
  dedos/palma  orientación de la mano DERECHA al ir a cogerlo (espacio del personaje: +X izquierda del personaje,
               −Y delante); para la izquierda se refleja la X
  lado     'R', 'L' o 'LR' (dos manos)
  vertical el objeto mantiene su eje Z hacia arriba mientras se lleva (copa y vaso no se derraman, la bolsa cuelga,
           la toalla doblada va plana); solo sigue el rumbo de la mano

    p.coger(botella, 'R', t=2.0, perfil='botella')          # la mano va a por ella, la coge sin saltos
    p.dejar(botella, (x, y, z_mesa), t=6.0)                  # la lleva a la mesa y la suelta allí
"""
import numpy as np

PERFILES = {
    'copa': dict(agarre='PINZA', alto=.32, grosor=.012, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, .05), palma=(1, 0, 0), vertical=True),
    'vaso': dict(agarre='CILINDRO', alto=.42, grosor=None, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, .1), palma=(1, 0, 0), vertical=True),
    'botella': dict(agarre='CILINDRO', alto=.38, grosor=None, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, .1), palma=(1, 0, 0)),
    'movil': dict(agarre='TELA', alto=.45, grosor=.012, giro=(90, 0, 0), pos=(0, -.01, 0), dedos=(0, -1, .4), palma=(0, 0, 1)),
    'herramienta': dict(agarre='HERRAMIENTA', alto=.22, grosor=.03, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, 0), palma=(1, 0, 0)),
    'bolsa': dict(agarre='HERRAMIENTA', alto=.97, grosor=.018, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, 0), palma=(1, 0, 0), vertical=True),   # cuelga
    'toalla': dict(agarre='TELA', alto=.5, grosor=.03, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, -.3), palma=(0, 0, -1), vertical=True),    # plana
    'pequeno': dict(agarre='PINZA', alto=.5, grosor=.02, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, -.2), palma=(0, 0, -1)),
    # a dos manos: palmas planas contra los costados; se sube a `carga` (x, y, z del personaje; z None = bajo el pecho)
    'grande': dict(agarre='PALMA', alto=.5, grosor=None, giro=(0, 0, 0), pos=(0, 0, 0), dedos=(0, -1, 0), palma=(1, 0, 0), lado='LR', vertical=True,
                   carga=(0, -.36, None)),
}


def caja(o):
    """Caja del objeto en sus coordenadas locales (sin escala del objeto)."""
    import bpy
    if o.type == 'MESH' and len(o.data.vertices):
        X = np.array([v.co for v in o.data.vertices])
    else:
        X = np.array([list(c) for c in o.bound_box])
    for ch in getattr(o, 'children', ()):
        if ch.type == 'MESH':
            M = np.array(ch.matrix_local)
            Y = np.array([v.co for v in ch.data.vertices])
            X = np.vstack([X, Y @ M[:3, :3].T + M[:3, 3]])
    return X.min(0), X.max(0)


def ancho_a(o, alto):
    """Diámetro del objeto (en metros de mundo) a una altura relativa: lo que tiene que abrazar la mano."""
    lo, hi = caja(o)
    if o.type != 'MESH':
        return float(min(hi[:2] - lo[:2]) * min(o.scale[:2]))
    X = np.array([v.co for v in o.data.vertices])
    z = lo[2] + (hi[2] - lo[2]) * alto
    franja = X[np.abs(X[:, 2] - z) < (hi[2] - lo[2]) * .06]
    if len(franja) < 3:
        franja = X
    return float(np.clip(min(np.ptp(franja[:, 0]), np.ptp(franja[:, 1])) * min(o.scale[:2]), .008, .25))


def resolver(o, perfil, **cambios):
    """Perfil completo para un objeto concreto: punto de agarre (local) y grosor medidos en su geometría."""
    P = dict(PERFILES[perfil], **cambios)
    lo, hi = caja(o)
    if 'punto' not in P:
        c = (lo + hi) / 2
        P['punto'] = (float(c[0]), float(c[1]), float(lo[2] + (hi[2] - lo[2]) * P['alto']))
    if P.get('grosor') is None:
        P['grosor'] = ancho_a(o, P['alto']) if P.get('lado', 'R') != 'LR' else float(np.ptp([lo[0], hi[0]]) * o.scale[0])
    return P
