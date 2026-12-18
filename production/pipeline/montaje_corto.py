"""Montaje común de los cortos (desde U2_EP007): fotogramas 3D + voz + efectos + música con ducking + subtítulos
palabra a palabra (con cambios de broma y mensajes ocultos) + pregunta final para comentarios → MP4 720 × 1280.

Cada episodio tiene un montaje.py pequeño:
    import montaje_corto as M
    M.montar(dict(aqui=AQUI, id='U2_EP007', titulo='El puto mosquito', cambios={...}, ocultos=[...],
                  efectos=[M.E(t, 'sonido', dB, bucle=False, hasta=None), ...], musica='musica_comica', musica_db=-30,
                  pregunta=('¿Cuántos te han picado hoy?', 24.3)), modo)
Modos: subtitulos | mini | final   (fotogramas en render/<modo>/)
"""
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import montar as MO

FPS = 30
SON_DIRS = [MO.SONIDOS, MO.SONIDOS / 'extra']
FUENTE = 'C:/Windows/Fonts/arialbd.ttf'
FUENTE_GORDA = 'C:/Windows/Fonts/impact.ttf'
T_OCULTO = .45
E = lambda t, son, vol, **k: dict(t=round(float(t), 3), sonido=son, vol=vol, **k)


# --------------------------------------------------------------- audio
def sonido(aqui, nombre):
    for d in [aqui / 'audio' / 'efectos'] + SON_DIRS:
        for ext in ('.wav', '.mp3', '.mpeg', '.ogg'):
            if (d / f'{nombre}{ext}').exists():
                return MO.leer_audio(d / f'{nombre}{ext}')
    raise FileNotFoundError(nombre)


def fundido(x, ini=0., fin=0.):
    x = x.copy()
    a, b = int(ini * MO.SR), int(fin * MO.SR)
    if a:
        a = min(a, len(x))
        x[:a] *= np.linspace(0, 1, a)[:, None]
    if b:
        b = min(b, len(x))
        x[-b:] *= np.linspace(1, 0, b)[:, None]
    return x


BLK = .005                                        # bloques de 5 ms para envolventes


def envolvente_db(x, SR, blk=BLK):
    """RMS en dB por bloques de `blk` s (mono)."""
    b = max(int(blk * SR), 1)
    m = x.mean(1) if x.ndim == 2 else x
    nb = int(math.ceil(len(m) / b))
    p = np.pad(m, (0, nb * b - len(m)))
    return 20 * np.log10(np.sqrt((p.reshape(nb, b) ** 2).mean(1)) + 1e-9), b


def suavizar_db(d, ataque, suelta, blk=BLK):
    """Seguidor de envolvente: sube con `ataque` s, baja con `suelta` s."""
    ka, ks = math.exp(-blk / ataque), math.exp(-blk / suelta)
    out = np.empty_like(d)
    e = d[0]
    for i, v in enumerate(d):
        k = ka if v > e else ks
        e = k * e + (1 - k) * v
        out[i] = e
    return out


def a_muestras(g, b, n):
    return np.interp(np.arange(n), np.arange(len(g)) * b + b / 2, g).astype(np.float32)


def preparar_voz(voz, SR, objetivo=-16.):
    """Voz clara y pareja: quita graves, nivela (compresor 4:1) y la deja a `objetivo` dBFS RMS al hablar."""
    # paso alto ~90 Hz (un polo) para quitar retumbe
    a = math.exp(-2 * math.pi * 90 / SR)
    y = np.empty_like(voz)
    prev_x, prev_y = np.zeros(voz.shape[1]), np.zeros(voz.shape[1])
    # vectorizado por scipy no disponible: filtro en bloques con lfilter manual
    try:
        from scipy.signal import lfilter
        y = lfilter([1, -1], [1, -a], voz, axis=0).astype(np.float32)
    except Exception:
        for i in range(len(voz)):
            prev_y = a * (prev_y + voz[i] - prev_x)
            prev_x = voz[i]
            y[i] = prev_y
    d, b = envolvente_db(y, SR)
    habla = d > d.max() - 35
    nivel = 10 * np.log10(np.mean(10 ** (d[habla] / 10)) + 1e-12)
    y *= 10 ** ((-20 - nivel) / 20)                  # primero a −20 dB RMS
    d, b = envolvente_db(y, SR)
    env = suavizar_db(d, .004, .12)
    umbral, ratio = -24., 4.
    red = np.where(env > umbral, (env - umbral) * (1 - 1 / ratio), 0)
    # las sílabas flojas (entre −40 y el umbral) suben un poco: que no se pierdan los finales de frase
    sube = np.clip((umbral - env) * .35, 0, 5) * (env > -42)
    y *= a_muestras(10 ** ((sube - red) / 20), b, len(y))[:, None]
    d, b = envolvente_db(y, SR)
    habla = d > d.max() - 35
    nivel = 10 * np.log10(np.mean(10 ** (d[habla] / 10)) + 1e-12)
    y *= 10 ** ((objetivo - nivel) / 20)
    return limitar(y, SR, techo=.89)


def limitar(x, SR, techo=.95):
    """Limitador de picos (ataque 1 ms, suelta 80 ms): solo baja donde hace falta, nunca toda la mezcla."""
    b = max(int(.001 * SR), 1)
    nb = int(math.ceil(len(x) / b))
    p = np.pad(np.abs(x).max(1), (0, nb * b - len(x)))
    pico = p.reshape(nb, b).max(1)
    pico = np.maximum(pico, np.concatenate([pico[1:], pico[-1:]]))     # 1 bloque de anticipación
    g = np.minimum(1, techo / (pico + 1e-9))
    k = math.exp(-.001 / .08)
    for i in range(1, len(g)):
        g[i] = min(g[i], k * g[i - 1] + (1 - k))
    return x * a_muestras(g, b, len(x))[:, None]


def mezcla(cfg, dur):
    aqui, SR = cfg['aqui'], MO.SR
    n = int(round(dur * SR))
    mix = np.zeros((n, 2), np.float32)
    voz = MO.leer_audio(next(p for p in sorted((aqui / 'audio').glob('voz.*'))))
    voz = preparar_voz(voz[:n], SR, cfg.get('voz_db', -16.))
    v0 = int(cfg.get('voz_t', 0) * SR)
    pista_voz = np.zeros((n, 2), np.float32)
    pista_voz[v0:v0 + len(voz)] = voz[:n - v0]
    # ducking: cuánto se está hablando (0–1), sube rápido y suelta despacio
    d, b = envolvente_db(pista_voz, SR)
    hab = np.clip((suavizar_db(d, .03, .35) + 42) / 14, 0, 1)
    habla = a_muestras(hab, b, n)
    fondo = np.zeros((n, 2), np.float32)            # efectos en bucle y ambientes: bajan más
    golpes = np.zeros((n, 2), np.float32)           # efectos puntuales: bajan poco
    for e in cfg['efectos']:
        x = sonido(aqui, e['sonido']) * 10 ** (e['vol'] / 20)
        if e.get('vel'):
            idx = np.arange(0, len(x) - 1, e['vel'])
            x = np.stack([np.interp(idx, np.arange(len(x)), x[:, c]) for c in range(2)], 1).astype(np.float32)
        t0 = e['t'] - (len(x) / SR * .45 if e['sonido'].startswith('whoosh') else 0)
        s0 = max(int(t0 * SR), 0)
        if s0 >= n:
            continue
        if e.get('bucle'):
            x = np.tile(x, (int(math.ceil((n - s0) / len(x))) + 1, 1))
        seg = x[:n - s0]
        if e.get('hasta'):
            seg = fundido(seg[:max(int((e['hasta'] - t0) * SR), 1)], fin=min(.25, (e['hasta'] - t0) / 2))
        if e.get('bucle'):
            seg = fundido(seg, ini=.05)
        if e.get('pan') is not None:
            p = e['pan']
            seg = seg * np.array([min(1, 1 - p), min(1, 1 + p)], np.float32)
        (fondo if e.get('bucle') or e.get('fondo') or e.get('hasta') else golpes)[s0:s0 + len(seg)] += seg
    # bajo la voz: ambientes −9 dB, efectos −4 dB, música −10 dB; en los silencios vuelven a su nivel
    mix += fondo * (1 - .65 * habla)[:, None]
    mix += limitar(golpes, SR, .8) * (1 - .37 * habla)[:, None]
    if cfg.get('musica'):
        m = sonido(aqui, cfg['musica'])
        t_m0, t_m1 = cfg.get('musica_t', (0, dur))
        a, b = int(t_m0 * SR), min(int(t_m1 * SR), n)
        m = np.tile(m, (int(math.ceil((b - a) / len(m))) + 1, 1))[:b - a]
        m = m / (np.sqrt(np.mean(m ** 2)) + 1e-6) * 10 ** (cfg.get('musica_db', -30) / 20)
        mix[a:b] += fundido(m * (1 - .68 * habla[a:b])[:, None], ini=.3, fin=cfg.get('musica_fin', .4))
    mix += pista_voz
    return limitar(mix, SR, .95).astype(np.float32)


def informe_mezcla(cfg, dur):
    """Comprueba que la voz domine: dB de voz y de lo demás en los tramos con habla."""
    SR = MO.SR
    total = mezcla(cfg, dur)
    n = len(total)
    voz = MO.leer_audio(next(p for p in sorted((cfg['aqui'] / 'audio').glob('voz.*'))))
    voz = preparar_voz(voz[:n], SR, cfg.get('voz_db', -16.))
    v0 = int(cfg.get('voz_t', 0) * SR)
    pv = np.zeros((n, 2), np.float32)
    pv[v0:v0 + len(voz)] = voz[:n - v0]
    resto = total - pv
    dv, _ = envolvente_db(pv, SR, .05)
    dr, _ = envolvente_db(resto, SR, .05)
    h = dv > dv.max() - 30
    peor = np.sort((dv - dr)[h])
    print(f'voz {10 * np.log10(np.mean(10 ** (dv[h] / 10))):.1f} dB · resto bajo la voz {10 * np.log10(np.mean(10 ** (dr[h] / 10))):.1f} dB · '
          f'margen mediano {np.median(dv[h] - dr[h]):.1f} dB · peor 5 % {peor[int(len(peor) * .05)]:.1f} dB · pico {np.abs(total).max():.2f}')
    return dv, dr, h


# --------------------------------------------------------------- subtítulos
def lineas_de(cfg, dur):
    crudo = json.loads((cfg['aqui'] / 'palabras.json').read_text(encoding='utf-8'))
    pal = crudo['palabras'] if isinstance(crudo, dict) else [(w['start'], w['end'], w['word']) for w in crudo]
    v0 = cfg.get('voz_t', 0)
    pal = [(a + v0, b + v0, w) for a, b, w in pal]
    out, cambio = [], []
    usados = set()
    # cada cambio va a la palabra que empieza más cerca de su hora (hasta 0,4 s): sobrevive a una voz regrabada
    por_palabra = {}
    for t, v in cfg.get('cambios', {}).items():
        k_ = min(range(len(pal)), key=lambda i: abs(pal[i][0] - t))
        if abs(pal[k_][0] - t) < .4:
            por_palabra[k_] = v
    for k, (a, b, w) in enumerate(pal):
        limpio = re.sub(r'[.,;:¿?¡!…"«»“”]', '', w).lower()
        c = por_palabra.get(k)
        if c:
            usados.add(c)
            limpio = c
        sig = pal[k + 1][0] if k + 1 < len(pal) else dur
        fin = min(max(b, a + .18), sig if sig - a > .02 else a + .18, dur)   # nunca solapar con la siguiente (antes, palabras a <0,1 s salían encima: EP024 «que te»)
        if limpio:
            out.append([round(a, 3), round(fin, 3), limpio])
            cambio.append(bool(c))
    falta = set(cfg.get('cambios', {}).values()) - usados
    assert not falta, f'cambios sin palabra: {falta}'
    return out, cambio


def letrero(texto, tam, relleno, contorno, ancho_c, sombra=None, fuente=FUENTE):
    f = ImageFont.truetype(fuente, int(tam * MO.W))
    d0 = ImageDraw.Draw(Image.new('L', (1, 1)))
    l, t, r, b = d0.multiline_textbbox((0, 0), texto, font=f, stroke_width=ancho_c, align='center')
    pad = 30
    im = Image.new('RGBA', (r - l + 2 * pad, b - t + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    o = (pad - l, pad - t)
    if sombra:
        dx, dy, col = sombra
        d.multiline_text((o[0] + dx, o[1] + dy), texto, font=f, fill=col, stroke_width=ancho_c, stroke_fill=col, align='center')
    d.multiline_text(o, texto, font=f, fill=relleno, stroke_width=ancho_c, stroke_fill=contorno, align='center')
    return im


def sprite_palabra(texto, cambio, simple=False):
    if simple:      # estilo «normalito» (pedido 2026-12-08): blanco, contorno negro fino, sombra suave, sin colores
        return letrero(texto, .066, (255, 255, 255, 255), (0, 0, 0, 255), 4, (0, 3, (0, 0, 0, 150)))
    if cambio:
        return letrero(texto, .080, (255, 232, 30, 255), (10, 8, 8, 255), 7, (5, 7, (225, 30, 45, 255)), FUENTE_GORDA)
    return letrero(texto, .074, (255, 255, 255, 255), (12, 10, 10, 255), 6, (4, 6, (120, 60, 230, 200)))


def poner_sub(im, sp, t, a, k, cambio, y=.70, simple=False):
    W, H = MO.W, MO.H
    if simple:      # sin rebote ni giro: la palabra aparece y se va
        im.paste(sp, (int(W / 2 - sp.width / 2), int(y * H - sp.height / 2)), sp)
        return
    u = min((t - a) * FPS / 4, 1)
    rebote = 1 + .28 * math.sin(math.pi * min(u * 1.35, 1)) * (1 - u * .5) if u < 1 else 1
    esc = (.55 + .45 * (1 - (1 - u) ** 3)) * rebote * (1.12 if cambio else 1)
    giro = ((k * 37) % 9 - 4) * .9
    dx = dy = 0
    if cambio:
        giro += 5 * math.sin(t * 38)
        dx, dy = int(4 * math.sin(t * 51)), int(3 * math.cos(t * 43))
    s = sp.resize((max(int(sp.width * esc), 1), max(int(sp.height * esc), 1)), Image.BICUBIC).rotate(giro, Image.BICUBIC, expand=True)
    im.paste(s, (int(W / 2 - s.width / 2) + dx, int(y * H - s.height / 2) + dy), s)


def poner_oculto(im, sp, x, y, giro):
    s = sp.rotate(giro, Image.BICUBIC, expand=True)
    im.paste(s, (int(x * MO.W - s.width / 2), int(y * MO.H - s.height / 2)), s)


def sprite_pregunta(texto):
    """Cartel para comentar: caja amarilla con texto negro y flecha hacia abajo."""
    f = ImageFont.truetype(FUENTE_GORDA, int(.066 * MO.W))
    d0 = ImageDraw.Draw(Image.new('L', (1, 1)))
    l, t, r, b = d0.multiline_textbbox((0, 0), texto, font=f, align='center')
    w, h = int(r - l + 70), int(b - t + 56)
    im = Image.new('RGBA', (w + 20, h + 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((14, 14, w + 14, h + 14), 26, fill=(20, 16, 16, 230))
    d.rounded_rectangle((6, 6, w + 6, h + 6), 26, fill=(255, 222, 40, 255), outline=(20, 16, 16, 255), width=5)
    d.multiline_text((6 + 35 - l, 6 + 28 - t), texto, font=f, fill=(20, 16, 16, 255), align='center')
    cx = w / 2 + 6
    d.polygon([(cx - 34, h + 22), (cx + 34, h + 22), (cx, h + 80)], fill=(255, 222, 40, 255), outline=(20, 16, 16, 255), width=5)
    d.text((cx - 72, h + 30), 'COMENTA', font=ImageFont.truetype(FUENTE_GORDA, int(.034 * MO.W)), fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0, 255), anchor='rm')
    return im


def poner_pregunta(im, sp, t, t0, y=.30):
    u = min((t - t0) * FPS / 6, 1)
    esc = (.4 + .6 * (1 - (1 - u) ** 3)) * (1 + .18 * math.sin(math.pi * min(u * 1.3, 1)) if u < 1 else 1)
    esc *= 1 + .025 * math.sin((t - t0) * 7)
    s = sp.resize((max(int(sp.width * esc), 1), max(int(sp.height * esc), 1)), Image.BICUBIC).rotate(-3 + 2 * math.sin((t - t0) * 5), Image.BICUBIC, expand=True)
    im.paste(s, (int(MO.W / 2 - s.width / 2), int(y * MO.H - s.height / 2)), s)


def sprite_etiqueta(texto):
    """Rótulo de dato (tanda 2): placa oscura apagada, texto blanco roto, filete ocre."""
    f = ImageFont.truetype(FUENTE, int(.040 * MO.W))
    d0 = ImageDraw.Draw(Image.new('L', (1, 1)))
    l, t, r, b = d0.multiline_textbbox((0, 0), texto, font=f, align='center')
    w, h = int(r - l + 44), int(b - t + 30)
    im = Image.new('RGBA', (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((4, 4, w + 4, h + 4), 10, fill=(22, 22, 24, 205))
    d.rectangle((4, h - 1, w + 4, h + 4), fill=(176, 140, 72, 230))
    d.multiline_text((4 + 22 - l, 4 + 13 - t), texto, font=f, fill=(232, 228, 218, 255), align='center')
    return im


def poner_etiqueta(im, sp, t, t0, t1, x, y):
    a = min(1, (t - t0) / .15, (t1 - t) / .15)
    if a <= 0:
        return
    s = sp.copy()
    if a < 1:
        s.putalpha(s.getchannel('A').point(lambda v: int(v * a)))
    dx = int((1 - a) * -30)
    im.paste(s, (int(x * MO.W - s.width / 2) + dx, int(y * MO.H - s.height / 2)), s)


def sprite_movil(ruta, alto=.74):
    """Pantalla de móvil a pantalla completa (tanda 2): la imagen con esquinas redondas, bisel oscuro y sombra."""
    from PIL import ImageFilter
    scr = Image.open(ruta).convert('RGB')
    h = int(alto * MO.H)
    w = int(scr.width * h / scr.height)
    scr = scr.resize((w, h), Image.LANCZOS)
    b, r = 16, 46
    im = Image.new('RGBA', (w + 2 * b + 40, h + 2 * b + 40), (0, 0, 0, 0))
    sombra = Image.new('L', im.size, 0)
    ImageDraw.Draw(sombra).rounded_rectangle((28, 34, w + 2 * b + 28, h + 2 * b + 34), r + b, fill=150)
    im.putalpha(sombra.filter(ImageFilter.GaussianBlur(14)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, w + 2 * b + 20, h + 2 * b + 20), r + b, fill=(14, 14, 16, 255), outline=(60, 60, 66, 255), width=3)
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    im.paste(scr, (20 + b, 20 + b), m)
    return im


def fondo_movil(im):
    from PIL import ImageFilter, ImageEnhance
    return ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(9))).enhance(.45)


def poner_movil(im, sp, t, t0, op):
    """op: pop (bool, entrada con rebote), zoom (cx, cy, z, ta, tb) acerca el punto (cx, cy) de la pantalla, giro."""
    W, H = MO.W, MO.H
    esc, giro = 1., op.get('giro', -2.)
    if op.get('pop', True):
        u = min((t - t0) * FPS / 7, 1)
        esc = .86 + .14 * (1 - (1 - u) ** 3)
    cx, cy = .5, .5
    if op.get('zoom'):
        zx, zy, z, ta, tb = op['zoom']
        u = sua((t - ta) / max(tb - ta, 1e-3))
        esc *= 1 + (z - 1) * u
        cx, cy = .5 + (zx - .5) * u, .5 + (zy - .5) * u
    s = sp.resize((max(int(sp.width * esc), 1), max(int(sp.height * esc), 1)), Image.BICUBIC)
    if giro:
        s = s.rotate(giro, Image.BICUBIC, expand=True)
    x = int(W / 2 - cx * s.width)
    y = int(H * .45 - cy * s.height)
    im.paste(s, (x, y), s)


sua = lambda u: (lambda x: x * x * (3 - 2 * x))(min(1., max(0., u)))


# --------------------------------------------------------------- vídeo
def graduar(im, g):
    """Corrección de color suave (pedida 2026-12-08: que no queme los ojos). g = dict(exp, contraste, sat, techo).
    Baja la exposición, sube un poco el contraste alrededor de los medios, desatura y comprime las altas luces."""
    x = np.asarray(im, dtype=np.float32) / 255.
    x = x * g.get('exp', .88)
    c = g.get('contraste', 1.10)
    x = (x - .42) * c + .42
    lum = (x * np.array([.2126, .7152, .0722], np.float32)).sum(-1, keepdims=True)
    x = lum + (x - lum) * g.get('sat', .85)
    techo = g.get('techo', .80)                            # por encima de «techo» las luces se comprimen hacia 0,95
    alto = x > techo
    x = np.where(alto, techo + (.95 - techo) * (1 - np.exp(-(x - techo) / (.95 - techo))), x)
    return Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8))


def montar(cfg, modo='subtitulos'):
    import av
    aqui = cfg['aqui'] = Path(cfg['aqui'])
    if modo == 'mezcla':                         # solo el audio: informe + WAV para escuchar/comprobar
        import wave
        dur = cfg.get('dur', 25)
        informe_mezcla(cfg, dur)
        x = np.clip(mezcla(cfg, dur), -1, 1)
        (aqui / 'Previews').mkdir(exist_ok=True)
        with wave.open(str(aqui / 'Previews' / 'mezcla.wav'), 'w') as w:
            w.setnchannels(2), w.setsampwidth(2), w.setframerate(MO.SR)
            w.writeframes((x * 32767).astype('<i2').tobytes())
        return
    cuadros = sorted((aqui / 'render' / modo).glob('*.png')) if modo != 'subtitulos' else []
    if len(cuadros) > 2:  # el fotograma 1 sale con el rig sin hornear (pose de reposo): se repite el 2
        cuadros[0] = cuadros[1]
    n = len(cuadros) or int(cfg.get('dur', 25) * FPS)
    dur = n / FPS
    lineas, es_c = lineas_de(cfg, dur)
    MO.srt([tuple(x) for x in lineas], aqui / 'subtitulos_montaje.srt')
    (aqui / 'plan.json').write_text(json.dumps(dict(id=cfg['id'], titulo=cfg['titulo'], lineas=lineas, efectos=cfg['efectos'],
                                                    cambios={str(k): v for k, v in cfg.get('cambios', {}).items()}, ocultos=cfg.get('ocultos', []),
                                                    pregunta=cfg.get('pregunta')), ensure_ascii=False, indent=1), encoding='utf-8')
    if modo == 'subtitulos':
        print(f'SUBTÍTULOS: {len(lineas)} palabras; cambios: {list(cfg.get("cambios", {}).values())}')
        return
    sprites = [sprite_palabra(x[2], c, cfg.get('sub_simple', False)) for x, c in zip(lineas, es_c)]
    ocultos = [(t0, letrero(txt, tam * 1.05, (*col, 255), (10, 10, 10, 240), 4), x, y, g) for t0, txt, x, y, col, g, tam in cfg.get('ocultos', [])]
    preg = cfg.get('pregunta')
    sp_preg = sprite_pregunta(preg[0]) if preg else None
    etiquetas = [(t0, t1, sprite_etiqueta(txt), x, y) for t0, t1, txt, x, y in cfg.get('etiquetas', [])]
    _sp = {}
    moviles = [(t0, t1, _sp.setdefault(str(r), sprite_movil(aqui / r)), op) for t0, t1, r, op in cfg.get('moviles', [])]
    audio = mezcla(cfg, dur)
    nombre = re.sub(r'[<>:"/\\|?*]', '', cfg['titulo'])          # Windows no admite ? : * … en el nombre
    salida = (aqui / 'Video' / f'{cfg["id"]} - {nombre}.mp4') if modo == 'final' else (aqui / 'Previews' / f'{cfg["id"]}_{modo}.mp4')
    salida.parent.mkdir(exist_ok=True)
    W, H = MO.W, MO.H
    sub_y = cfg.get('sub_y', .70)
    extra = cfg.get('sobre')                      # función opcional (im, t) → im para efectos 2D (destellos, viñetas)
    with av.open(str(salida), 'w') as out:
        vs = out.add_stream('libx264', rate=FPS)
        vs.width, vs.height, vs.pix_fmt = W, H, 'yuv420p'
        vs.options = {'crf': '19' if modo == 'final' else '23', 'preset': 'medium', 'movflags': '+faststart'}
        aus = out.add_stream('aac', rate=MO.SR)
        aus.layout = 'stereo'
        aus.bit_rate = 192000
        for k, ruta in enumerate(cuadros):
            im = Image.open(ruta).convert('RGB')
            if im.size != (W, H):
                im = im.resize((W, H), Image.BICUBIC)
            t = k / FPS
            if cfg.get('grado'):
                im = graduar(im, cfg['grado'])
            if extra:
                im = extra(im, t)
            mv = [(t0, sp, op) for t0, t1, sp, op in moviles if t0 <= t < t1]
            if mv:
                im = fondo_movil(im)
                poner_movil(im, mv[0][1], t, mv[0][0], mv[0][2])
            for t0, t1, sp, x, y in etiquetas:
                if t0 <= t < t1:
                    poner_etiqueta(im, sp, t, t0, t1, x, y)
            for t0, sp, x, y, g in ocultos:
                if t0 <= t < t0 + T_OCULTO:
                    poner_oculto(im, sp, x, y, g)
            for i, ((a, b, _), sp) in enumerate(zip(lineas, sprites)):
                if a <= t < b:
                    poner_sub(im, sp, t, a, i, es_c[i], (sub_y(t) if callable(sub_y) else sub_y), cfg.get('sub_simple', False))
            if preg and t >= preg[1]:
                poner_pregunta(im, sp_preg, t, preg[1], preg[2] if len(preg) > 2 else .30)
            for p in vs.encode(av.VideoFrame.from_image(im)):
                out.mux(p)
        for p in vs.encode():
            out.mux(p)
        for k in range(0, len(audio), 1024):
            af = av.AudioFrame.from_ndarray(np.ascontiguousarray(audio[k:k + 1024].T), format='fltp', layout='stereo')
            af.sample_rate, af.pts = MO.SR, k
            for p in aus.encode(af):
                out.mux(p)
        for p in aus.encode():
            out.mux(p)
    print(f'MONTAJE {salida.name}: {n} fotogramas, {dur:.2f} s, {salida.stat().st_size / 1e6:.1f} MB', flush=True)
    return salida
