"""Etapa 6 · Transcripción con tiempos por palabra (faster-whisper, Python externo).

  $env:PYTHONPATH = '<raíz>\\Herramientas\\Entorno_ASR\\speech'
  & $py Scripts/asr.py <carpeta_episodio>

Lee <ep>/audio/voz.(mp3|wav), escribe <ep>/palabras.json = {"duracion": s, "palabras": [[ini, fin, "palabra"], …]}.
Si existe <ep>/guion.txt corrige la ortografía de las palabras reconocidas contra el guion (alineación
por diferencias: se conservan los tiempos del ASR y se toman las palabras escritas del guion).
"""
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

import av
import numpy as np

RAIZ = Path(__file__).resolve().parents[3]                 # Base/Scripts → Universo 2 → raíz
ASR = RAIZ / 'Herramientas' / 'Entorno_ASR'


def audio_de(ep):
    return next(p for p in sorted((ep / 'audio').glob('voz.*')) if p.suffix.lower() in ('.mp3', '.wav', '.m4a', '.ogg'))


def leer_mono16k(ruta):
    with av.open(str(ruta)) as src:
        rs = av.AudioResampler(format='fltp', layout='mono', rate=16000)
        partes = [x.to_ndarray().ravel() for f in src.decode(audio=0) for x in rs.resample(f)]
        partes += [x.to_ndarray().ravel() for x in rs.resample(None)]
    return np.concatenate(partes)


def norm(p):
    p = ''.join(c for c in unicodedata.normalize('NFD', p.lower()) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9ñ]', '', p)


def corregir(palabras, guion):
    escritas = guion.split()
    a = [norm(w[2]) for w in palabras]
    b = [norm(w) for w in escritas]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    out = []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal' or (op == 'replace' and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                ini, fin, _ = palabras[i1 + k]
                out.append([ini, fin, escritas[j1 + k]])
        elif op == 'replace':
            # n palabras del ASR ↔ m del guion: se reparte el tiempo total
            ini, fin = palabras[i1][0], palabras[i2 - 1][1]
            m = j2 - j1
            for k in range(m):
                out.append([ini + (fin - ini) * k / m, ini + (fin - ini) * (k + 1) / m, escritas[j1 + k]])
        elif op == 'delete':
            out.extend(palabras[i1:i2])
        # 'insert' (palabras del guion que el ASR no oyó) se descartan: no tienen tiempo
    print(f'GUION: {sm.ratio()*100:.0f} % de coincidencia', flush=True)
    return out


if __name__ == '__main__':
    ep = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(ASR / 'speech'))
    from faster_whisper import WhisperModel
    señal = leer_mono16k(audio_de(ep))
    modelo = WhisperModel(str(next((ASR / 'models').rglob('model.bin')).parent), device='cpu',
                          compute_type='int8', cpu_threads=4)
    guion_txt = (ep / 'guion.txt').read_text(encoding='utf-8-sig') if (ep / 'guion.txt').exists() else ''
    segs, _ = modelo.transcribe(señal, language='es', word_timestamps=True, beam_size=5,
                                vad_filter=False, condition_on_previous_text=False)
    palabras = [[round(w.start, 3), round(w.end, 3), w.word.strip()] for s in segs for w in s.words]
    if guion_txt:
        # quitar marcas de personaje tipo «VERA:» del guion antes de alinear
        limpio = re.sub(r'^\s*[A-ZÁÉÍÓÚÑ ]{2,}:\s*', '', guion_txt, flags=re.M)
        palabras = corregir(palabras, limpio)
    # el reconocimiento a veces alarga una palabra corta («Y», «a») con el silencio previo: se recorta
    for w in palabras:
        if len(re.sub(r'\W', '', w[2])) <= 2 and w[1] - w[0] > .45:
            w[0] = round(w[1] - .2, 3)
    dur = len(señal) / 16000
    (ep / 'palabras.json').write_text(json.dumps({'duracion': round(dur, 3), 'palabras': palabras},
                                                 ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'ASR {len(palabras)} palabras, {dur:.2f} s', flush=True)
    print(' '.join(p[2] for p in palabras))
