"""Rutas y constantes compartidas."""
from __future__ import annotations

import os
from datetime import timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
CATALOG = DATA / "catalog"
SQL = REPO / "sql"
DB_PATH = DATA / "hitl.sqlite"

# Proyecto de producción (Blender, episodios, logs). Solo hace falta para el inventario local.
# Se puede cambiar con la variable de entorno II_ROOT.
II_ROOT = Path(os.environ.get("II_ROOT", REPO.parent / "Ingenieria_Innecesaria"))

# America/Guayaquil no tiene horario de verano: UTC-5 fijo.
TZ = timezone(timedelta(hours=-5))
CHANNEL = "ING"

PLATFORMS = ("tiktok", "youtube", "youtube_shorts", "instagram")
WINDOWS_MIN = {"1h": 60, "24h": 1440, "72h": 4320, "7d": 10080, "30d": 43200}
# Una lectura cuenta como corte de ventana si está a menos de esta distancia de la hora objetivo.
WINDOW_TOLERANCE_MIN = {"1h": 15, "24h": 15, "72h": 30, "7d": 60, "30d": 180}
