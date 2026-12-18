"""Encaja una voz regrabada en los tiempos de la anterior, frase a frase, sin tocar la animación.

    python recolocar_voz.py <carpeta episodio> <voz_nueva.wav> [--conservar t0-t1,...]

El narrador no sale en cámara, así que basta con que cada frase empiece donde empezaba la vieja:
- reconoce las palabras de la voz nueva (faster-whisper) y las alinea con las de palabras.json;
- corta la voz nueva por las frases de la vieja (pausas > 0,22 s) y pone cada una a su hora;
- si una frase no cabe hasta la siguiente, la acelera un poco (WSOLA, sin cambiar el tono; máx. 18 %);
- `--conservar` copia tal cual tramos de la voz vieja (p. ej. otro personaje que no se regrabó).
Guarda la voz vieja como audio/voz_v1.wav y escribe audio/voz.wav. Después: asr para palabras.json.
"""
import difflib
import json
import re
import sys
import unicodedata
import wave
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import montar as MO

SR = MO.SR


def norm(p):
    p = unicodedata.normalize('NFD', p.lower())
    return re.sub(r'[^a-z0-9ñ]', '', ''.join(c for c in p if unicodedata.category(c) != 'Mn'))


def frases(pal, hueco=.22):
    out, cur = [], []
    for i, w in enumerate(pal):
        if cur and w[0] - pal[i - 1][1] > hueco:
            out.append(cur)
            cur = []
        cur.append(i)
    return out + [cur]


def wsola(x, factor, win=.04):
    """Acorta (factor < 1) o alarga sin cambiar el tono. x: (n, 2)."""
    if abs(factor - 1) < .01:
        return x
    N = int(win * SR)
    H = N // 2
    tol = N // 4
    w = np.hanning(N).astype(np.float32)[:, None]
    n_out = int(len(x) * factor)
    y = np.zeros((n_out + N, x.shape[1]), np.float32)
    norma = np.zeros((n_out + N, 1), np.float32)
    pos_in = 0
    prev = None
    for o in range(0, n_out, H):
        c = int(o / factor)
        if prev is not None:
            ref = x[prev + H: prev + H + N].mean(1)
            if len(ref) == N:
                lo, hi = max(c - tol, 0), min(c + tol, len(x) - N)
                if hi > lo:
                    best, bv = c, -1e9
                    for d in range(lo, hi, 4):
                        v = float(np.dot(ref, x[d:d + N].mean(1)))
                        if v > bv:
                            best, bv = d, v
                    c = best
        c = min(max(c, 0), max(len(x) - N, 0))
        seg = x[c:c + N]
        if len(seg) < N:
            break
        y[o:o + N] += seg * w
        norma[o:o + N] += w
        prev = c
    return (y / np.maximum(norma, 1e-3))[:n_out]


def palabras_de(audio):
    from faster_whisper import WhisperModel
    asr = Path(next(p for p in AQUI.parents if (p / 'Herramientas' / 'Entorno_ASR').exists()) / 'Herramientas' / 'Entorno_ASR')
    m = WhisperModel(str(next((asr / 'models').rglob('model.bin')).parent), device='cpu', compute_type='int8', cpu_threads=4)
    mono = audio.mean(1)
    idx = np.arange(0, len(mono), SR / 16000)
    m16 = np.interp(idx, np.arange(len(mono)), mono).astype(np.float32)
    segs, _ = m.transcribe(m16, language='es', word_timestamps=True, beam_size=5, vad_filter=False, condition_on_previous_text=False)
    return [(w.start, w.end, w.word.strip()) for s in segs for w in s.words]


def corte_entre(x, a, b):
    """Punto más silencioso entre a y b (s): el corte que comparten dos frases seguidas, para no duplicar ni perder sílabas."""
    if b - a < .03:
        return (a + b) / 2
    i0, i1 = max(int(a * SR), 0), min(int(b * SR), len(x))
    e = np.convolve(np.abs(x[i0:i1].mean(1)), np.ones(96) / 96, 'same')
    return (i0 + int(np.argmin(e))) / SR


def borde_silencioso(x, t, lado, busca=.08):
    """Mueve el corte t (s) al punto más silencioso cercano (lado −1: antes, +1: después)."""
    a, b = (t - busca, t) if lado < 0 else (t, t + busca)
    i0, i1 = max(int(a * SR), 0), min(int(b * SR), len(x))
    if i1 - i0 < 64:
        return t
    e = np.convolve(np.abs(x[i0:i1].mean(1)), np.ones(64) / 64, 'same')
    return (i0 + int(np.argmin(e))) / SR


def main():
    ep = Path(sys.argv[1]).resolve()
    nueva = MO.leer_audio(Path(sys.argv[2]))
    conservar = []
    if '--conservar' in sys.argv:
        for r in sys.argv[sys.argv.index('--conservar') + 1].split(','):
            a, b = r.split('-')
            conservar.append((float(a), float(b)))
    crudo = json.loads((ep / 'palabras.json').read_text(encoding='utf-8'))
    vieja_pal = [tuple(p) for p in (crudo['palabras'] if isinstance(crudo, dict) else crudo)]
    vieja_pal = [p for p in vieja_pal if not any(a <= p[0] < b for a, b in conservar)]
    voz_vieja_ruta = ep / 'audio' / 'voz.wav'
    respaldo = ep / 'audio' / 'voz_v1.wav'
    if not respaldo.exists():
        respaldo.write_bytes(voz_vieja_ruta.read_bytes())
    vieja = MO.leer_audio(respaldo)
    nueva_pal = palabras_de(nueva)
    A = [norm(w) for _, _, w in vieja_pal]
    B = [norm(w) for _, _, w in nueva_pal]
    sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
    mapa = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            mapa[blk.a + k] = blk.b + k
    print(f'alineadas {len(mapa)}/{len(A)} palabras · nueva: {" ".join(w for _, _, w in nueva_pal)}')
    largo = max(len(vieja), int((max(p[1] for p in vieja_pal) + 1.5) * SR))
    out = np.zeros((largo, 2), np.float32)
    F = frases(vieja_pal)
    usados_b = []
    fin_prev = 0.
    BB = {}
    for fi, f in enumerate(F):
        ia = [i for i in f if i in mapa]
        if ia:
            BB[fi] = [mapa[ia[0]] - (ia[0] - f[0]), mapa[ia[-1]] + (f[-1] - ia[-1])]
    for fi in BB:  # palabras nuevas sueltas entre esta frase y la siguiente (p. ej. «Zule» oído como «su le») van con esta
        if fi + 1 in BB:
            BB[fi][1] = max(BB[fi][1], BB[fi + 1][0] - 1)
        BB[fi] = [max(BB[fi][0], 0), min(BB[fi][1], len(nueva_pal) - 1)]
    CORTE = {}
    for fi in BB:
        if fi + 1 in BB:
            a, b = nueva_pal[BB[fi][1]][1], nueva_pal[BB[fi + 1][0]][0]
            CORTE[fi] = corte_entre(nueva, min(a, b) - .03, max(a, b) + .03)
    for fi, f in enumerate(F):
        ia = [i for i in f if i in mapa]
        if not ia:
            print(f'  ¡frase sin alinear! «{" ".join(vieja_pal[i][2] for i in f)}» → se deja la vieja')
            a, b = vieja_pal[f[0]][0] - .05, vieja_pal[f[-1]][1] + .08
            out[int(a * SR):int(b * SR)] += vieja[int(a * SR):int(b * SR)]
            continue
        # la frase nueva va desde la palabra alineada de la primera vieja hasta la de la última (incluidas las intermedias)
        b0, b1 = BB[fi]
        t0 = CORTE[fi - 1] if fi - 1 in CORTE else borde_silencioso(nueva, max(nueva_pal[b0][0] - .04, 0), -1)
        t1 = CORTE[fi] if fi in CORTE else borde_silencioso(nueva, nueva_pal[b1][1] + .05, +1)
        seg = nueva[int(t0 * SR):int(t1 * SR)].copy()
        # pequeños fundidos para no dar clics
        nf = min(int(.012 * SR), len(seg) // 4)
        if nf:
            seg[:nf] *= np.linspace(0, 1, nf)[:, None]
            seg[-nf:] *= np.linspace(1, 0, nf)[:, None]
        inicio = vieja_pal[f[0]][0] - (nueva_pal[b0][0] - t0)
        if inicio < fin_prev + .03:  # la anterior aún pisaba: esta se retrasa lo justo
            print(f'  frase {fi + 1}: retraso {fin_prev + .03 - inicio:.2f}s para no pisar')
            inicio = fin_prev + .03
        limite = (vieja_pal[F[fi + 1][0]][0] - .05) if fi + 1 < len(F) else largo / SR
        hueco = limite - inicio
        dur = len(seg) / SR
        if dur > hueco:
            factor = max(hueco / dur, .82)
            seg = wsola(seg, factor)
            print(f'  frase {fi + 1}: {dur:.2f}s en hueco {hueco:.2f}s → acelero {1 / factor:.2f}×' + (' (sigue pisando)' if hueco / dur < .82 else ''))
        i0 = int(max(inicio, 0) * SR)
        out[i0:i0 + len(seg)] += seg[:len(out) - i0]
        fin_prev = max(inicio, 0) + len(seg) / SR
        usados_b.append((b0, b1))
        print(f'  {vieja_pal[f[0]][0]:6.2f}s «{" ".join(nueva_pal[k][2] for k in range(b0, b1 + 1))}» ({dur:.2f}s, hueco {hueco:.2f}s)')
    for a, b in conservar:
        out[int(a * SR):int(b * SR)] = vieja[int(a * SR):int(b * SR)]
    out = np.clip(out, -1, 1)
    with wave.open(str(voz_vieja_ruta), 'w') as w:
        w.setnchannels(2), w.setsampwidth(2), w.setframerate(SR)
        w.writeframes((out * 32767).astype('<i2').tobytes())
    print(f'GUARDADA {voz_vieja_ruta} ({len(out) / SR:.2f} s); respaldo {respaldo.name}')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
