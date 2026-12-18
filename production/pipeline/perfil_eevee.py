"""Perfil EEVEE para episodios cortos (render rápido, ~1 s/fotograma a 720p en la RTX 2050).

Uso, al final del script del episodio o sobre un .blend ya construido:
    import perfil_eevee; perfil_eevee.aplicar(bpy.context.scene)

Compensa lo que EEVEE hace peor que Cycles:
  · pelo con Principled Hair → Principled BSDF con el color equivalente
  · sin rebote de luz → más ambiente y más relleno
  · luces y pantallas sin brillo → bloom en el compositor
"""
import math
import bpy

EU = (0.506, 0.841, 1.653)      # absorción de eumelanina (Blender)
FEO = (0.343, 0.733, 1.924)     # absorción de feomelanina


def _color_pelo(nodo):
    """Color difuso aproximado de un Principled Hair BSDF."""
    p = getattr(nodo, 'parametrization', 'MELANIN')
    ent = nodo.inputs
    if p == 'COLOR' and 'Color' in ent:
        return tuple(ent['Color'].default_value[:3])
    if p == 'ABSORPTION' and 'Absorption Coefficient' in ent:
        sig = tuple(ent['Absorption Coefficient'].default_value)
    else:
        mel = ent['Melanin'].default_value if 'Melanin' in ent else .8
        red = ent['Melanin Redness'].default_value if 'Melanin Redness' in ent else 1.
        q = -math.log(max(1e-4, 1 - mel))
        sig = tuple(q * ((1 - red) * e + red * f) for e, f in zip(EU, FEO))
        if 'Tint' in ent:
            tint = ent['Tint'].default_value
            sig = tuple(s - math.log(max(1e-3, t)) * .5 for s, t in zip(sig, tint[:3]))
    c = [math.exp(-s * 2.4) for s in sig]               # las fibras absorben en varias pasadas
    lum = .2126 * c[0] + .7152 * c[1] + .0722 * c[2]
    return tuple(.72 * (.5 * x + .5 * lum * 1.25) for x in c)  # medio desaturado y algo más oscuro, como lo ve Cycles


def arreglar_pelo():
    hechos = []
    for m in bpy.data.materials:
        if not m.use_nodes or m.get('eevee_pelo'):
            continue
        nt = m.node_tree
        hp = [n for n in nt.nodes if n.type == 'BSDF_HAIR_PRINCIPLED']
        out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL']
        if not hp or not out:
            continue
        col = _color_pelo(hp[0])
        b = nt.nodes.new('ShaderNodeBsdfPrincipled')
        b.location = hp[0].location.x, hp[0].location.y - 300
        b.inputs['Base Color'].default_value = (*col, 1)
        b.inputs['Roughness'].default_value = .6
        for k, v in (('Specular IOR Level', .12), ('Coat Weight', 0.), ('Sheen Weight', .08)):
            if k in b.inputs:
                b.inputs[k].default_value = v
        # la salida EEVEE usa el BSDF nuevo; la de Cycles sigue con el original
        o_e = nt.nodes.new('ShaderNodeOutputMaterial')
        o_e.target = 'EEVEE'
        nt.links.new(b.outputs['BSDF'], o_e.inputs['Surface'])
        for o in out:
            if o.target == 'ALL':
                o.target = 'CYCLES'
        m['eevee_pelo'] = True
        hechos.append((m.name, tuple(round(c, 3) for c in col)))
    return hechos


def compositor_bloom(s, umbral=1.4, fuerza=.3):
    """Glare tipo bloom sobre lo que pasa de `umbral` (faros, pantallas, ventanas)."""
    try:
        if hasattr(s, 'compositing_node_group'):          # Blender 5.x
            g = s.compositing_node_group
            if g is None:
                g = bpy.data.node_groups.new('Compositor EEVEE', 'CompositorNodeTree')
                g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
                s.compositing_node_group = g
            nt = g
            rl = next((n for n in nt.nodes if n.type == 'R_LAYERS'), None) or nt.nodes.new('CompositorNodeRLayers')
            sal = next((n for n in nt.nodes if n.type == 'GROUP_OUTPUT'), None) or nt.nodes.new('NodeGroupOutput')
        else:
            s.use_nodes = True
            nt = s.node_tree
            rl = next(n for n in nt.nodes if n.type == 'R_LAYERS')
            sal = next(n for n in nt.nodes if n.type == 'COMPOSITE')
        if any(n.type == 'GLARE' for n in nt.nodes):
            return 'ya estaba'
        gl = nt.nodes.new('CompositorNodeGlare')
        if hasattr(gl, 'glare_type'):
            gl.glare_type = 'BLOOM'
        for k, v in (('Type', 'Bloom'), ('Threshold', umbral), ('Strength', fuerza), ('Size', .55), ('Quality', 'Medium')):
            if k in gl.inputs:
                try:
                    gl.inputs[k].default_value = v
                except Exception:
                    pass
        if hasattr(gl, 'threshold'):
            gl.threshold = umbral
        if hasattr(gl, 'mix'):
            gl.mix = fuerza * 2 - 1
        nt.links.new(rl.outputs['Image'], gl.inputs['Image'])
        nt.links.new(gl.outputs['Image'], sal.inputs[0])
        return 'bloom'
    except Exception as ex:                               # el bloom es un extra: nunca romper el render
        return f'sin bloom ({ex})'


def compensar_luz(s, ambiente=3.0, relleno=1.35):
    """EEVEE no rebota la luz: subir el mundo y las luces de área (una sola vez)."""
    if s.get('eevee_luz'):
        return
    w = s.world
    if w and w.use_nodes:
        for n in w.node_tree.nodes:
            if n.type == 'BACKGROUND' and not n.inputs['Strength'].is_linked:
                n.inputs['Strength'].default_value *= ambiente
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and not o.data.get('eevee_ok'):
            o.data.energy *= relleno if o.data.type == 'AREA' else 1 + (relleno - 1) * .8
            o.data['eevee_ok'] = True
    s['eevee_luz'] = True


def aplicar(s=None, muestras=16, ambiente=3.0, relleno=1.35, bloom=True):
    s = s or bpy.context.scene
    r = s.render
    r.engine = 'BLENDER_EEVEE'
    e = s.eevee
    e.taa_render_samples = int(muestras)
    e.use_raytracing = False
    e.use_shadows = True
    e.shadow_ray_count, e.shadow_step_count = 1, 4
    e.use_fast_gi = True
    e.fast_gi_method = 'GLOBAL_ILLUMINATION'
    r.use_persistent_data = True
    pelo = arreglar_pelo()
    compensar_luz(s, ambiente, relleno)
    bl = compositor_bloom(s) if bloom else 'no'
    print('PERFIL EEVEE', 'pelo', pelo, 'bloom', bl, flush=True)
    return pelo, bl
