"""Esquema de los CSV del modelo y utilidades de lectura y escritura.

Las celdas vacías representan NULL. Las fechas van en ISO 8601 con el desplazamiento de America/Guayaquil."""
from __future__ import annotations

import csv
from pathlib import Path

from .config import PROCESSED

SCHEMAS: dict[str, list[str]] = {
    "videos": ["video_id", "channel", "title", "format", "universe", "episode_number", "duration_seconds",
               "created_at", "approved_at", "status", "source_type", "source_ref", "master_width",
               "master_height", "master_fps", "master_frames", "render_engine", "render_device",
               "render_samples", "render_width", "render_height", "render_source_ref"],
    "publications": ["publication_id", "video_id", "platform", "platform_post_id", "published_at", "status",
                     "source_type", "source_ref", "notes"],
    "performance_snapshots": ["publication_id", "target_window", "target_at", "observed_at", "metric_name",
                              "metric_value", "metric_unit", "metric_scope", "source_type", "source_ref", "notes"],
    "account_snapshots": ["channel", "platform", "observed_at", "metric_name", "metric_value", "metric_unit",
                          "metric_scope", "source_type", "source_ref", "notes"],
    "production_runs": ["run_id", "video_id", "stage", "tool", "started_at", "ended_at", "duration_seconds",
                        "status", "source_type", "source_ref", "engine", "device", "samples", "res_x", "res_y",
                        "frames_processed", "first_frame_number", "last_frame_number", "blender_sessions",
                        "startup_plus_first_frame_s", "s_per_frame_total", "s_per_frame_steady",
                        "s_per_frame_median", "overlapping_runs", "energy_wh", "energy_scope", "energy_method"],
    "quality_audits": ["audit_id", "video_id", "run_id", "audited_at", "criterion", "result", "reviewer_role",
                       "notes", "source_type", "source_ref"],
    "costs": ["cost_id", "video_id", "run_id", "incurred_at", "category", "amount", "currency", "amount_type",
              "source_type", "source_ref"],
    "agent_usage": ["snapshot", "usage_date", "agent", "model", "scope", "activity", "video_id", "requests",
                    "input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens", "human_messages",
                    "api_equivalent_usd"],
}

# Clave natural de cada tabla (para no duplicar filas al reimportar).
KEYS: dict[str, tuple[str, ...]] = {
    "videos": ("video_id",),
    "publications": ("publication_id",),
    "performance_snapshots": ("publication_id", "metric_name", "metric_scope", "observed_at"),
    "account_snapshots": ("channel", "platform", "metric_name", "metric_scope", "observed_at"),
    "production_runs": ("run_id",),
    "quality_audits": ("audit_id",),
    "costs": ("cost_id",),
    "agent_usage": ("snapshot", "usage_date", "agent", "model", "scope", "activity", "video_id"),
}


def path(table: str, base: Path = PROCESSED) -> Path:
    return base / f"{table}.csv"


def read(table: str, base: Path = PROCESSED) -> list[dict]:
    p = path(table, base)
    if not p.is_file():
        return []
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return str(round(v, 6))
    return str(v)


def write(table: str, rows: list[dict], base: Path = PROCESSED) -> None:
    cols = SCHEMAS[table]
    base.mkdir(parents=True, exist_ok=True)
    with path(table, base).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: _cell(r.get(c)) for c in cols})


def next_id(rows: list[dict], col: str, prefix: str) -> int:
    nums = [int(r[col].rsplit("-", 1)[1]) for r in rows if r.get(col, "").startswith(prefix)]
    return max(nums, default=0) + 1
