"""Utilidades de lectura de números y fechas tal como los muestran los paneles en español."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from ..config import TZ

MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6,
         "jul": 7, "ago": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dic": 12}


@dataclass
class Metric:
    """Una métrica leída de un panel."""
    name: str
    value: float | int
    unit: str
    label: str                 # etiqueta original del panel
    raw: str = ""              # texto exacto mostrado (p. ej. '27.6 k')
    scope: str = "acumulado_publicacion"
    rounded: bool = False      # el panel abrevia la cifra (K, M)
    notes: list[str] = field(default_factory=list)


def parse_number(s: str | None) -> tuple[float | int | None, bool]:
    """'27,538' -> 27538 · '27.6 k' -> 27600 (redondeado) · '2.8K' -> 2800 · '80.8%' -> 80.8 · '<0.1%' -> None.

    Devuelve (valor, redondeado). Los paneles en español de estas cuentas usan coma de miles y punto decimal."""
    if s is None:
        return None, False
    t = s.strip().replace("\u202f", " ").replace("\xa0", " ")
    if not t or t.startswith("<") or t in {"-", "—", "-%"}:
        return None, False
    t = t.rstrip("%").strip()
    m = re.fullmatch(r"([+-]?[\d,]*\.?\d+)\s*([kKmM])?", t)
    if not m:
        return None, False
    num = float(m.group(1).replace(",", ""))
    suf = (m.group(2) or "").lower()
    if suf == "k":
        return int(round(num * 1000)), True
    if suf == "m":
        return int(round(num * 1_000_000)), True
    return (int(num) if num.is_integer() and "." not in m.group(1) else num), False


def parse_hms(s: str | None) -> int | None:
    """'1h:45m:49s' o '0h:08m:20s' -> segundos."""
    if not s:
        return None
    m = re.fullmatch(r"(\d+)h:(\d+)m:(\d+)s", s.strip())
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else None


def parse_seconds(s: str | None) -> float | None:
    """'13.83s' -> 13.83."""
    if not s:
        return None
    m = re.fullmatch(r"([\d.]+)s", s.strip())
    return float(m.group(1)) if m else None


def parse_es_datetime(s: str) -> datetime | None:
    """'14 dic 2026, 17:00' -> datetime con zona de Guayaquil (los paneles se ven en esa zona)."""
    m = re.fullmatch(r"(\d{1,2}) (\w+)\.? (\d{4}), (\d{1,2}):(\d{2})", s.strip())
    if not m or m.group(2).lower() not in MESES:
        return None
    return datetime(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1)),
                    int(m.group(4)), int(m.group(5)), tzinfo=TZ)


def after(lines: list[str], label: str, offset: int = 1, start: int = 0) -> str | None:
    """Texto que aparece `offset` líneas después de la primera aparición de `label` desde `start`."""
    try:
        i = lines.index(label, start)
    except ValueError:
        return None
    j = i + offset
    return lines[j] if j < len(lines) else None


def split_panel(text: str) -> list[str]:
    """El texto crudo guarda los saltos de línea como '|'. Quita marcas invisibles de dirección."""
    clean = re.sub(r"[\u200e\u2066-\u2069]", "", text)
    return [x.strip() for x in clean.split("|")]
