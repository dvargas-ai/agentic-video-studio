"""Ingesta idempotente de una recolección de paneles (data/raw/<fecha>/) a los CSV del modelo.

- Crea las publicaciones que aún no existen y las asigna a su video con el catálogo.
- Añade una fila por métrica observada. La clave (publicación, métrica, alcance, hora de observación)
  evita duplicados si se vuelve a ejecutar.
- Si la lectura cae cerca de una ventana (1h, 24h, 72h, 7d, 30d desde la publicación real), la marca con
  esa ventana; si no, queda como observación adicional fuera de ventana. Nunca se inventa un corte."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import tables
from .catalog import UnmatchedPost, load_episodes, load_overrides, match_video
from .config import CHANNEL, RAW, TZ, WINDOW_TOLERANCE_MIN, WINDOWS_MIN
from .parsers import instagram as IG
from .parsers import tiktok as TT
from .parsers import youtube as YT
from .parsers.common import Metric, parse_number, split_panel


def iso(dt: datetime) -> str:
    return dt.astimezone(TZ).replace(microsecond=0).isoformat()


def to_local(utc_iso: str) -> str:
    return iso(datetime.fromisoformat(utc_iso.replace("Z", "+00:00")))


def window_for(published_at: str, observed_at: str) -> tuple[str | None, str | None, str]:
    pub = datetime.fromisoformat(published_at)
    obs = datetime.fromisoformat(observed_at)
    for w, minutes in WINDOWS_MIN.items():
        target = pub.timestamp() + minutes * 60
        diff = (obs.timestamp() - target) / 60
        if abs(diff) <= WINDOW_TOLERANCE_MIN[w]:
            return w, iso(datetime.fromtimestamp(target, TZ)), f"corte de la ventana {w}; diferencia {diff:+.0f} min"
    age_h = (obs - pub).total_seconds() / 3600
    return None, None, f"observación adicional fuera de ventana ({age_h:.1f} h desde la publicación)"


@dataclass
class Report:
    new_publications: list[dict] = field(default_factory=list)
    new_snapshots: int = 0
    skipped_duplicates: int = 0
    new_account_rows: int = 0
    unmatched: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class Ingestor:
    def __init__(self, date: str, raw_root: Path = RAW):
        self.date = date
        self.dir = raw_root / date
        self.pubs = tables.read("publications")
        self.videos = tables.read("videos")
        self.snaps = tables.read("performance_snapshots")
        self.acc = tables.read("account_snapshots")
        self.index = {(p["platform"], p["platform_post_id"]): p for p in self.pubs}
        self.snap_keys = {tuple(r[k] for k in tables.KEYS["performance_snapshots"]) for r in self.snaps}
        self.acc_keys = {tuple(r[k] for k in tables.KEYS["account_snapshots"]) for r in self.acc}
        self.episodes = load_episodes()
        self.overrides = load_overrides()
        self.report = Report()
        self._next_pub = tables.next_id(self.pubs, "publication_id", "ING-PUB-")

    def ref(self, name: str, extra: str = "") -> str:
        return f"raw/{self.date}/{name}" + (f"; {extra}" if extra else "")

    def load(self, name: str):
        p = self.dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    # ------------------------------------------------------------------ publicaciones
    def publication(self, platform: str, post_id: str, text: str, published_at: str | None,
                    src_type: str, src_ref: str) -> dict | None:
        for plat in ((platform, "youtube") if platform == "youtube_shorts" else (platform,)):
            if (plat, post_id) in self.index:
                return self.index[(plat, post_id)]
        try:
            video_id, evidence = match_video(platform, post_id, text, self.episodes, self.overrides)
        except UnmatchedPost as e:
            self.report.unmatched.append(str(e))
            return None
        if not published_at:
            self.report.warnings.append(f"{platform} {post_id}: sin hora de publicación")
        pub = dict(publication_id=f"ING-PUB-{self._next_pub:03d}", video_id=video_id, platform=platform,
                   platform_post_id=post_id, published_at=published_at, status="publicada",
                   source_type=src_type, source_ref=src_ref, notes=evidence)
        self._next_pub += 1
        self.pubs.append(pub)
        self.index[(platform, post_id)] = pub
        self.report.new_publications.append(pub)
        return pub

    # ------------------------------------------------------------------ métricas
    def add(self, pub: dict, observed_at: str, m: Metric, src_ref: str, src_type: str = "panel_nativo"):
        key = (pub["publication_id"], m.name, m.scope, observed_at)
        if key in self.snap_keys:
            self.report.skipped_duplicates += 1
            return
        tw, ta, wnote = (window_for(pub["published_at"], observed_at) if pub.get("published_at")
                         else (None, None, "sin hora de publicación"))
        notes = [wnote, f"etiqueta: {m.label}"] + m.notes
        self.snaps.append(dict(publication_id=pub["publication_id"], target_window=tw, target_at=ta,
                               observed_at=observed_at, metric_name=m.name, metric_value=m.value,
                               metric_unit=m.unit, metric_scope=m.scope, source_type=src_type,
                               source_ref=src_ref, notes="; ".join(notes)))
        self.snap_keys.add(key)
        self.report.new_snapshots += 1

    def add_account(self, platform: str, observed_at: str, name: str, raw: str | None, unit: str, scope: str,
                    label: str, src_ref: str, src_type: str = "panel_nativo"):
        val, rounded = parse_number(raw)
        if val is None:
            return
        key = (CHANNEL, platform, name, scope, observed_at)
        if key in self.acc_keys:
            return
        notes = f"etiqueta: {label}" + (f"; el panel muestra '{raw}', redondeado" if rounded else "")
        self.acc.append(dict(channel=CHANNEL, platform=platform, observed_at=observed_at, metric_name=name,
                             metric_value=val, metric_unit=unit, metric_scope=scope, source_type=src_type,
                             source_ref=src_ref, notes=notes))
        self.acc_keys.add(key)
        self.report.new_account_rows += 1

    # ------------------------------------------------------------------ plataformas
    def youtube(self):
        lst = self.load(f"youtube_content_list_{self.date}.json")
        over = self.load(f"youtube_video_overview_{self.date}.json") or {}
        if not lst:
            return
        obs_list = to_local(lst["observed_at"])
        for row in lst["rows"]:
            ov = over.get(row["id"])
            metrics, published = YT.parse_overview(ov["t"]) if ov else ([], None)
            pub = self.publication(
                "youtube_shorts", row["id"], row["title"], iso(published) if published else None,
                "panel_nativo",
                self.ref(f"youtube_video_overview_{self.date}.json",
                         "inicio del eje 'Desde que se publicó' (precisión al minuto)"))
            if not pub:
                continue
            for m in YT.parse_content_row(row):
                self.add(pub, obs_list, m, self.ref(f"youtube_content_list_{self.date}.json"))
            if ov:
                for m in metrics:
                    self.add(pub, to_local(ov["obs"]), m, self.ref(f"youtube_video_overview_{self.date}.json"))
            else:
                self.report.warnings.append(f"YouTube {row['id']}: sin panel de resumen")
        ch = self.load(f"youtube_channel_overview_{self.date}.json")
        if ch:
            L, obs = split_panel(ch["t"]), to_local(ch["obs"])
            ref = self.ref(f"youtube_channel_overview_{self.date}.json")

            def nxt(label, start=0):
                try:
                    return L[L.index(label, start) + 1]
                except ValueError:
                    return None
            i = L.index("Métricas clave") if "Métricas clave" in L else 0
            self.add_account("youtube", obs, "youtube_channel_views", nxt("Vistas", i), "count",
                             "intervalo_28d_hasta_observacion", "Vistas (28 días)", ref)
            self.add_account("youtube", obs, "youtube_channel_watch_time", nxt("Horas de reproducción", i),
                             "hours", "intervalo_28d_hasta_observacion", "Horas de reproducción (28 días)", ref)
            self.add_account("youtube", obs, "youtube_channel_subscribers_net", nxt("Suscriptores", i),
                             "count", "intervalo_28d_hasta_observacion", "Suscriptores (28 días)", ref)
            self.add_account("youtube", obs, "youtube_channel_subscribers_total",
                             nxt("Recuento total de suscriptores"), "count", "total_cuenta",
                             "Recuento total de suscriptores", ref)
            self.add_account("youtube", obs, "youtube_channel_views_last_48h", nxt("Vistas en las últimas 48 horas"),
                             "count", "intervalo_48h_hasta_observacion", "Vistas en las últimas 48 horas", ref)
            if "Público mensual" in L:
                self.add_account("youtube", obs, "youtube_channel_monthly_audience",
                                 nxt("Público mensual"), "count", "intervalo_28d_hasta_observacion",
                                 "Público mensual", ref)

    def tiktok(self):
        tt = self.load(f"tiktok_studio_{self.date}.json")
        if not tt:
            return
        name = f"tiktok_studio_{self.date}.json"
        for vid, listing in tt["list"].items():
            rec = tt.get("video_old_layout", {}).get(vid) or tt.get("video_new_layout", {}).get(vid)
            metrics, info = TT.parse_video(rec["t"]) if rec else ([], {})
            text = info.get("caption") or listing
            obs_dt = datetime.fromisoformat(to_local(rec["obs"] if rec else tt["account_7d"]["obs"]))
            when, how = TT.publication_time(vid, listing, obs_dt)
            src_type = "id_plataforma_decodificado" if how.startswith("ID") else "panel_nativo"
            pub = self.publication("tiktok", vid, text, iso(when), src_type, self.ref(name, how))
            if not pub:
                continue
            if not metrics:
                self.report.warnings.append(f"TikTok {vid}: panel sin métricas legibles")
                continue
            for m in metrics:
                self.add(pub, to_local(rec["obs"]), m, self.ref(name, "tiktokstudio/analytics/<id>"))
        acc = tt.get("account_7d")
        if acc:
            L, obs, ref = split_panel(acc["t"]), to_local(acc["obs"]), self.ref(name, "Estadísticas › Resumen")
            for label, metric in (("Visualizaciones de videos", "tiktok_account_video_views"),
                                  ("Visualizaciones de perfil", "tiktok_account_profile_views"),
                                  ("Me gusta", "tiktok_account_likes"), ("Comentarios", "tiktok_account_comments"),
                                  ("Veces compartido", "tiktok_account_shares")):
                raw = L[L.index(label, L.index("Resumen")) + 1] if label in L else None
                self.add_account("tiktok", obs, metric, raw, "count", "intervalo_7d_hasta_observacion",
                                 f"{label} (últimos 7 días)", ref)
        fol = tt.get("followers")
        if fol:
            L, obs, ref = split_panel(fol["t"]), to_local(fol["obs"]), self.ref(name, "Estadísticas › Seguidores")
            if "Total seguidores" in L:
                self.add_account("tiktok", obs, "tiktok_account_followers_total",
                                 L[L.index("Total seguidores") + 1], "count", "total_cuenta", "Total seguidores", ref)
            if "Seguidores netos" in L:
                self.add_account("tiktok", obs, "tiktok_account_followers_net", L[L.index("Seguidores netos") + 1],
                                 "count", "intervalo_7d_hasta_observacion", "Seguidores netos (7 días)", ref)

    def instagram(self):
        info = self.load(f"instagram_media_info_{self.date}.json")
        ins = self.load(f"instagram_insights_{self.date}.json") or {}
        if not info:
            return
        obs_info = to_local(info["obs"])
        for sc, it in info["m"].items():
            mid = str(IG.media_id_from_shortcode(sc))
            if it.get("media_id") and it["media_id"] != mid:
                self.report.warnings.append(f"Instagram {sc}: media_id no coincide ({it['media_id']} vs {mid})")
            pub = self.publication("instagram", sc, it.get("caption", ""),
                                   iso(IG.published_from_taken_at(it["taken_at"])), "panel_nativo",
                                   self.ref(f"instagram_media_info_{self.date}.json", "taken_at del reel (al segundo)"))
            if not pub:
                continue
            for m in IG.parse_media_info(it):
                self.add(pub, obs_info, m, self.ref(f"instagram_media_info_{self.date}.json"), "endpoint_web")
            rec = ins.get(mid)
            if rec:
                parsed = IG.parse_insights(rec["t"])
                views = next((m.value for m in parsed if m.name == "instagram_views"), None)
                plays = it.get("play_count")
                # Control cruzado: el panel y los datos del reel deben dar casi la misma cifra.
                if views is not None and plays and abs(views - plays) > max(50, 0.05 * plays):
                    self.report.warnings.append(f"Instagram {sc}: Visualizaciones={views} vs play_count={plays}")
                for m in parsed:
                    self.add(pub, to_local(rec["obs"]), m, self.ref(f"instagram_insights_{self.date}.json"))
            else:
                self.report.warnings.append(f"Instagram {sc}: sin estadísticas del reel")
        acct = self.load(f"instagram_account_{self.date}.json")
        if acct:
            ref = self.ref(f"instagram_account_{self.date}.json", acct.get("source", ""))
            obs = acct["observed_at"]
            self.add_account("instagram", obs, "instagram_account_followers_total", str(acct["followers"]),
                             "count", "total_cuenta", "seguidores", ref, acct.get("source_type", "panel_nativo"))
            self.add_account("instagram", obs, "instagram_account_posts_total", str(acct["posts"]),
                             "count", "total_cuenta", "publicaciones", ref, acct.get("source_type", "panel_nativo"))

    def run(self, write: bool = True) -> Report:
        self.youtube()
        self.tiktok()
        self.instagram()
        live = {p["video_id"] for p in self.pubs}
        for v in self.videos:                       # un video programado pasa a publicado con su primera publicación
            if v["status"] == "programado" and v["video_id"] in live:
                v["status"] = "publicado"
        if write and not self.report.unmatched:
            tables.write("videos", self.videos)
            tables.write("publications", self.pubs)
            tables.write("performance_snapshots", self.snaps)
            tables.write("account_snapshots", self.acc)
        return self.report


def ingest(date: str, write: bool = True) -> Report:
    return Ingestor(date).run(write=write)
