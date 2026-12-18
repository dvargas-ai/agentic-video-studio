"""Auditoría de un MP4 de episodio (Python externo, PyAV): formato, duración, audio y láminas por toma.

  & $py Scripts/auditar_video.py <carpeta_ep> <video.mp4>
Escribe <ep>/revision/auditoria_*.jpg (inicio · mitad · final de cada toma) y un resumen por pantalla.
"""
import json
import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw

ep, video = Path(sys.argv[1]), Path(sys.argv[2])
tomas = json.loads((ep / 'tomas.json').read_text(encoding='utf-8'))
c = av.open(str(video))
vs = c.streams.video[0]
fps = float(vs.average_rate)
frames = [f.to_image() for f in c.decode(vs)]
c.close()
c = av.open(str(video))
aus = c.streams.audio[0]
muestras = np.concatenate([f.to_ndarray().mean(0) for f in c.decode(aus)])
sr = aus.rate
c.close()
pico = 20 * np.log10(np.abs(muestras).max() + 1e-9)
print(f'VIDEO {vs.codec_context.name} {vs.codec_context.width}x{vs.codec_context.height} {fps:.2f} fps, '
      f'{len(frames)} fotogramas = {len(frames)/fps:.3f} s')
print(f'AUDIO {aus.codec_context.name} {sr} Hz, {len(muestras)/sr:.3f} s, pico {pico:.1f} dBFS')
celdas = []
for k, t in enumerate(tomas):
    for etiqueta, s in (('ini', t['ini'] + .07), ('mitad', (t['ini'] + t['fin']) / 2), ('fin', t['fin'] - .07)):
        i = min(max(int(round(s * fps)), 0), len(frames) - 1)
        celdas.append((f"{t['camara'].split(' · ')[-1]} {etiqueta} {s:.2f}s", frames[i].resize((240, 427))))
por_hoja = 27
for h in range(0, len(celdas), por_hoja):
    grupo = celdas[h:h + por_hoja]
    cols = 9
    filas = (len(grupo) + cols - 1) // cols
    o = Image.new('RGB', (cols * 240, filas * 445), 'white')
    d = ImageDraw.Draw(o)
    for j, (txt, im) in enumerate(grupo):
        x, y = (j % cols) * 240, (j // cols) * 445
        o.paste(im, (x, y + 18))
        d.text((x + 3, y + 3), txt, fill='black')
    out = ep / 'revision' / f'auditoria_{h // por_hoja + 1}.jpg'
    o.save(out, quality=85)
    print('LAMINA', out.name)
