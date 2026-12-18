"""Base común de los cortos de Universo 2 (desde U2_EP007): utilidades de modelado, materiales, visibilidad
por tramos, cámara por planos, luz y render EEVEE con perfil. Sacado de ep006.py para no repetirlo.

Uso en un episodio:
    import corto as C
    s = C.iniciar(T_FIN)                       # escena vacía, 30 fps, fotogramas 1…N
    K = C.col('cuarto'); C.caja(...)
    R = C.Reparto(s); j = R.entra('JOSUE', (0, 0)); C.VS.vestir(j.rig, 'diario') ...
    R.hornear(1, C.N)
    C.planos(PLANOS, FOCOS)                    # PLANOS: (t0, t1, 'P01 …', desde, hacia, lente, [instantes de lámina])
    C.salida(PLANOS)                           # modos: fotos | video | guardar | cam  (argumentos tras «--»)

Paleta (PLAN_TANDAS.md §4): el fondo nunca del color del personaje que tiene delante (crema Josué, verde Danilo,
terracota Zule); contraste de luminancia ≥ 3:1 entre silueta y entorno; luz de contorno en interiores.
"""
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector as V

U2 = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
for p in (U2 / 'Personajes' / 'Scripts', U2 / 'Biblioteca' / 'Scripts', U2 / 'Base' / 'Scripts'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import atuendos as AT
import comedor_antiguo as CA
import expresiones as EX
import materiales as MA
import vestuario as VS
from personajes import Reparto

FPS = 30
R_ = math.radians
fr = lambda t: int(round(t * FPS)) + 1
tf = lambda f: (f - 1) / FPS
sua = lambda u: (lambda x: x * x * (3 - 2 * x))(min(1., max(0., u)))
rnd = random.Random(7)
args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
modo = args[0] if args else 'fotos'
s = None
N = 0
T_FIN = 0.
FUENTE = FUENTE_N = None
AQUI = None


def iniciar(t_fin, aqui):
    """Escena vacía. t_fin: último instante 3D (s). aqui: carpeta del episodio."""
    global s, N, T_FIN, FUENTE, FUENTE_N, AQUI
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    T_FIN, AQUI = t_fin, Path(aqui)
    N = fr(t_fin)
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, N
    FUENTE = bpy.data.fonts.load(r'C:\Windows\Fonts\arialbd.ttf')
    FUENTE_N = bpy.data.fonts.load(r'C:\Windows\Fonts\arial.ttf')
    return s


# ================================================================ modelado
def col(nombre):
    c = bpy.data.collections.new(nombre)
    s.collection.children.link(c)
    return c


def caja(n, tam, pos, mat, c, rot=(0, 0, 0), bisel=0.):
    return CA.caja(n, tam, V(pos), mat, c, rot, bisel)


def torno(n, perfil, pos, mat, c, seg=32, rot=(0, 0, 0)):
    return CA.torno(n, perfil, V(pos), mat, c, seg, rot)


def esfera(n, r, pos, mat, c, esc=(1, 1, 1)):
    o = CA.esfera(n, r, V(pos), mat, c, esc)
    for p in o.data.polygons:
        p.use_smooth = True
    return o


def cilindro(n, a, b, r, mat, c, seg=16, r2=None):
    a, b = V(a), V(b)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=(b - a).length)
    me = bpy.data.meshes.new(n)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(n, me)
    c.objects.link(o)
    o.location = (a + b) / 2
    o.rotation_euler = (b - a).to_track_quat('Z', 'Y').to_euler()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    return o


def vacio(n, pos, c, padre=None):
    o = bpy.data.objects.new(n, None)
    c.objects.link(o)
    o.empty_display_size = .05
    if padre:
        o.parent = padre
    o.location = V(pos)
    return o


def hijo(o, padre):
    o.parent = padre
    o.matrix_parent_inverse = padre.matrix_world.inverted()
    return o


def colgar(padre, *objs):
    """Hace hijos (sin compensar) objetos creados en coordenadas locales del padre."""
    for o in objs:
        o.parent = padre
    return objs


def texto(n, cuerpo, pos, tam, mat, c, rot=(math.pi / 2, 0, 0), grosor=.002, fuente=None, alin='CENTER'):
    cu = bpy.data.curves.new(n, 'FONT')
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = cuerpo, tam, grosor, alin, 'CENTER'
    cu.font = fuente or FUENTE
    o = bpy.data.objects.new(n, cu)
    c.objects.link(o)
    o.location, o.rotation_euler = V(pos), rot
    cu.materials.append(mat)
    return o


def suave_malla(o, nivel=1):
    m = o.modifiers.new('sub', 'SUBSURF')
    m.levels = m.render_levels = nivel
    return m


# ================================================================ animación
def fcurvas(o):
    ad = o.animation_data
    if not ad or not ad.action:
        return []
    out = []
    for ly in ad.action.layers:
        for st in ly.strips:
            for cb in st.channelbags:
                out += list(cb.fcurves)
    return out


def mostrar(objs, tramos):
    """Visible solo en los tramos [(t0, t1)…] (render y vista). Sustituye lo que dijera un mostrar() anterior
    (antes las claves se sumaban y el último no mandaba)."""
    for o in objs:
        if not o:
            continue
        ad = o.animation_data
        if ad and ad.action:
            for ly in ad.action.layers:
                for st in ly.strips:
                    for cb in st.channelbags:
                        for fc in [f for f in cb.fcurves if f.data_path in ('hide_render', 'hide_viewport')]:
                            cb.fcurves.remove(fc)
        # ordenar y fusionar tramos que se tocan: si no, el «ocultar» de uno pisaba el «mostrar» del siguiente
        # cuando llegaban desordenados (p. ej. CAMA + DE_PIE)
        fus = []
        for t0, t1 in sorted((fr(a), fr(b)) for a, b in tramos):
            if fus and t0 <= fus[-1][1]:
                fus[-1][1] = max(fus[-1][1], t1)
            else:
                fus.append([t0, t1])
        pares = [(-100, False)] + [x for f0, f1 in fus for x in ((f0, True), (f1, False))]
        for f, ver in pares:
            for a in ('hide_render', 'hide_viewport'):
                setattr(o, a, not ver)
                o.keyframe_insert(a, frame=f)
        for fc in fcurvas(o):
            if fc.data_path in ('hide_render', 'hide_viewport'):
                for k in fc.keyframe_points:
                    k.interpolation = 'CONSTANT'


def todo(c, tipos=('MESH', 'CURVE', 'FONT', 'LIGHT', 'CURVES')):
    return [o for o in c.all_objects if o.type in tipos]


def claves(o, prop, pares, interp=None):
    for t, v in pares:
        setattr(o, prop, v)
        o.keyframe_insert(prop, frame=fr(t))
    if interp:
        for fc in fcurvas(o):
            if fc.data_path == prop:
                for k in fc.keyframe_points:
                    k.interpolation = interp


def por_fotograma(o, t0, t1, fn, prop=None):
    """fn(t) → Matrix del mundo (o valor de prop); una clave por fotograma."""
    for f in range(fr(t0), fr(t1) + 1):
        if prop:
            setattr(o, prop, fn(tf(f)))
            o.keyframe_insert(prop, frame=f)
            continue
        o.rotation_mode = 'QUATERNION'
        M = fn(tf(f))
        o.location, o.rotation_quaternion, sc = M.decompose()
        o.scale = sc
        for k in ('location', 'rotation_quaternion', 'scale'):
            o.keyframe_insert(k, frame=f)


def temblor(o, t0, t1, amp, frec=22, prop='location', semilla=1):
    """Sacudida que decae (explosiones, golpes). Suma al valor actual."""
    base = V(getattr(o, prop))
    r = random.Random(semilla)
    fases = [r.random() * 6.28 for _ in range(3)]
    for f in range(fr(t0), fr(t1) + 1):
        u = (tf(f) - t0) / max(t1 - t0, 1e-3)
        a = amp * max(0., 1 - u) ** 2
        d = V([a * math.sin(tf(f) * frec * (1 + .3 * i) + fases[i]) for i in range(3)])
        setattr(o, prop, base + d)
        o.keyframe_insert(prop, frame=f)
    setattr(o, prop, base)
    o.keyframe_insert(prop, frame=fr(t1) + 1)


# ================================================================ materiales
def principled(nombre, color, rug=.5, metal=0., sss=0., coat=0., trans=0., ior=1.45, emis=None, e=0., alfa=1.):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rug
    b.inputs['Metallic'].default_value = metal
    if sss:
        b.inputs['Subsurface Weight'].default_value = sss
        b.inputs['Subsurface Radius'].default_value = (.6, .25, .2)
        b.inputs['Subsurface Scale'].default_value = .05
    if coat:
        b.inputs['Coat Weight'].default_value = coat
    if trans:
        b.inputs['Transmission Weight'].default_value = trans
        b.inputs['IOR'].default_value = ior
    if emis:
        b.inputs['Emission Color'].default_value = (*emis, 1)
        b.inputs['Emission Strength'].default_value = e
    if alfa < 1:
        b.inputs['Alpha'].default_value = alfa
    return m


def emisivo(nombre, color, fuerza):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes['Principled BSDF'])
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*color, 1)
    em.inputs['Strength'].default_value = fuerza
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m


def relieve(m, escala, fuerza, detalle=4, dist=.004):
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = escala, detalle
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    bu = nt.nodes.new('ShaderNodeBump')
    bu.inputs['Strength'].default_value, bu.inputs['Distance'].default_value = fuerza, dist
    nt.links.new(nz.outputs['Fac'], bu.inputs['Height'])
    nt.links.new(bu.outputs['Normal'], b.inputs['Normal'])
    return m


def variar(m, escala, c2, mezcla=.35):
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    c1 = tuple(b.inputs['Base Color'].default_value)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = escala, 3
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    rp = nt.nodes.new('ShaderNodeValToRGB')
    rp.color_ramp.elements[0].color, rp.color_ramp.elements[1].color = c1, (*c2, 1)
    rp.color_ramp.elements[0].position, rp.color_ramp.elements[1].position = .5 - mezcla / 2, .5 + mezcla / 2
    nt.links.new(nz.outputs['Fac'], rp.inputs[0])
    nt.links.new(rp.outputs[0], b.inputs['Base Color'])
    return m


def ladrillo(nombre, color, junta, ancho=.5, alto=.5, escala=.15, rug=.3, offset=0., bump=.25):
    m = principled(nombre, color, rug)
    nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord')
    br = nt.nodes.new('ShaderNodeTexBrick')
    br.offset, br.squash = offset, 1
    br.inputs['Scale'].default_value = 1 / escala
    br.inputs['Mortar Size'].default_value = .012
    br.inputs['Brick Width'].default_value, br.inputs['Row Height'].default_value = ancho, alto
    br.inputs['Color1'].default_value = (*color, 1)
    br.inputs['Color2'].default_value = (*[x * .9 for x in color], 1)
    br.inputs['Mortar'].default_value = (*junta, 1)
    nt.links.new(tc.outputs['Object'], br.inputs['Vector'])
    nt.links.new(br.outputs['Color'], b.inputs['Base Color'])
    bu = nt.nodes.new('ShaderNodeBump')
    bu.inputs['Strength'].default_value = bump
    nt.links.new(br.outputs['Fac'], bu.inputs['Height'])
    nt.links.new(bu.outputs['Normal'], b.inputs['Normal'])
    return m


def azulejo(nombre, color, junta, tam=.15, rug=.25):
    return ladrillo(nombre, color, junta, .5, .5, tam, rug)


def parquet(nombre, color, tam=.12):
    m = ladrillo(nombre, color, [x * .45 for x in color], 1.4, .16, tam, .45, .5, .1)
    return m


def luz(n, tipo, e, color, pos, c, mira=None, tam=.5, radio=None):
    kw = dict(mira=V(mira)) if mira is not None else {}
    if radio is not None:
        kw['radio'] = radio
    else:
        kw['tam'] = tam
    return CA.luz(n, tipo, e, color, V(pos), c, **kw)


def mundo(color=(.42, .46, .52), fuerza=.12):
    w = bpy.data.worlds.new('mundo')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (*color, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = fuerza
    s.world = w
    return w


# ================================================================ reparto
def vestir_zule(p):
    """Zule de calle (top y vaqueros de atuendos.zule_calle), como en EP004."""
    T = AT.zule_calle(p)
    for o in T['diario']:
        o.hide_render = o.hide_viewport = True
    T['mascara'].show_render = T['mascara'].show_viewport = True
    import arreglar_boca   # sin esto el forro rojo de los labios asoma al inclinar la cabeza
    arreglar_boca.arreglar([o.name for o in p.rig.children_recursive if o.type == 'MESH' and o.name.endswith('_cara')])
    return T


def objetos_de(p):
    return [o for o in p.rig.children_recursive if o.type in ('MESH', 'CURVES', 'CURVE') and not o.hide_render] + [p.rig]


# ================================================================ cámara
cam = None


def apuntar(a, b, lente):
    cam.location, cam.data.lens = V(a), lente
    cam.rotation_euler = (V(b) - V(a)).to_track_quat('-Z', 'Y').to_euler()


def planos(PLANOS, FOCOS=None, fstop=5.6):
    """PLANOS: (t0, t1, 'Pnn nombre', desde, hacia, lente, [instantes]) con desde/hacia fijos o funciones de t.
    Una lente puede ser función de t (zoom). FOCOS: [(t0, punto o función)] o None (foco en 'hacia')."""
    global cam
    cam = bpy.data.objects.new('cámara', bpy.data.cameras.new('cámara'))
    s.collection.objects.link(cam)
    s.camera = cam
    cam.data.sensor_fit, cam.data.sensor_height, cam.data.clip_start = 'VERTICAL', 24, .005
    cam.data.clip_end = 2000
    cam.rotation_mode = 'XYZ'
    va = lambda x, t: x(t) if callable(x) else x
    for p_ in PLANOS:
        movil = callable(p_[3]) or callable(p_[4]) or callable(p_[5])
        fs = range(fr(p_[0]), fr(p_[1])) if movil else [fr(p_[0])]
        for f in fs:
            t = tf(f)
            apuntar(va(p_[3], t), va(p_[4], t), va(p_[5], t))
            for k in ('location', 'rotation_euler'):
                cam.keyframe_insert(k, frame=f)
            cam.data.keyframe_insert('lens', frame=f)
    for o in (cam, cam.data):
        for fc in fcurvas(o):
            for k in fc.keyframe_points:
                k.interpolation = 'CONSTANT'
    # foco
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    foco = bpy.data.objects.new('foco', None)
    s.collection.objects.link(foco)
    cam.data.dof.focus_object = foco
    for p_ in PLANOS:
        fs = range(fr(p_[0]), fr(p_[1]))
        dest = None
        if FOCOS:
            dest = next((d for t0, d in FOCOS if abs(t0 - p_[0]) < 1e-3), None)
        dest = dest if dest is not None else p_[4]
        for f in (fs if callable(dest) else [fr(p_[0])]):
            foco.location = V(va(dest, tf(f)))
            foco.keyframe_insert('location', frame=f)
    for fc in fcurvas(foco):
        for k in fc.keyframe_points:
            k.interpolation = 'CONSTANT'
    return cam


def sacudir_camara(t0, t1, amp=.03, frec=28):
    """Temblor de cámara (explosión). Se aplica sobre las claves existentes: se reescriben las de ese tramo."""
    r = random.Random(3)
    fases = [r.random() * 6.28 for _ in range(6)]
    fc = {(c.data_path, c.array_index): c for c in fcurvas(cam)}
    for f in range(fr(t0), fr(t1) + 1):
        u = (tf(f) - t0) / max(t1 - t0, 1e-3)
        a = amp * max(0., 1 - u) ** 1.5
        loc = V([fc[('location', i)].evaluate(f) for i in range(3)])
        rot = V([fc[('rotation_euler', i)].evaluate(f) for i in range(3)])
        cam.location = loc + V([a * math.sin(tf(f) * frec * (1 + .37 * i) + fases[i]) for i in range(3)])
        cam.rotation_euler = rot + V([a * .6 * math.sin(tf(f) * frec * (1.2 + .3 * i) + fases[3 + i]) for i in range(3)])
        for k in ('location', 'rotation_euler'):
            cam.keyframe_insert(k, frame=f)
        cam.location, cam.rotation_euler = loc, Euler(rot)
    for fc in fcurvas(cam):
        for k in fc.keyframe_points:
            k.interpolation = 'CONSTANT'


# ================================================================ render
def configurar(muestras=16, ambiente=2.5, relleno=1.35, look='AgX - Medium High Contrast', exposicion=0.):
    import perfil_eevee
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 720, 1280, 100
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = look
    s.view_settings.exposure = exposicion
    for o in bpy.data.objects:
        for m in getattr(o, 'modifiers', []):
            if m.type == 'SUBSURF' and o.name.split(' ')[0].split('_')[0] in ('JOSUE', 'DANILO', 'ZULE'):
                m.render_levels = min(m.render_levels, 1)
    perfil_eevee.aplicar(s, muestras=muestras, ambiente=ambiente, relleno=relleno)
    r.use_persistent_data = True


def salida(PLANOS, antes_de_render=None):
    """Ejecuta el modo pedido por línea de comandos:
        fotos  [carpeta] [P01,P02]   láminas EEVEE en los instantes de cada plano
        video  <carpeta> [%] [t0 t1] todos los fotogramas (sigue donde se quedó)
        guardar                      deja <episodio>.blend
        cam <carpeta> t x,y,z x,y,z lente   foto de prueba Workbench
    """
    r = s.render
    sal = (AQUI / args[1]) if len(args) > 1 else AQUI / 'Laminas'
    solo = args[2].split(',') if len(args) > 2 and modo == 'fotos' else None
    if antes_de_render:
        antes_de_render()
    import json
    s['planos'] = json.dumps([[p_[2], list(p_[6])] for p_ in PLANOS], ensure_ascii=False)
    if modo in ('fotos', 'guardar'):
        bpy.ops.wm.save_as_mainfile(filepath=str(AQUI / f'{AQUI.name}.blend'))
        print('GUARDADO', AQUI.name, flush=True)
    if modo == 'fotos':
        sal.mkdir(parents=True, exist_ok=True)
        for p_ in PLANOS:
            if solo and p_[2][:3] not in solo:
                continue
            for t in p_[6]:
                s.frame_set(fr(t))
                r.filepath = str(sal / f'{p_[2][:3]}_{t:05.2f}.png')
                bpy.ops.render.render(write_still=True)
                print('FOTO', p_[2], t, flush=True)
    elif modo == 'video':
        pct = int(args[2]) if len(args) > 2 else 100
        r.resolution_percentage = pct
        sal.mkdir(parents=True, exist_ok=True)
        r.filepath = str(sal) + '/'
        s.frame_start = max(1, len(list(sal.glob('*.png'))) - 1)
        if len(args) > 4:
            s.frame_start, s.frame_end = fr(float(args[3])), fr(float(args[4]))
        bpy.ops.render.render(animation=True)
    elif modo == 'cam':
        t = float(args[2])
        a = V(map(float, args[3].split(',')))
        b = V(map(float, args[4].split(',')))
        for o in (cam, cam.data):
            o.animation_data_clear()
        s.frame_set(fr(t))
        apuntar(a, b, float(args[5]))
        r.resolution_percentage = 40
        sal.mkdir(parents=True, exist_ok=True)
        r.filepath = str(sal / f'cam_{t:05.2f}_{args[3]}.png')
        bpy.ops.render.render(write_still=True)


# ================================================================ sets reutilizables
def cocina(c, mesa=True, ancho=4.6, fondo=4.2, alto=2.65, dia=True):
    """Cocina de contraste (azulejo petróleo, muebles grafito, encimera blanca) con ventana. Suelo en z=0,
    pared del fondo en y=+fondo/2, cámara hacia +Y desde y negativa. Devuelve un dict con medidas y objetos útiles."""
    X0, X1, Y1 = -ancho / 2, ancho / 2, fondo / 2
    Y0 = Y1 - fondo - 1.4
    m_az = azulejo('azulejo cocina', (.06, .27, .30), (.86, .88, .86), .15, .18)
    m_pared = relieve(principled('pared cocina', (.09, .11, .19), .85), 40, .08)
    m_suelo = ladrillo('suelo cocina', (.62, .60, .56), (.25, .24, .23), .5, .5, .4, .35)
    m_mueble = principled('mueble grafito', (.055, .058, .065), .38, coat=.3)
    m_encimera = relieve(principled('encimera', (.88, .88, .86), .22), 30, .05)
    m_inox = principled('inox', (.62, .63, .65), .28, metal=.9)
    m_tirador = principled('tirador', (.75, .6, .3), .3, metal=1)
    m_crist = emisivo('cielo ventana', (.55, .75, 1.0) if dia else (.03, .05, .12), 2.2 if dia else .5)
    O = {}
    caja('suelo cocina', (ancho, Y1 - Y0, .1), (0, (Y0 + Y1) / 2, -.05), m_suelo, c)
    O['techo'] = caja('techo cocina', (ancho + .4, Y1 - Y0 + .4, .15), (0, (Y0 + Y1) / 2, alto + .075), principled('techo cocina', (.7, .7, .72), .9), c)
    caja('fondo bajo', (ancho, .04, 1.55 - .9), (0, Y1 - .02, .9 + (1.55 - .9) / 2), m_az, c)
    caja('fondo alto', (ancho + .4, .2, alto), (0, Y1 + .1, alto / 2), m_pared, c)
    for x in (X0 - .1, X1 + .1):
        caja('lateral', (.2, Y1 - Y0, alto), (x, (Y0 + Y1) / 2, alto / 2), m_pared, c)
    caja('frente', (ancho + .4, .2, alto), (0, Y0 - .1, alto / 2), m_pared, c)
    # bajos + encimera a lo largo del fondo, con fregadero y placa
    caja('bajos', (ancho - .1, .6, .86), (0, Y1 - .32, .43), m_mueble, c, bisel=.01)
    O['encimera'] = caja('encimera', (ancho - .06, .64, .04), (0, Y1 - .32, .88), m_encimera, c, bisel=.006)
    for k in range(int((ancho - .2) / .6)):
        x = X0 + .4 + k * .6
        caja('puerta baja', (.56, .01, .78), (x, Y1 - .625, .44), m_mueble, c, bisel=.006)
        caja('tirador', (.18, .02, .02), (x, Y1 - .64, .76), m_tirador, c)
    caja('fregadero', (.6, .44, .02), (-.9, Y1 - .3, .905), m_inox, c)
    cilindro('grifo', (-.9, Y1 - .08, .9), (-.9, Y1 - .08, 1.2), .015, m_inox, c)
    cilindro('caño', (-.9, Y1 - .08, 1.2), (-.9, Y1 - .28, 1.15), .013, m_inox, c)
    caja('placa', (.6, .5, .012), (.9, Y1 - .32, .906), principled('vitro', (.02, .02, .025), .1, coat=1), c)
    # altos
    for k in range(int((ancho - 1.4) / .6)):
        x = X0 + .4 + k * .6
        if abs(x - .35) < .5:
            continue
        caja('alto', (.58, .34, .7), (x, Y1 - .18, 1.95), m_mueble, c, bisel=.008)
        caja('tirador', (.02, .02, .16), (x + .22, Y1 - .36, 1.72), m_tirador, c)
    # ventana sobre el fregadero
    caja('ventana', (.9, .03, .7), (.35, Y1 - .005, 1.95), m_crist, c)
    for dx, dz, t in ((0, .37, (1.0, .06, .06)), (0, -.37, (1.0, .08, .06)), (.47, 0, (.06, .06, .8)), (-.47, 0, (.06, .06, .8)), (0, 0, (.04, .05, .7))):
        caja('marco', t, (.35 + dx, Y1 - .02, 1.95 + dz), principled('marco v', (.9, .9, .88), .5), c)
    # nevera a la derecha
    caja('nevera', (.7, .66, 1.9), (X1 - .4, Y1 - .36, .95), m_inox, c, bisel=.02)
    caja('junta nevera', (.7, .01, .02), (X1 - .4, Y1 - .70, 1.25), principled('junta', (.1, .1, .1), .5), c)
    caja('tirador nevera', (.03, .04, .5), (X1 - .7, Y1 - .72, 1.3), m_tirador, c)
    if mesa:
        m_mesa = relieve(principled('mesa', (.55, .36, .2), .45), 12, .1)
        O['mesa'] = caja('mesa', (1.4, .85, .05), (0, .2, .76), m_mesa, c, bisel=.01)
        for dx in (-.62, .62):
            for dy in (-.36, .36):
                caja('pata', (.06, .06, .74), (dx, .2 + dy, .37), m_mesa, c)
    O.update(X0=X0, X1=X1, Y0=Y0, Y1=Y1, alto=alto, encimera_z=.9, mesa_z=.785)
    return O


def luces_interior(c, objetivo, clave=110, contorno=150, relleno=35, calida=True):
    """Tres puntos para interiores: clave cálida delante-derecha, contorno frío detrás, relleno suave."""
    o = V(objetivo)
    luz('clave', 'AREA', clave, (1, .84, .66) if calida else (1, 1, 1), o + V((1.3, -2.4, 1.0)), c, mira=o, tam=1.3)
    luz('contorno', 'AREA', contorno, (.6, .74, 1), o + V((-1.0, 1.9, 1.1)), c, mira=o, tam=.9)
    luz('relleno', 'AREA', relleno, (.75, .8, .95), o + V((-1.8, -2.4, .2)), c, mira=o, tam=1.6)
