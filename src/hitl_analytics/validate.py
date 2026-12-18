"""Reglas de calidad del modelo de datos. Devuelve la lista de errores (vacía = todo correcto)."""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from . import tables
from .config import PLATFORMS, PROCESSED, WINDOWS_MIN

ISO_OFFSET = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?[+-]\d{2}:\d{2}$")
ID_PATTERNS = {
    ("videos", "video_id"): r"^ING-\d{3}$",
    ("publications", "publication_id"): r"^ING-PUB-\d{3}$",
    ("production_runs", "run_id"): r"^ING-RUN-\d{3}$",
    ("quality_audits", "audit_id"): r"^ING-AUD-\d{3}$",
    ("costs", "cost_id"): r"^ING-COST-\d{3}$",
}
DATE_COLS = {
    "videos": ["created_at", "approved_at"],
    "publications": ["published_at"],
    "performance_snapshots": ["target_at", "observed_at"],
    "account_snapshots": ["observed_at"],
    "production_runs": ["started_at", "ended_at"],
    "quality_audits": ["audited_at"],
    "costs": ["incurred_at"],
}
UNITS = {"count", "percent", "hours", "seconds"}
NON_NEGATIVE_UNITS = {"percent", "hours", "seconds"}


def validate(base: Path = PROCESSED) -> list[str]:
    errs: list[str] = []
    data = {t: tables.read(t, base) for t in tables.SCHEMAS}

    for t, rows in data.items():
        p = tables.path(t, base)
        if p.is_file():
            header = p.read_text(encoding="utf-8").splitlines()[0].split(",")
            if header != tables.SCHEMAS[t]:
                errs.append(f"{t}: columnas distintas al esquema")
        # Unicidad de la clave natural
        keys = Counter(tuple(r[k] for k in tables.KEYS[t]) for r in rows)
        errs += [f"{t}: clave duplicada {k}" for k, n in keys.items() if n > 1]
        # Fechas con desplazamiento
        for c in DATE_COLS.get(t, []):
            errs += [f"{t}: fecha sin formato ISO con desplazamiento en {c}: {r[c]!r}"
                     for r in rows if r.get(c) and not ISO_OFFSET.match(r[c])]
        # Procedencia obligatoria
        if "source_type" in tables.SCHEMAS[t]:
            errs += [f"{t}: fila sin source_type/source_ref ({r.get(tables.KEYS[t][0])})"
                     for r in rows if not r.get("source_type") or not r.get("source_ref")]

    for (t, c), pat in ID_PATTERNS.items():
        errs += [f"{t}: ID mal formado {r[c]!r}" for r in data[t] if not re.match(pat, r[c])]

    video_ids = {v["video_id"] for v in data["videos"]}
    pubs = {p["publication_id"]: p for p in data["publications"]}
    run_ids = {r["run_id"] for r in data["production_runs"]}

    for p in data["publications"]:
        if p["video_id"] not in video_ids:
            errs.append(f"publications: {p['publication_id']} apunta a un video inexistente {p['video_id']}")
        if p["platform"] not in PLATFORMS:
            errs.append(f"publications: plataforma desconocida {p['platform']!r}")
    post_keys = Counter((p["platform"], p["platform_post_id"]) for p in data["publications"])
    errs += [f"publications: publicación repetida {k}" for k, n in post_keys.items() if n > 1]

    for t in ("production_runs", "quality_audits", "costs"):
        for r in data[t]:
            if r.get("video_id") and r["video_id"] not in video_ids:
                errs.append(f"{t}: video inexistente {r['video_id']}")
            if t != "production_runs" and r.get("run_id") and r["run_id"] not in run_ids:
                errs.append(f"{t}: ejecución inexistente {r['run_id']}")

    for s in data["performance_snapshots"]:
        p = pubs.get(s["publication_id"])
        if p is None:
            errs.append(f"performance_snapshots: publicación inexistente {s['publication_id']}")
            continue
        if s["metric_unit"] not in UNITS:
            errs.append(f"performance_snapshots: unidad desconocida {s['metric_unit']!r}")
        try:
            v = float(s["metric_value"])
        except ValueError:
            errs.append(f"performance_snapshots: valor no numérico {s['metric_value']!r} ({s['metric_name']})")
            continue
        net = s["metric_name"].endswith("_net")
        if v < 0 and not net:
            errs.append(f"performance_snapshots: valor negativo {s['metric_name']}={v}")
        if s["metric_unit"] == "percent" and not 0 <= v <= 100.5:
            errs.append(f"performance_snapshots: porcentaje fuera de rango {s['metric_name']}={v}")
        if s["target_window"] and s["target_window"] not in WINDOWS_MIN:
            errs.append(f"performance_snapshots: ventana desconocida {s['target_window']!r}")
        if bool(s["target_window"]) != bool(s["target_at"]):
            errs.append(f"performance_snapshots: target_window y target_at deben ir juntos ({s['publication_id']})")
        if p.get("published_at") and s["observed_at"]:
            if datetime.fromisoformat(s["observed_at"]) < datetime.fromisoformat(p["published_at"]):
                errs.append(f"performance_snapshots: observación anterior a la publicación "
                            f"({s['publication_id']} {s['metric_name']} {s['observed_at']})")

    for r in data["production_runs"]:
        if r.get("started_at") and r.get("ended_at") and r["started_at"] > r["ended_at"]:
            errs.append(f"production_runs: {r['run_id']} termina antes de empezar")
        for c in ("duration_seconds", "frames_processed", "s_per_frame_total"):
            if r.get(c) and float(r[c]) < 0:
                errs.append(f"production_runs: {r['run_id']} {c} negativo")
    return errs
