"""Expresiones de Josué, Danilo y Zule: recetas editables sobre los controles de la cara.

Cada receta: {control: valor}. «ojo_cierra» sin lado = los dos lados. Canales aparte:
  mirada  (abajo+, izquierda+) en grados      cabeza (cabeceo, ladeo, giro) que acompaña
  lagrimas 0–1                                 tiembla 0–1 (mentón y labios, en movimiento)
Se mezclan sumando: mezclar({'FACE_ANGRY': .6, 'FACE_SURPRISE': .4}, 'DANILO')
"""
SIN_LADO = ('boca_abre', 'labios_aprieta', 'labios_fuera', 'labios_pico', 'labios_beso', 'labios_separa', 'cuello_tensa')
APARTE = ('mirada', 'cabeza', 'lagrimas', 'tiembla')

CARAS = {
    # fundamentales
    'NEUTRAL': ('neutral', {}),
    'SERIOUS': ('seriedad', {'ceja_baja': .28, 'ojo_entorna': .12, 'labios_aprieta': .30, 'comisura_baja': .06}),
    'HAPPY': ('felicidad', {'sonrisa': .62, 'ojo_entorna': .34, 'ceja_sube': .22, 'labios_separa': .35, 'labio_sup_sube': .12, 'boca_abre': .08}),
    'SMILE': ('sonrisa leve', {'sonrisa': .36, 'ojo_entorna': .16, 'ceja_sube': .08}),
    'SMILE_BIG': ('sonrisa amplia', {'sonrisa': .85, 'boca_estira': .20, 'ojo_entorna': .48, 'boca_abre': .20, 'labio_sup_sube': .26, 'ceja_sube': .20}),
    'SAD': ('tristeza', {'ceja_int': .85, 'ceja_baja': .10, 'ojo_cierra': .20, 'comisura_baja': .42, 'labio_inf_baja': -.05, 'labios_fuera': .12, 'mirada': (9, 0), 'cabeza': (8, 3, 0)}),
    'CRY': ('llanto', {'ceja_int': 1.0, 'ceja_baja': .35, 'ojo_cierra': .62, 'ojo_entorna': .4, 'nariz_arruga': .35, 'comisura_baja': .62, 'boca_estira': .38, 'boca_abre': .30, 'labio_inf_baja': .30, 'lagrimas': 1, 'tiembla': .8, 'cabeza': (10, 4, 0)}),
    'ANGRY': ('enojo', {'ceja_baja': .95, 'ojo_abre': .14, 'ojo_entorna': .32, 'nariz_arruga': .28, 'nariz_abre': .4, 'labios_aprieta': .62, 'comisura_baja': .22, 'cabeza': (6, 0, 0)}),
    'FURIOUS': ('furia', {'ceja_baja': 1.2, 'ojo_abre': .42, 'nariz_arruga': .75, 'nariz_abre': .7, 'boca_abre': .40, 'labio_sup_sube': .55, 'labio_inf_baja': .55, 'boca_estira': .35, 'cuello_tensa': .8, 'tiembla': .5, 'cabeza': (8, 0, 0)}),
    'SURPRISE': ('sorpresa', {'ceja_sube': 1.0, 'ojo_abre': .85, 'boca_abre': .52, 'labios_pico': .10, 'cabeza': (-4, 0, 0)}),
    'FEAR': ('miedo', {'ceja_int': .9, 'ceja_sube': .55, 'ojo_abre': .95, 'boca_estira': .45, 'boca_abre': .20, 'labio_inf_baja': .25, 'cuello_tensa': .4, 'cabeza': (-6, 0, 0)}),
    'PANIC': ('pánico', {'ceja_int': 1.1, 'ceja_sube': .8, 'ojo_abre': 1.2, 'boca_estira': .6, 'boca_abre': .72, 'labio_inf_baja': .4, 'nariz_abre': .5, 'cuello_tensa': .9, 'tiembla': .7, 'cabeza': (-8, 0, 0)}),
    'CONFUSED': ('confusión', {'ceja_baja_L': .55, 'ceja_sube_R': .95, 'ceja_ext_R': .3, 'ojo_entorna_L': .40, 'ojo_abre_R': .15, 'mueca_L': .25, 'labios_separa': .2, 'cabeza': (0, 9, 0)}),
    'DISGUST': ('disgusto', {'nariz_arruga': 1.0, 'labio_sup_sube': .62, 'ceja_baja': .60, 'ojo_entorna': .55, 'comisura_baja': .40, 'cabeza': (-6, -4, 8)}),
    'SHAME': ('vergüenza', {'ceja_int': .70, 'ojo_cierra': .28, 'labios_aprieta': .40, 'sonrisa': .14, 'mirada': (15, 12), 'cabeza': (14, 4, -10)}),
    'PAIN': ('dolor', {'ceja_baja': .80, 'ceja_int': .6, 'ojo_cierra': .85, 'ojo_entorna': .6, 'nariz_arruga': .6, 'boca_estira': .70, 'boca_abre': .16, 'labio_sup_sube': .42, 'labio_inf_baja': .40, 'cabeza': (4, 8, 0)}),
    'LAUGH': ('risa', {'sonrisa': 1.0, 'ojo_cierra': .55, 'ojo_entorna': .5, 'boca_abre': .60, 'labio_sup_sube': .30, 'ceja_sube': .35, 'nariz_arruga': .2, 'cabeza': (-9, 0, 0)}),
    'SCREAM': ('grito', {'boca_abre': 1.15, 'boca_estira': .30, 'ceja_baja': .55, 'ceja_int': .6, 'ojo_cierra': .35, 'nariz_arruga': .5, 'labio_sup_sube': .35, 'labio_inf_baja': .5, 'cuello_tensa': 1.0, 'cabeza': (-10, 0, 0)}),
    # comedia
    'DISAPPROVE': ('mirada de desaprobación', {'ceja_baja': .42, 'ojo_cierra': .34, 'comisura_baja': .48, 'labios_aprieta': .35, 'cabeza': (-5, 3, 0), 'mirada': (4, 0)}),
    'JUDGE': ('mirada de juicio', {'ceja_sube_L': .85, 'ceja_baja_R': .35, 'ojo_cierra': .30, 'mueca_R': .35, 'labios_aprieta': .25, 'cabeza': (-7, -5, 9), 'mirada': (0, -13)}),
    'DISBELIEF': ('incredulidad', {'ceja_sube': .70, 'ceja_int': .2, 'ojo_abre': .45, 'boca_abre': .30, 'labio_sup_sube_L': .3, 'cabeza': (-3, -7, 0)}),
    'AWKWARD': ('incomodidad', {'boca_estira': .72, 'labios_aprieta': .35, 'ceja_int': .55, 'ceja_sube': .25, 'labio_inf_baja': .15, 'mirada': (0, 18), 'cabeza': (3, 0, -5)}),
    'DESPERATE': ('desesperación', {'ceja_int': 1.15, 'ojo_abre': .55, 'boca_abre': .42, 'comisura_baja': .50, 'boca_estira': .35, 'labio_inf_baja': .25, 'tiembla': .4, 'cabeza': (-8, 3, 0)}),
    'REGRET': ('arrepentimiento', {'ceja_int': .95, 'ojo_cierra': .72, 'labios_aprieta': .75, 'comisura_baja': .25, 'cabeza': (10, -5, 0)}),
    'LOST': ('mirada perdida', {'ojo_cierra': .16, 'ceja_sube': .16, 'labios_separa': .45, 'boca_abre': .10, 'mirada': (-2, 0)}),
    'DUMB': ('estupidez o despiste', {'ceja_sube': .55, 'ceja_int': .25, 'ojo_cierra_L': .38, 'ojo_cierra_R': .16, 'boca_abre': .30, 'labios_fuera': .25, 'labio_inf_baja': .18, 'mirada': (-6, 6), 'cabeza': (-4, 9, 0)}),
    'SMUG': ('sonrisa de satisfacción', {'sonrisa_L': .62, 'sonrisa_R': .30, 'ojo_cierra': .36, 'ceja_sube': .35, 'labios_aprieta': .15, 'cabeza': (-8, 4, 0)}),
    'EVIL': ('sonrisa maliciosa', {'ceja_baja': .80, 'sonrisa_L': .85, 'sonrisa_R': .50, 'ojo_entorna': .35, 'labio_sup_sube_L': .20, 'labios_separa': .2, 'cabeza': (9, -4, 0), 'mirada': (-7, 0)}),
    'SUSPICIOUS': ('cara de sospecha', {'ceja_baja_R': .80, 'ceja_sube_L': .50, 'ojo_entorna': .62, 'ojo_cierra': .06, 'labios_pico': .20, 'mueca_R': .3, 'cabeza': (5, 0, 9), 'mirada': (0, -12)}),
    'WTF': ('«¿qué coño acaba de pasar?»', {'ceja_sube_L': 1.0, 'ceja_baja_R': .30, 'ceja_int_R': .5, 'ojo_abre': .75, 'boca_abre': .38, 'labio_sup_sube_R': .45, 'mueca_R': .15, 'cabeza': (-5, -8, 0)}),
    'INNOCENT': ('disimular tras cometer una estupidez', {'ceja_sube': .75, 'ceja_int': .3, 'labios_beso': .75, 'labios_pico': .2, 'mirada': (-12, 20), 'cabeza': (-7, 4, 8)}),
}

# Matiz propio: factor general, retoques por control y asimetría con la que cada quien lo cuenta
MATIZ = {
    'JOSUE': dict(fuerza=1.12, por={'ceja_sube': 1.15, 'ceja_int': 1.2, 'ojo_abre': 1.1, 'boca_estira': 1.1}, asim=('ceja_sube', .10)),     # dramático, cejas muy vivas
    'DANILO': dict(fuerza=1.0, por={'boca_abre': 1.1, 'ojo_cierra': 1.12, 'sonrisa': 1.12, 'labios_fuera': 1.4}, asim=('sonrisa', .14)),   # cachazudo, todo con la boca y media sonrisa
    'ZULE': dict(fuerza=.82, por={'ojo_entorna': 1.25, 'sonrisa': .78, 'boca_estira': .7, 'nariz_arruga': .7, 'labio_sup_sube': .7, 'boca_abre': .95, 'comisura_baja': .8}, asim=('ceja_sube', .18)),  # contenida e irónica
}
BASE_CARA = {'JOSUE': {'ojo_cierra_L': .04, 'ojo_cierra_R': .04}, 'DANILO': {'ojo_cierra_L': .12, 'ojo_cierra_R': .12}, 'ZULE': {'ojo_cierra_L': .13, 'ojo_cierra_R': .13}}


def receta(nombre):
    return CARAS[nombre.replace('FACE_', '').replace('JOSUE_', '').replace('DANILO_', '').replace('ZULE_', '')][1]


def mezclar(pesos, quien):
    """{expresión: intensidad 0–1} → valores de los controles con el matiz del personaje."""
    if isinstance(pesos, str):
        pesos = {pesos: 1}
    m = MATIZ[quien]
    v, ap = {}, {'mirada': [0, 0], 'cabeza': [0, 0, 0], 'lagrimas': 0, 'tiembla': 0}
    for n, w in pesos.items():
        for k, x in receta(n).items():
            if k in ('mirada', 'cabeza'):
                ap[k] = [a + b * w for a, b in zip(ap[k], x)]
            elif k in APARTE:
                ap[k] = max(ap[k], x * w)
            else:
                raiz = k[:-2] if k[-2:] in ('_L', '_R') else k
                y = x * w * m['fuerza'] * m['por'].get(raiz, 1)
                if k in SIN_LADO or k != raiz:
                    v[k] = v.get(k, 0) + y
                else:
                    a = m['asim'][1] if raiz == m['asim'][0] else 0
                    v[k + '_L'] = v.get(k + '_L', 0) + y * (1 + a)
                    v[k + '_R'] = v.get(k + '_R', 0) + y * (1 - a)
    for k, x in BASE_CARA[quien].items():
        v[k] = v.get(k, 0) + x * max(0, 1 - v.get(k.replace('cierra', 'abre'), 0) * 2)
    for k in v:
        tope = 1.0 if k.startswith('ojo_cierra') else 1.3
        v[k] = max(-.5, min(tope, v[k]))
    for l in 'LR':                                             # entornar y cerrar a la vez no hunde el párpado
        c, e = f'ojo_cierra_{l}', f'ojo_entorna_{l}'
        if v.get(e, 0) > 0:
            v[e] *= max(0, 1 - max(0, v.get(c, 0)))
    return v, ap


def aplicar(llaves, v, f=None):
    for k in llaves:
        if k.name == 'Basis':
            continue
        k.value = v.get(k.name, 0)
        if f is not None:
            k.keyframe_insert('value', frame=f)
