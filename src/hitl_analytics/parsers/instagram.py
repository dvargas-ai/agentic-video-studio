"""Instagram: estadísticas de cada reel (instagram.com/insights/media/<media_id>/) y datos del reel."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .common import Metric, parse_number, split_panel

B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"


def media_id_from_shortcode(shortcode: str) -> int:
    """El shortcode de una URL de Instagram es el media_id en base 64 (alfabeto URL-safe)."""
    n = 0
    for c in shortcode[:11]:
        n = n * 64 + B64.index(c)
    return n


def published_from_taken_at(taken_at: int) -> datetime:
    return datetime.fromtimestamp(int(taken_at), timezone.utc)


def parse_insights(text: str) -> list[Metric]:
    L = split_panel(text)
    out: list[Metric] = []
    try:
        iv = L.index("Visualizaciones")
    except ValueError:
        return out

    def add(name, label, unit, raw):
        # Instagram escribe los recuentos grandes con punto de miles ('102.041' = 102 041),
        # mientras que los porcentajes llevan punto decimal ('0.2%').
        if unit == "count" and raw and re.fullmatch(r"\d{1,3}(\.\d{3})+", raw.strip()):
            raw = raw.replace(".", "")
        val, rnd = parse_number(raw)
        if val is not None:
            out.append(Metric(name, val, unit, label, raw or "", rounded=rnd))

    add("instagram_views", "Visualizaciones", "count", L[iv + 2])
    if L[iv + 3] == "Seguidores":
        add("instagram_views_followers_pct", "Visualizaciones de seguidores", "percent", L[iv + 4])
    if "Espectadores" in L:
        add("instagram_viewers", "Espectadores", "count", L[L.index("Espectadores") + 1])
    if "Interacciones" in L:
        ii = L.index("Interacciones")
        add("instagram_interactions", "Interacciones", "count", L[ii + 2])
        if L[ii + 3] == "Seguidores":
            add("instagram_interactions_followers_pct", "Interacciones de seguidores", "percent", L[ii + 4])
    for label, name in (("Me gusta", "likes"), ("Comentarios", "comments"), ("Veces que se guardó", "saves"),
                        ("Veces que se compartió", "shares"), ("Cuentas que interactuaron", "accounts_engaged"),
                        ("Actividad del perfil", "profile_activity")):
        if label in L:
            add(f"instagram_{name}", label, "count", L[L.index(label) + 1])
    if "Actividad del perfil" in L:
        k = L.index("Actividad del perfil")
        if k + 3 < len(L) and L[k + 2] == "Seguidores":
            add("instagram_follows", "Seguidores (perfil)", "count", L[k + 3])
    return out


def parse_media_info(item: dict) -> list[Metric]:
    """Campos del endpoint web media/<id>/info que el panel no muestra: reposts del reel."""
    out = []
    if item.get("media_repost_count") is not None:
        out.append(Metric("instagram_reposts", int(item["media_repost_count"]), "count",
                          "media_repost_count (datos del reel)", str(item["media_repost_count"])))
    return out
