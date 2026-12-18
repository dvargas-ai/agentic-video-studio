"""U2_EP045 «¿Sabías que si eres el hermano del medio…?» · montaje (ver Base/Scripts/montaje_corto.py).
    python montaje.py [subtitulos | mezcla | final]"""
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[1] / 'Base' / 'Scripts'))
import montaje_corto as M

E = M.E
CFG = dict(
    sub_simple=True,
    grado=dict(exp=.88, contraste=1.12, sat=.82, techo=.75),
    aqui=AQUI, id='U2_EP045', titulo='¿Sabías que si eres el hermano del medio…?', dur=23.4,
    cambios={},
    etiquetas=[(2.4, 3.86, 'SILLA: COJA', .5, .14), (4.96, 6.36, 'EN PLENA CENA', .5, .14),
               (8.3, 10.82, 'SATÉLITE: 2.300 KG', .5, .14), (10.82, 13.06, 'VELOCIDAD: 28.000 KM/H', .5, .14),
               (14.12, 17.6, 'A 40 CM DE TU PLATO', .5, .14)],
    pregunta=('Etiqueta al hermano\ndel medio', 21.7, .27),
    musica='musica_comica', musica_db=-33, musica_t=(0, 13.06), musica_fin=.3,
    efectos=[
        E(0, 'ambiente_sala', -34, bucle=True, hasta=13.06), E(3.16, 'crujido', -20), E(3.9, 'crujido', -24), E(5.1, 'tic', -24),
        E(11.3, 'riser', -24), E(13.06, 'explosion', -16), E(13.3, 'derrumbe', -20), E(14.5, 'crepitar', -30, bucle=True, hasta=21.5),
        E(17.7, 'ambiente_sala', -36, bucle=True, hasta=23.4), E(19.54, 'disco_rayado', -14), E(20.9, 'trombon_triste', -22),
    ],
)
if __name__ == '__main__':
    M.montar(CFG, sys.argv[1] if len(sys.argv) > 1 else 'subtitulos')
