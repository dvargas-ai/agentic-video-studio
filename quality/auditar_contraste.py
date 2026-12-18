"""Contraste de luminancia entre los personajes y su fondo en las láminas (PLAN_TANDAS.md §4: ≥ 3:1 deseable).

    python auditar_contraste.py <carpeta de láminas> [más carpetas…]

Sin máscaras: compara la banda central (donde suelen estar las caras/torsos) con los márgenes laterales del mismo
alto. Es una alarma barata, no una medida exacta: lo que salga en ROJO se mira a ojo.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def lum(a):
    a = a / 255.
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    return .2126 * a[..., 0] + .7152 * a[..., 1] + .0722 * a[..., 2]


def contraste(ruta):
    im = np.asarray(Image.open(ruta).convert('RGB'), float)
    h, w = im.shape[:2]
    L = lum(im)
    centro = L[int(h * .25):int(h * .65), int(w * .38):int(w * .62)]
    lados = np.concatenate([L[int(h * .25):int(h * .65), :int(w * .14)].ravel(), L[int(h * .25):int(h * .65), -int(w * .14):].ravel()])
    a, b = np.median(centro), np.median(lados)
    r = (max(a, b) + .05) / (min(a, b) + .05)
    return r, a, b, L.mean()


if __name__ == '__main__':
    for d in sys.argv[1:]:
        for p in sorted(Path(d).glob('*.png')):
            r, a, b, m = contraste(p)
            marca = 'OK ' if r >= 3 else ('~  ' if r >= 1.8 else 'ROJO')
            oscuro = '  (muy oscura)' if m < .02 else ''
            print(f'{marca} {p.name:28} contraste {r:4.1f}:1  centro {a:.3f}  fondo {b:.3f}{oscuro}')
