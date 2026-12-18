"""Pasa el rostro de un modelo externo (malla sin expresiones) a la malla animable de MakeHuman.

Puntos de referencia (píxeles del retrato frontal) → deformación suave → ajuste a la superficie → textura cilíndrica.
Todo en numpy + mathutils; lo usan `construir_hombres.py` y `construir_zule.py`.
"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

PX = .3 / 1200                                   # metros por píxel del retrato (1200 px = 30 cm)
NOMBRES = ('ojo_ext', 'ojo_int', 'parp_sup', 'parp_inf', 'sup1', 'sup2', 'inf1', 'inf2', 'comisura', 'linea', 'linea_c',
           'labio_sup', 'labio_sup_c', 'labio_inf', 'labio_inf_c', 'ala', 'subnasal', 'menton', 'puente')
CENTRO = {'linea', 'labio_sup', 'labio_inf', 'subnasal', 'menton', 'puente'}
MARCAS = {
    'mh': (600, 1.80, [(420, 454), (531, 461), (467, 438), (470, 469), (440, 443), (500, 443), (440, 466), (500, 469), (500, 743), (600, 741), (550, 739),
                       (600, 708), (550, 718), (600, 797), (550, 786), (522, 630), (600, 662), (600, 905), (600, 450)]),
    'jaka': (567, 1.80, [(386, 515), (509, 518), (440, 495), (440, 525), (410, 502), (480, 500), (410, 523), (480, 520), (465, 795), (567, 783), (515, 783),
                         (567, 757), (515, 766), (567, 826), (515, 819), (496, 660), (567, 688), (567, 985), (567, 510)]),
    'man': (597, 1.80, [(420, 441), (530, 456), (470, 421), (473, 459), (440, 429), (505, 428), (440, 454), (505, 457), (485, 715), (597, 712), (540, 710),
                        (597, 697), (540, 697), (597, 752), (540, 745), (514, 600), (597, 634), (597, 895), (597, 436)]),
    'zule': (600, 1.7142, [(374, 684), (524, 704), (430, 657), (440, 717), (395, 663), (490, 668), (400, 712), (490, 716), (512, 957), (600, 961), (550, 959),
                           (600, 941), (550, 948), (600, 1018), (550, 1008), (546, 850), (600, 890), (600, 1103), (600, 690)]),
}


def marcas(quien):
    """[(nombre, x, z)] con los dos lados."""
    cx, zt, P = MARCAS[quien]
    r = []
    for n, (u, v) in zip(NOMBRES, P):
        x, z = (u - cx) * PX, zt - .15 + (600 - v) * PX
        r.append((n, x, z))
        if n not in CENTRO:
            r.append((n + '_2', -x, z))
    return r


def desplazar_x(quien):
    return (MARCAS[quien][0] - 600) * PX


def arbol(co, tri):
    return BVHTree.FromPolygons([Vector(c) for c in co], [tuple(map(int, t)) for t in tri])


def vertices_mh(co, marcas_, visibles):
    """Vértice de MakeHuman más cercano a cada marca, solo entre los que se ven de frente."""
    idx = []
    cand = np.flatnonzero(visibles)
    for n, x, z in marcas_:
        d = np.hypot(co[cand, 0] - x, co[cand, 2] - z)
        idx.append(int(cand[np.argmin(d)]))
    return idx


def procrustes(A, B):
    """Semejanza que lleva A a B: (escala, R, t)."""
    a, b = A.mean(0), B.mean(0)
    U, S, Vt = np.linalg.svd((A - a).T @ (B - b))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    R = (U @ D @ Vt).T
    s = (S * np.diag(D)).sum() / ((A - a) ** 2).sum()
    return s, R, b - s * R @ a


class Deformador:
    """Interpolación de base radial (φ = r) con parte afín."""
    def __init__(self, A, B, suav=1e-5):
        n = len(A)
        K = np.linalg.norm(A[:, None] - A[None], axis=2) + np.eye(n) * -suav
        P = np.c_[np.ones(n), A]
        M = np.block([[K, P], [P.T, np.zeros((4, 4))]])
        self.A, self.w = A, np.linalg.solve(M, np.r_[B - A, np.zeros((4, 3))])

    def __call__(self, X):
        r = np.empty_like(X)
        for i in range(0, len(X), 4000):
            q = X[i:i + 4000]
            K = np.linalg.norm(q[:, None] - self.A[None], axis=2)
            r[i:i + 4000] = q + K @ self.w[:-4] + np.c_[np.ones(len(q)), q] @ self.w[-4:]
        return r


def normales(co, caras):
    n = np.zeros_like(co)
    for k in range(1, caras.shape[1] - 1):
        a, b, c = co[caras[:, 0]], co[caras[:, k]], co[caras[:, k + 1]]
        m = np.cross(b - a, c - a)
        for j in (0, k, k + 1):
            np.add.at(n, caras[:, j], m)
    return n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]


def visibles(co, caras, cuales, dirs=((0, -1, 0), (.7, -.7, 0), (-.7, -.7, 0), (1, -.1, 0), (-1, -.1, 0), (0, -.6, -.8), (0, -.7, .7))):
    """Verdadero si el vértice se ve desde fuera en alguna dirección (descarta boca, cuencas y narinas por dentro)."""
    t = arbol(co, caras)
    n = normales(co, caras)
    r = np.zeros(len(co), bool)
    for i in np.flatnonzero(cuales):
        p = Vector(co[i] + n[i] * 4e-4)
        for d in dirs:
            if n[i] @ np.array(d) > .05 and t.ray_cast(p, Vector(d).normalized(), .5)[0] is None:
                r[i] = True
                break
    return r


def alisar(v, e, n, veces, fijo=None):
    g = np.bincount(e.ravel(), minlength=n).astype(float)
    g[g == 0] = 1
    for _ in range(veces):
        s = np.zeros_like(v)
        np.add.at(s, e[:, 0], v[e[:, 1]])
        np.add.at(s, e[:, 1], v[e[:, 0]])
        m = s / (g[:, None] if v.ndim > 1 else g)
        v = m if fijo is None else np.where(fijo[:, None] if v.ndim > 1 else fijo, v, m)
    return v


def ajustar(co, caras, e, objetivo, libre, peso, pasos=4, limite=.008, veces=6):
    """Pega la malla a la superficie objetivo; «libre» = se proyecta, el resto acompaña a sus vecinos."""
    co = co.copy()
    for k in range(pasos):
        n = normales(co, caras)
        d = np.zeros_like(co)
        ok = np.zeros(len(co), bool)
        for i in np.flatnonzero(libre):
            loc, nor, _, dd = objetivo.find_nearest(Vector(co[i]), limite)
            if loc is not None and nor.dot(Vector(n[i])) > .35:
                d[i] = np.array(loc) - co[i]
                ok[i] = True
        fijo = ok | (peso <= 0)
        d = alisar(d, e, len(co), 60, fijo)
        d = alisar(d, e, len(co), veces if k < pasos - 1 else 1)
        co += d * peso[:, None]
    return co


def imagen(im):
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(im.size[1], im.size[0], 4)[:, :, :3]


def color_en(img, uv):
    h, w = img.shape[:2]
    x, y = (uv[:, 0] % 1) * w - .5, (uv[:, 1] % 1) * h - .5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    g = lambda a, b: img[np.clip(b, 0, h - 1), np.clip(a, 0, w - 1)]
    return (g(x0, y0) * (1 - fx) + g(x0 + 1, y0) * fx) * (1 - fy) + (g(x0, y0 + 1) * (1 - fx) + g(x0 + 1, y0 + 1) * fx) * fy


def rellenar(img, ok, suave=None):
    """Completa los huecos de la textura con los colores de alrededor (pirámide)."""
    if min(img.shape[:2]) < 3 or ok.all():
        return img
    h, w = (img.shape[0] + 1) // 2, (img.shape[1] + 1) // 2
    a = np.zeros((h * 2, w * 2, 3), np.float32)
    m = np.zeros((h * 2, w * 2), np.float32)
    a[:img.shape[0], :img.shape[1]] = img * ok[..., None]
    m[:img.shape[0], :img.shape[1]] = ok
    s = a.reshape(h, 2, w, 2, 3).sum((1, 3))
    c = m.reshape(h, 2, w, 2).sum((1, 3))
    chico = rellenar(s / np.maximum(c, 1)[..., None], c > 0)
    yy, xx = np.mgrid[:img.shape[0], :img.shape[1]]
    fy, fx = np.clip((yy - .5) / 2, 0, h - 1), np.clip((xx - .5) / 2, 0, w - 1)
    y0, x0 = fy.astype(int), fx.astype(int)
    y1, x1 = np.minimum(y0 + 1, h - 1), np.minimum(x0 + 1, w - 1)
    fy, fx = (fy - y0)[..., None], (fx - x0)[..., None]
    g = (chico[y0, x0] * (1 - fx) + chico[y0, x1] * fx) * (1 - fy) + (chico[y1, x0] * (1 - fx) + chico[y1, x1] * fx) * fy
    return np.where(ok[..., None], img, g).astype(np.float32)


THMAX = np.radians(115)


def uv_cilindro(co, yc, z0, z1):
    th = np.arctan2(co[:, 0], -(co[:, 1] - yc))
    return np.c_[(th + THMAX) / (2 * THMAX), (co[:, 2] - z0) / (z1 - z0)]


def textura(co, tri, yc, z0, z1, objetivo, tri_obj, co_obj, uv_obj, mat_obj, imgs, n=1400, limite=.005):
    """Color del modelo original en cada punto de la cara nueva, desenrollado en cilindro. Devuelve (imagen, válido)."""
    A = arbol(co, tri)
    img = np.zeros((n, n, 3), np.float32)
    ok = np.zeros((n, n), bool)
    F, P, IJ = [], [], []
    for i in range(n):
        z = z0 + (i + .5) / n * (z1 - z0)
        for j in range(n):
            th = (j + .5) / n * 2 * THMAX - THMAX
            d = Vector((np.sin(th), -np.cos(th), 0))
            h = A.ray_cast(Vector((0, yc, z)) + d * .3, -d, .3)
            if h[0] is None:
                continue
            q = objetivo.find_nearest(h[0], limite)
            if q[0] is None:
                continue
            F.append(q[2]); P.append(q[0][:]); IJ.append((i, j))
    F, P, IJ = np.array(F), np.array(P), np.array(IJ)
    T = co_obj[tri_obj[F]]
    v0, v1, v2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0], P - T[:, 0]
    d00, d01, d11, d20, d21 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1), (v2 * v0).sum(1), (v2 * v1).sum(1)
    D = np.maximum(d00 * d11 - d01 * d01, 1e-20)
    b, c = (d11 * d20 - d01 * d21) / D, (d00 * d21 - d01 * d20) / D
    b, c = np.clip(b, 0, 1), np.clip(c, 0, 1)
    uv = uv_obj[F, 0] * (1 - b - c)[:, None] + uv_obj[F, 1] * b[:, None] + uv_obj[F, 2] * c[:, None]
    for m in np.unique(mat_obj[F]):
        k = mat_obj[F] == m
        img[IJ[k, 0], IJ[k, 1]] = color_en(imgs[m], uv[k])
        ok[IJ[k, 0], IJ[k, 1]] = True
    return img, ok


def datos(o):
    """(vértices, triángulos, uv por triángulo, material por triángulo)"""
    me = o.data
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    n = len(me.loop_triangles)
    t, l, m = np.empty(n * 3, int), np.empty(n * 3, int), np.empty(n, int)
    me.loop_triangles.foreach_get('vertices', t)
    me.loop_triangles.foreach_get('loops', l)
    me.loop_triangles.foreach_get('material_index', m)
    uv = np.zeros(len(me.loops) * 2)
    if me.uv_layers:
        me.uv_layers[0].data.foreach_get('uv', uv)
    return co.reshape(-1, 3), t.reshape(-1, 3), uv.reshape(-1, 2)[l.reshape(-1, 3)], m


def imagen_base(mat):
    """Imagen conectada al color base."""
    p = next(x for x in mat.node_tree.nodes if x.type == 'BSDF_PRINCIPLED')
    cola = [l.from_node for l in p.inputs['Base Color'].links]
    while cola:
        q = cola.pop(0)
        if q.type == 'TEX_IMAGE':
            return imagen(q.image)
        cola += [l.from_node for i in q.inputs for l in i.links]
    return np.full((4, 4, 3), p.inputs['Base Color'].default_value[0], np.float32)


def sueltas(co, tri, escala=2e4):
    """Etiqueta de pieza conexa por triángulo (soldando vértices coincidentes) y su tamaño."""
    _, inv = np.unique(np.round(co * escala).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    t = inv[tri]
    e = np.r_[t[:, :2], t[:, 1:]]
    L = np.arange(inv.max() + 1)
    while True:
        m = np.minimum(L[e[:, 0]], L[e[:, 1]])
        L2 = L.copy()
        np.minimum.at(L2, e[:, 0], m)
        np.minimum.at(L2, e[:, 1], m)
        L2 = L2[L2]
        if (L2 == L).all():
            break
        L = L2
    lab = L[t[:, 0]]
    u, i, c = np.unique(lab, return_inverse=True, return_counts=True)
    return lab, c[i]


def referencia(quien, A, hacia='min', dz=.004):
    """Marcas en 3D del modelo externo, simétricas y centradas en x=0."""
    dx = desplazar_x(quien)
    M = marcas(quien)
    y = []
    for n, x, z in M:
        b = n.replace('_2', '')                  # el borde del párpado se mide sobre la piel, no por el hueco del ojo
        bz = dz if b == 'menton' else .0011 if b in ('parp_sup', 'sup1', 'sup2') else -.0011 if b in ('parp_inf', 'inf1', 'inf2') else 0
        bx = np.sign(x) * (.0012 if b == 'ojo_ext' else -.0012 if b == 'ojo_int' else 0)
        h = A.ray_cast(Vector((x + dx + bx, -1, z + bz)), Vector((0, 1, 0)))
        y.append(h[0].y if h[0] else np.nan)
    d = dict((m[0], i) for i, m in enumerate(M))
    P = []
    for i, (n, x, z) in enumerate(M):
        par = d.get(n[:-2] if n.endswith('_2') else n + '_2', i)
        f = np.nanmax if hacia == 'max' else np.nanmin
        P.append((x, f([y[i], y[par]]), z + (dz if n == 'menton' else 0)))
    return np.array(P)


def referencia_mh(co, vis, dz=.004):
    """Índices de vértice de MakeHuman (sirven para cualquier cuerpo): el más cercano que esté en primer plano."""
    r = []
    c = np.flatnonzero(vis)
    for n, x, z in marcas('mh'):
        d = np.hypot(co[c, 0] - x, co[c, 2] - z - (dz if n == 'menton' else 0))
        y0 = co[c[d < .004], 1].min() if (d < .004).any() else co[c[np.argmin(d)], 1]
        r.append(int(c[np.argmin(d + .5 * np.maximum(0, co[c, 1] - y0 - .004))]))
    return r
