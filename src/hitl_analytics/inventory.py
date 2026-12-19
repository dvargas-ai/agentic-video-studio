"""Inventario local de producción: videos máster y ejecuciones de Blender leídas de sus logs.

Necesita el proyecto de producción (config.II_ROOT). El resultado se escribe en los CSV procesados,
así que el resto del pipeline (validación, SQLite, análisis) funciona sin él."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import tables
from .catalog import load_episodes
from .config import CHANNEL, II_ROOT, RAW
from .ingest import iso

CORTO = dict(render_engine="EEVEE", render_device="GPU", render_samples=16, render_width=720, render_height=1280,
             render_source_ref="Universo 2/Base/Scripts/corto.py configurar(muestras=16) + perfil_eevee.py; "
                               "720×1280 al 100 %")
# Logs cuyo contenido es un render con los ajustes de corto.py (fotos sueltas incluidas: no cambian el %).
RENDER_STAGES = ("render", "reparar_", "fotos", "foto_", "cam")


def read_log(txt: str) -> dict:
    """Analiza un log de Blender. Las marcas de tiempo vuelven a cero cuando el log junta varias sesiones.

    Devuelve: sesiones, duración total (suma de la última marca de cada sesión), fotogramas guardados,
    primer y último número de fotograma, segundos hasta el primer guardado (carga + preparación + primer
    fotograma) y los intervalos entre guardados consecutivos de una misma sesión."""
    ts_re = re.compile(r"^(?:(\d+):)?(\d+):(\d+\.\d+)\s")
    num_re = re.compile(r"[\\/]f?(\d+)\.(?:png|jpg|jpeg|exr)'")
    sessions, last, prev_save = [], None, None
    gaps, firsts, nums = [], [], []
    for line in txt.splitlines():
        m = ts_re.match(line)
        if not m:
            continue
        t = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        if last is None or t < last - 1:
            if last is not None:
                sessions.append(last)
            prev_save = None
        last = t
        if "Saved: '" in line:
            n = num_re.search(line)
            if n:
                nums.append(int(n.group(1)))
            if prev_save is None:
                firsts.append(t)
            else:
                gaps.append(t - prev_save)
            prev_save = t
    if last is not None:
        sessions.append(last)
    return dict(sessions=len(sessions), total=round(sum(sessions), 1) if sessions else None,
                frames=txt.count("Saved: '"), first=min(nums) if nums else None, last=max(nums) if nums else None,
                startup=round(firsts[0], 1) if firsts else None, gaps=gaps)


def run_row(video_id: str, log: Path, root: Path, corto: bool) -> dict:
    txt = log.read_text(encoding="utf-8", errors="replace")
    info = read_log(txt)
    is_blender = bool(info["sessions"]) and ("Saved: '" in txt or "Blender" in txt or "| " in txt)
    end = datetime.fromtimestamp(os.path.getmtime(log), timezone.utc)
    dur = info["total"] if is_blender else None
    frames = info["frames"]
    start = iso(end - timedelta(seconds=dur)) if (dur and info["sessions"] == 1) else None
    ref = str(log.relative_to(root)).replace("\\", "/") + "; ended_at = fecha de modificación del log"
    if dur:
        ref += f"; duración = suma de la última marca de tiempo de cada sesión de Blender ({info['sessions']})"
    row = dict(video_id=video_id, stage=log.stem,
               tool="Blender 5.3.0" if is_blender else ("montaje PyAV" if txt.startswith("MONTAJE") else None),
               started_at=start, ended_at=iso(end), duration_seconds=dur,
               status="completado" if ("Blender quit" in txt or txt.startswith("MONTAJE")) else None,
               source_type="log_produccion", source_ref=ref,
               frames_processed=frames if is_blender else None,
               first_frame_number=info["first"], last_frame_number=info["last"],
               blender_sessions=info["sessions"] if is_blender else None,
               startup_plus_first_frame_s=info["startup"])
    if not is_blender and txt.startswith("MONTAJE"):
        m = re.search(r"(\d+) fotogramas", txt)
        row["frames_processed"] = int(m.group(1)) if m else None
    if is_blender and frames and corto and log.stem.startswith(RENDER_STAGES):
        row.update(engine="EEVEE", device="GPU", samples=16, res_x=720, res_y=1280)
    g = info["gaps"]
    if g:
        row["s_per_frame_steady"] = round(sum(g) / len(g), 3)
        row["s_per_frame_median"] = round(sorted(g)[len(g) // 2], 3)
    if dur and frames:
        row["s_per_frame_total"] = round(dur / frames, 3)
    return row


def mark_overlaps(runs: list[dict]) -> None:
    """Marca ejecuciones con horario conocido que se solaparon (carga concurrente: tiempos no comparables)."""
    timed = [(datetime.fromisoformat(r["started_at"]), datetime.fromisoformat(r["ended_at"]), r)
             for r in runs if r.get("started_at") and r.get("ended_at")]
    for a0, a1, a in timed:
        others = [b["run_id"] for b0, b1, b in timed if b is not a and b0 < a1 and a0 < b1]
        a["overlapping_runs"] = " ".join(others) or "ninguno_registrado"


def update(inventory_json: Path, root: Path = II_ROOT) -> dict:
    """Añade los videos y ejecuciones que falten. Idempotente: no toca filas existentes."""
    inv = json.loads(inventory_json.read_text(encoding="utf-8"))
    eps = {e.episode_number: e for e in load_episodes()}
    videos = tables.read("videos")
    runs = tables.read("production_runs")
    have_v = {v["video_id"] for v in videos}
    have_logs = {r["source_ref"].split(";")[0] for r in runs}
    added_v = added_r = 0
    next_run = tables.next_id(runs, "run_id", f"{CHANNEL}-RUN-")
    for item in inv:
        ep = eps.get(item["ep"])
        if ep is None:
            continue
        if ep.video_id not in have_v:
            videos.append(dict(video_id=ep.video_id, channel=CHANNEL, title=item["title"], format=ep.hook_format,
                               universe="Universo 2", episode_number=item["ep"], duration_seconds=item["dur"],
                               status=item.get("status", "publicado"), source_type="archivo_local",
                               source_ref=item["file"].replace("\\", "/") + f" · Tanda {ep.tanda}.",
                               master_width=item["w"], master_height=item["h"], master_fps=item["fps"],
                               master_frames=item["frames"], **CORTO))
            have_v.add(ep.video_id)
            added_v += 1
        folder = root / "Universo 2" / "Episodios" / item["ep"]
        if not folder.is_dir():
            continue
        for log in sorted(folder.glob("*.log"), key=os.path.getmtime):
            rel = str(log.relative_to(root)).replace("\\", "/")
            if rel in have_logs:
                continue
            row = run_row(ep.video_id, log, root, corto=True)
            row["run_id"] = f"{CHANNEL}-RUN-{next_run:03d}"
            next_run += 1
            runs.append(row)
            have_logs.add(rel)
            added_r += 1
    mark_overlaps(runs)
    videos.sort(key=lambda v: v["video_id"])
    tables.write("videos", videos)
    tables.write("production_runs", runs)
    return dict(videos_added=added_v, runs_added=added_r)


def default_inventory(date: str) -> Path:
    found = sorted((RAW / date).glob("inventario_local_*.json"))
    if len(found) != 1:
        raise FileNotFoundError(f"se esperaba un inventario_local_*.json en data/raw/{date}/ y hay {len(found)}")
    return found[0]
