"""Línea de órdenes: python -m hitl_analytics <orden>

  ingest <fecha>      importa data/raw/<fecha>/ a los CSV (idempotente)
  inventory <fecha>   añade videos y ejecuciones de Blender del inventario local (necesita II_ROOT)
  usage <fecha>       lee los registros locales de Claude Code y Codex → data/raw/<fecha>/agent_usage_<fecha>.csv
  costs <fecha>       calcula agent_usage.csv y costs.csv a partir de ese corte y del catálogo
  validate            comprueba las reglas de calidad de los CSV
  build-db            crea data/hitl.sqlite con el esquema y las vistas
  transform           fase 4: modelo estrella y tabla analítica → data/marts/ (necesita build-db)
  stats               fase 6: contrastes estadísticos → data/analysis/ (necesita transform)
  predict             fase 7: modelos, validación y pronóstico → data/analysis/ (necesita scikit-learn)
  report              resumen rápido desde SQLite
"""
from __future__ import annotations

import sqlite3
import sys

from .config import DB_PATH


def main(argv: list[str]) -> int:
    if not argv or argv[0] in {"-h", "--help"}:
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    if cmd == "ingest":
        from .ingest import ingest
        r = ingest(args[0])
        print(f"publicaciones nuevas: {len(r.new_publications)} · métricas nuevas: {r.new_snapshots} · "
              f"duplicadas omitidas: {r.skipped_duplicates} · cuenta: {r.new_account_rows}")
        for w in r.warnings:
            print("aviso:", w)
        for u in r.unmatched:
            print("SIN ASIGNAR:", u)
        return 1 if r.unmatched else 0
    if cmd == "inventory":
        from .inventory import default_inventory, update
        print(update(default_inventory(args[0])))
        return 0
    if cmd == "usage":
        from .usage import collect
        print("guardado:", collect(args[0]))
        return 0
    if cmd == "costs":
        from .costs import update as update_costs
        print(update_costs(args[0]))
        return 0
    if cmd == "validate":
        from .validate import validate
        errs = validate()
        for e in errs:
            print("ERROR:", e)
        print("validación correcta" if not errs else f"{len(errs)} errores")
        return 1 if errs else 0
    if cmd == "build-db":
        from .build_db import build
        for t, n in build().items():
            print(f"{t:24s} {n:6d}")
        return 0
    if cmd == "transform":
        from .transform import build as build_marts
        for t, n in build_marts().items():
            print(f"{t:24s} {n:6d}")
        return 0
    if cmd == "stats":
        from .stats import build as build_stats
        for t, n in build_stats().items():
            print(f"{t:24s} {n:6d}")
        return 0
    if cmd == "predict":
        from .predict import build as build_predict
        for t, n in build_predict().items():
            print(f"{t:24s} {n:6d}")
        return 0
    if cmd == "report":
        con = sqlite3.connect(DB_PATH)
        q = """SELECT episode_number, title, views_total, views_youtube, views_tiktok, views_instagram
               FROM v_video_summary WHERE views_total IS NOT NULL ORDER BY views_total DESC LIMIT 10"""
        for row in con.execute(q):
            print(" | ".join("" if x is None else str(x) for x in row))
        return 0
    print(f"orden desconocida: {cmd}\n{__doc__}")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
