"""Catálogo editorial y asignación de publicaciones a videos.

data/catalog/episodes.csv      atributos de cada video (tanda, formato del gancho, tema) y un patrón
                               para reconocer sus textos en las redes.
data/catalog/post_overrides.csv asignaciones manuales con evidencia, para publicaciones cuyo texto no
                               basta (p. ej. resubidas desde el móvil con otro texto)."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass

from .config import CATALOG


@dataclass
class Episode:
    video_id: str
    episode_number: str
    tanda: int
    hook_format: str
    theme: str
    sabias_que: int
    theme_source: str
    pattern: re.Pattern


def load_episodes() -> list[Episode]:
    with (CATALOG / "episodes.csv").open(encoding="utf-8", newline="") as f:
        return [Episode(r["video_id"], r["episode_number"], int(r["tanda"]), r["hook_format"], r["theme"],
                        int(r["sabias_que"]), r["theme_source"], re.compile(r["match_pattern"], re.I))
                for r in csv.DictReader(f)]


def load_overrides() -> dict[tuple[str, str], dict]:
    p = CATALOG / "post_overrides.csv"
    if not p.is_file():
        return {}
    with p.open(encoding="utf-8", newline="") as f:
        return {(r["platform"], r["platform_post_id"]): r for r in csv.DictReader(f)}


class UnmatchedPost(Exception):
    pass


def match_video(platform: str, post_id: str, text: str, episodes: list[Episode],
                overrides: dict) -> tuple[str, str]:
    """Devuelve (video_id, evidencia). Exige exactamente una coincidencia para no asignar a ciegas."""
    if (platform, post_id) in overrides:
        o = overrides[(platform, post_id)]
        return o["video_id"], f"asignación manual: {o['evidence']}"
    hits = [e for e in episodes if e.pattern.search(text or "")]
    if len(hits) != 1:
        raise UnmatchedPost(f"{platform} {post_id}: {len(hits)} coincidencias "
                            f"({', '.join(e.video_id for e in hits)}) para el texto {text[:80]!r}")
    return hits[0].video_id, f"texto de la publicación coincide con el patrón de {hits[0].episode_number}"
