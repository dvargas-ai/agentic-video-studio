"""TikTok Studio: página de estadísticas de cada publicación (tiktokstudio/analytics/<id>)."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from .common import Metric, after, parse_hms, parse_number, parse_seconds, split_panel
from .youtube import slug

HEADER = ("tiktok_views", "tiktok_likes", "tiktok_comments", "tiktok_shares", "tiktok_saves")
HEADER_LABELS = ("Visualizaciones", "Me gusta", "Comentarios", "Veces compartido", "Guardados")


def published_from_id(video_id: str) -> datetime:
    """Los 32 bits altos del ID de un video de TikTok son su instante Unix de creación."""
    return datetime.fromtimestamp(int(video_id) >> 32, timezone.utc)


def listing_time(listing: str, observed: datetime) -> datetime | None:
    """Hora de publicación de la lista de Publicaciones ('… | 17 dic, 18:00'). Sin año: se toma el de la
    observación (o el anterior si el mes queda en el futuro)."""
    from .common import MESES
    from ..config import TZ
    m = re.search(r"(\d{1,2}) (\w+),? (\d{1,2}):(\d{2})\s*$", listing)
    if not m or m.group(2).lower() not in MESES:
        return None
    obs = observed.astimezone(TZ)
    month = MESES[m.group(2).lower()]
    year = obs.year - (1 if month > obs.month else 0)
    return datetime(year, month, int(m.group(1)), int(m.group(3)), int(m.group(4)), tzinfo=TZ)


def publication_time(video_id: str, listing: str, observed: datetime) -> tuple[datetime, str]:
    """Las publicaciones programadas se crean antes de salir: el ID da la hora de subida, no la de publicación.
    Si la lista coincide con el ID al minuto se usa el ID (precisión al segundo); si no, la hora de la lista."""
    created = published_from_id(video_id)
    shown = listing_time(listing, observed)
    if shown is None or abs((created - shown).total_seconds()) < 60:
        return created, "ID>>32 = instante Unix de creación; coincide con la hora de la lista de Publicaciones"
    return shown, (f"hora de la lista de Publicaciones (programada, precisión al minuto); "
                   f"el ID indica que se subió el {created.astimezone(shown.tzinfo).isoformat()}")


def parse_video(text: str) -> tuple[list[Metric], dict]:
    """Devuelve (métricas, info). info trae 'published_label', 'data_as_of' (si el panel dice
    'Actualizado el …', los datos no son en tiempo real) y 'caption'."""
    L = split_panel(text)
    out: list[Metric] = []
    info: dict = {}
    pi = next((k for k, x in enumerate(L) if x.startswith("Publicado el")), None)
    if pi is None:
        return out, info
    info["published_label"] = L[pi].replace("Publicado el ", "")
    info["caption"] = L[pi - 1]
    upd = next((x for x in L[:pi] if x.startswith("Actualizado el")), None)
    if upd:
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", upd)
        info["data_as_of"] = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else upd
    common_notes = ([f"datos del panel actualizados el {info['data_as_of']} (no en tiempo real)"]
                    if "data_as_of" in info else ["panel 'Se actualiza en tiempo real'"])

    for k, (name, label) in enumerate(zip(HEADER, HEADER_LABELS), start=1):
        raw = L[pi + k] if pi + k < len(L) else None
        val, rnd = parse_number(raw)
        if val is None:
            continue
        m = Metric(name, val, "count", f"{label} (cabecera)", raw, rounded=rnd, notes=list(common_notes))
        if rnd:
            m.notes.append(f"el panel muestra '{raw}', redondeado")
        out.append(m)

    def add(name, label, unit, val, raw):
        if val is not None:
            out.append(Metric(name, val, unit, label, raw or "", notes=list(common_notes)))

    raw = after(L, "Tiempo total de visualización")
    add("tiktok_total_watch_time", "Tiempo total de visualización", "seconds", parse_hms(raw), raw)
    raw = after(L, "Tiempo promedio de visualización")
    add("tiktok_avg_watch_time", "Tiempo promedio de visualización", "seconds", parse_seconds(raw), raw)
    raw = after(L, "Vieron el vídeo completo")
    add("tiktok_watched_full_video", "Vieron el vídeo completo", "percent", parse_number(raw)[0], raw)
    raw = after(L, "Nuevos seguidores")
    add("tiktok_new_followers", "Nuevos seguidores", "count", parse_number(raw)[0], raw)
    if "Fuente de tráfico" in L:
        k = L.index("Fuente de tráfico") + 1
        while k + 1 < len(L) and L[k + 1].endswith("%"):
            val, _ = parse_number(L[k + 1])
            if val is not None:   # '<0.1%' queda fuera: el panel no da la cifra
                name = "tiktok_traffic_for_you" if L[k] == "Para ti" else f"tiktok_traffic_{slug(L[k])}"
                add(name, f"Fuente de tráfico: {L[k]}", "percent", val, L[k + 1])
            k += 2
    return out, info
