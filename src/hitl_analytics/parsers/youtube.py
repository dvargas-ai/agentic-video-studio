"""YouTube Studio: lista de contenido y pestaña «Resumen» de cada Short (periodo «Desde que se publicó»)."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime

from .common import Metric, after, parse_es_datetime, parse_number, split_panel

_DATE = re.compile(r"\d{1,2} \w+\.? \d{4}, \d{1,2}:\d{2}")


def slug(label: str) -> str:
    s = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def parse_content_row(row: dict) -> list[Metric]:
    """Una fila de la lista de contenido: vistas exactas y comentarios."""
    out = []
    v, _ = parse_number(row.get("views"))
    if v is not None:
        out.append(Metric("youtube_views_content_list", v, "count", "Vistas (lista de contenido)", row["views"]))
    c, _ = parse_number(row.get("comments"))
    if c is not None:
        out.append(Metric("youtube_comments", c, "count", "Comentarios", row["comments"]))
    return out


def parse_overview(text: str) -> tuple[list[Metric], datetime | None]:
    """Pestaña Resumen de un Short. Devuelve las métricas y el inicio del eje (≈ hora de publicación)."""
    L = split_panel(text)
    out: list[Metric] = []
    # Según el ancho de la ventana, el selector de periodo aparece entero ('… Más') o no aparece.
    try:
        i = L.index("Vistas", L.index("Métricas clave"))
    except ValueError:
        return out, None
    raw_views = L[i + 1]
    v, rounded = parse_number(raw_views)
    if v is not None:
        m = Metric("youtube_views_analytics", v, "count", "Vistas", raw_views, rounded=rounded)
        if rounded:
            m.notes.append(f"el panel muestra '{raw_views}', redondeado")
        m.notes.append("incluye visualizaciones en compañía en TV según aviso del panel")
        out.append(m)
    published = next((parse_es_datetime(x) for x in L[i + 1:i + 6] if _DATE.fullmatch(x)), None)

    def add(name, label, unit, raw, scope="acumulado_publicacion", note=None):
        val, rnd = parse_number(raw)
        if val is None:
            return
        m = Metric(name, val, unit, label, raw or "", scope=scope, rounded=rnd)
        if note:
            m.notes.append(note)
        out.append(m)

    add("youtube_watch_time", "Horas de reproducción", "hours", after(L, "Horas de reproducción"),
        note="una cifra decimal")
    add("youtube_subscribers_net", "Suscriptores", "count", after(L, "Suscriptores"))
    add("youtube_views_last_48h", "Vistas en las últimas 48 horas", "count",
        after(L, "Vistas en las últimas 48 horas"), scope="intervalo_48h_hasta_observacion")
    if "Se quedaron para mirar" in L:
        k = L.index("Se quedaron para mirar")
        add("youtube_shorts_stayed_to_watch", "Se quedaron para mirar", "percent", L[k - 1])
    try:
        k = L.index("Me gusta")
        if L[k + 1] == "Desde que se publicó":
            add("youtube_likes", "Me gusta", "count", L[k + 2])
    except (ValueError, IndexError):
        pass
    for label, name in (("Usuarios nuevos", "youtube_unique_viewers_new_pct"),
                        ("Usuarios ocasionales", "youtube_unique_viewers_casual_pct"),
                        ("Usuarios habituales", "youtube_unique_viewers_regular_pct")):
        add(name, label, "percent", after(L, label), note="porcentaje de usuarios únicos")
    # Fuentes de tráfico de las últimas 48 h
    if "Cómo encontraron los usuarios este Short" in L:
        k = L.index("Cómo encontraron los usuarios este Short") + 2
        while k + 1 < len(L) and L[k + 1].endswith("%"):
            add(f"youtube_traffic_{slug(L[k])}_48h", L[k], "percent", L[k + 1],
                scope="intervalo_48h_hasta_observacion")
            k += 2
    return out, published
