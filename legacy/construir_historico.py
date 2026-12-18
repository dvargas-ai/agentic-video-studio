"""Reconstruye el histórico de Ingeniería Innecesaria en los seis CSV del esquema compartido.

Fuentes: capturas de paneles nativos en analytics/raw/*.json, PUBLICACION.md y archivos
locales de cada episodio (MP4 finales y logs de Blender). No renderiza nada ni usa la GPU.

Uso:  python analytics/scripts/construir_historico.py
(PyAV opcional para medir la duración de los MP4: PYTHONPATH=Herramientas/Entorno_ASR/speech)
"""
from __future__ import annotations

import csv
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
AN = RAIZ / "analytics"
RAW = AN / "raw"
OUT = AN / "data"
EC = timezone(timedelta(hours=-5))  # America/Guayaquil, sin horario de verano

TT_REF = "tiktok_studio_2026-12-08.json"
YT_REF = "youtube_studio_2026-12-08.json"
IG_REF = "instagram_insights_2026-12-08.json"
TT_OBS = "2026-12-08T00:30:00-05:00"
YT_LIST_OBS = "2026-12-08T00:31:00-05:00"
IG_OBS = "2026-12-08T00:38:00-05:00"

# Lotes de capturas de los paneles. El orden fija la numeración ING-PUB: los lotes nuevos van al final
# para que las filas antiguas no cambien. Una publicación que ya salió en un lote anterior conserva su
# publication_id. Un registro puede traer "observed" (ISO) para su hora exacta de lectura y
# "target_window" ("1h", "24h"…) cuando se leyó a la hora de la ventana. Si un archivo aún no existe, se salta.
LOTES = [
    dict(tt=TT_REF, yt=YT_REF, ig=IG_REF, tt_obs=TT_OBS, yt_list_obs=YT_LIST_OBS, ig_obs=IG_OBS,
         yt_curvas="youtube_curvas_2026-12-08.json", tt_series="tiktok_series_2026-12-08.json"),
    # Tanda 2 (ING-021..025), publicada la mañana del 2026-12-08: lectura a la hora del corte de 1 h.
    dict(tt="tiktok_studio_2026-12-08_tanda2_1h.json", yt="youtube_studio_2026-12-08_tanda2_1h.json",
         ig="instagram_insights_2026-12-08_tanda2_1h.json", tt_obs=None, yt_list_obs=None, ig_obs=None,
         yt_curvas="youtube_curvas_2026-12-08_tanda2_1h.json", tt_series="tiktok_series_2026-12-08_tanda2_1h.json"),
]
# Margen máximo entre la lectura y la ventana para asignar target_window a una lectura de cabecera.
TOLERANCIA_VENTANA_MIN = 15

COPIA_INI = datetime(2026, 12, 1, 18, 40, tzinfo=EC)
COPIA_FIN = datetime(2026, 12, 1, 18, 50, tzinfo=EC)

U1, U2, TE ="Universo 1/Episodios", "Universo 2/Episodios", "Terror/Episodios"

# ---------------------------------------------------------------- inventario
# (video_id, título, formato, universo, episodio, carpeta, mp4 final relativo o None, estado, nota)
VIDEOS = [
    ("ING-001", "El vecino de los cojones", "comedia_absurda", "Universo 1", "EP002", f"{U1}/EP002",
     "exportacion/EP002_final_20261128_141444_719129.mp4", "exportado_sin_publicacion_encontrada",
     "MP4 final verificado (CONTEXTO U1). No aparece en TikTok, YouTube ni Instagram el 2026-12-08."),
    ("ING-002", "La Fórmula Súper", "comedia_absurda", "Universo 1", "EP003", f"{U1}/EP003",
     "EP003_final_1080x1920.mp4", "publicado", ""),
    ("ING-003", "El puto paraguas", "comedia_absurda", "Universo 1", "EP004", f"{U1}/EP004",
     "EP004_final_720p.mp4", "publicado", ""),
    ("ING-004", "El puto váter de expulsión automática", "comedia_absurda", "Universo 1", "EP005", f"{U1}/EP005",
     "EP005_final_1080x1920.mp4", "publicado", ""),
    ("ING-005", "El puto Instagram presencial", "comedia_absurda", "Universo 1", "EP006", f"{U1}/EP006",
     None, "animatic_sin_master",
     "Solo existe EP006_animatic.mp4 (CONTEXTO U1: 'Pendiente de máster'). No aparece en ninguna red."),
    ("ING-006", "La puta mesa electoral", "comedia_absurda", "Universo 1", "EP007", f"{U1}/EP007",
     "EP007_final_1080x1920.mp4", "publicado", "Publicado como 'El puto domingo electoral' en YouTube."),
    ("ING-007", "El pueblo de las 3:17 · Parte I", "terror", "Terror", "EXP001", f"{TE}/Terror_0317",
     "Master_Final/0317_Parte_I_Final.mp4", "publicado", "Rama Expedientes Innecesarios."),
    ("ING-008", "El cuadro que se trituró y volvió a subasta", "historia_real", "Universo 1", "EP008", f"{U1}/EP008",
     "Video/EP008 - El cuadro que se trituró y volvió a subasta.mp4", "publicado", ""),
    ("ING-009", "El mensaje de Wuhan", "historia_real", "Universo 1", "EP009", f"{U1}/EP009",
     "Video/EP009 - El mensaje de Wuhan.mp4", "publicado",
     "Completo en TikTok y YouTube (video normal); en 3 partes en YouTube Shorts e Instagram."),
    ("ING-010", "La puta máquina del tiempo", "comedia_absurda", "Universo 2", "U2_EP001", f"{U2}/U2_EP001",
     "Video/U2_EP001 - La puta máquina del tiempo.mp4", "publicado", ""),
    ("ING-011", "El puto mando", "comedia_absurda", "Universo 2", "U2_EP002", f"{U2}/U2_EP002",
     "Video/U2_EP002 - El puto mando.mp4", "publicado", ""),
    ("ING-012", "Cómo quitar una pelusa", "comedia_absurda", "Universo 2", "U2_EP003", f"{U2}/U2_EP003",
     "Video/", "publicado", ""),
    ("ING-013", "La puta cita", "comedia_absurda", "Universo 2", "U2_EP004", f"{U2}/U2_EP004",
     "Video/U2_EP004 - La puta cita.mp4", "publicado", ""),
    ("ING-014", "Las putas papas con arena", "comedia_absurda", "Universo 2", "U2_EP005", f"{U2}/U2_EP005",
     "Video/U2_EP005 - Las putas papas con arena.mp4", "publicado", ""),
    ("ING-015", "El puto chicle", "comedia_absurda", "Universo 2", "U2_EP006", f"{U2}/U2_EP006",
     "Video/U2_EP006 - El puto chicle.mp4", "publicado", ""),
    ("ING-016", "El puto mosquito", "falso_consejo", "Universo 2", "U2_EP007", f"{U2}/U2_EP007",
     "Video/U2_EP007 - El puto mosquito.mp4", "publicado", "Tanda 1."),
    ("ING-017", "La puta tostada", "falso_consejo", "Universo 2", "U2_EP008", f"{U2}/U2_EP008",
     "Video/U2_EP008 - La puta tostada.mp4", "publicado", "Tanda 1."),
    ("ING-018", "Si te deja en visto", "falso_consejo", "Universo 2", "U2_EP009", f"{U2}/U2_EP009",
     "Video/U2_EP009 - Si te deja en visto.mp4", "publicado", "Tanda 1."),
    ("ING-019", "El puto audio de siete minutos", "falso_consejo", "Universo 2", "U2_EP010", f"{U2}/U2_EP010",
     "Video/U2_EP010 - El puto audio de siete minutos.mp4", "publicado", "Tanda 1."),
    ("ING-020", "El puto frasco", "falso_consejo", "Universo 2", "U2_EP011", f"{U2}/U2_EP011",
     "Video/U2_EP011 - El puto frasco.mp4", "publicado", "Tanda 1."),
    # Tanda 2: producida la noche del 2026-12-08 y publicada esa misma mañana (07:30–07:52) en las tres redes.
    ("ING-021", "Así inventas el ascensor", "falso_consejo", "Universo 2", "U2_EP012", f"{U2}/U2_EP012",
     "Video/", "publicado", "Tanda 2."),
    ("ING-022", "Danilo se come tu yogur", "falso_consejo", "Universo 2", "U2_EP013", f"{U2}/U2_EP013",
     "Video/", "publicado", "Tanda 2."),
    ("ING-023", "Si contestas «ok» a tu madre", "falso_consejo", "Universo 2", "U2_EP014", f"{U2}/U2_EP014",
     "Video/", "publicado", "Tanda 2."),
    ("ING-024", "Para que el wifi llegue a tu cuarto", "falso_consejo", "Universo 2", "U2_EP015", f"{U2}/U2_EP015",
     "Video/", "publicado", "Tanda 2."),
    ("ING-025", "Deja de enfriar así la sopa", "falso_consejo", "Universo 2", "U2_EP016", f"{U2}/U2_EP016",
     "Video/", "publicado", "Tanda 2."),
]

# Ajustes del render del máster de cada video: (motor, dispositivo, muestras, ancho, alto, fuente).
# El motor y las muestras salen de los scripts que renderizaron el máster; ancho y alto son los del render
# (el MP4 se mide aparte). None = sin evidencia.
_CORTO = ("EEVEE", "GPU", 16, 720, 1280, "Universo 2/Base/Scripts/corto.py configurar(muestras=16) + perfil_eevee.py; 720×1280 al 100 %")
_U2_CY = ("CYCLES", "OPTIX", 32, 720, 1280, "Universo 2/Base/Scripts/render_config.py perfil 'final' (32 muestras, 100 %)")
RENDER = {
    "ING-001": ("EEVEE", "GPU", 48, 1080, 1920, "EP002/fuentes/original/II_EP002.py: MOTOR='EEVEE', MUESTRAS=48, 1080×1920, 24 fps"),
    "ING-002": ("EEVEE", "GPU", 12, 1080, 1920, "EP003/AUDITORIA.md: 'EEVEE con doce muestras… 1080 × 1920'"),
    "ING-003": ("EEVEE", "GPU", 16, 720, 1280, "EP004/scripts/renderizar.py (16 muestras en final); render en auditoria/720p_render.log"),
    "ING-004": ("EEVEE", "GPU", 10, 1080, 1920, "EP005/scripts/renderizar.py: taa_render_samples=10 en final"),
    "ING-005": (None, None, None, None, None, "sin máster"),
    "ING-006": ("EEVEE", "GPU", None, 1080, 1920, "EP007/scripts/tomas.py y montaje.py: EEVEE, 1080×1920; muestras del final no constan"),
    "ING-007": ("EEVEE", "GPU", 10, None, None, "Terror_0317/scripts/renderizar.py: EEVEE, 10 muestras en máster; MP4 a 1080×1920, resolución de render sin confirmar (el script usa 1440×2560 en algunos modos)"),
    "ING-008": ("EEVEE", "GPU", 48, 720, 1280, "EP008/scripts/ep008.py: EEVEE, 48 muestras, ray tracing, 720×1280"),
    "ING-009": ("EEVEE", "GPU", 12, 720, 1280, "EP009/scripts/ep009.py: EEVEE, 12 muestras por defecto en modo video, sin ray tracing, 720×1280"),
    "ING-010": _U2_CY, "ING-011": _U2_CY, "ING-012": _U2_CY, "ING-013": _U2_CY,
    "ING-014": ("CYCLES", "OPTIX", 32, 720, 1280, "U2_EP005/PUBLICACION.md: 'Cycles OptiX, 32 muestras'"),
    "ING-015": ("CYCLES", "OPTIX", 32, 720, 1280, "U2_EP006/ep006.py: CYCLES, 32 muestras al 100 %; PUBLICACION.md lo confirma"),
}
for _v in ("ING-016", "ING-017", "ING-018", "ING-019", "ING-020", "ING-021", "ING-022", "ING-023", "ING-024", "ING-025"):
    RENDER[_v] = _CORTO

# Renders finales cuyo log se borró: solo quedan cifras escritas en los documentos.
# (video_id, fotogramas, segundos totales, s/fotograma, referencia)
RENDERS_ANOTADOS = [
    ("ING-010", 1355, 7920, 5.6, "CLAUDE.md: 'render 2 h 12 min… ~5,6 s/fotograma en modo Turbo'"),
    ("ING-011", 1254, None, 9.0, "CLAUDE.md: '1254 fotogramas a ~9 s'"),
    ("ING-013", 1816, None, None, "CLAUDE.md: '1816 fotogramas a ~5–7 s' (rango, sin cifra única)"),
    ("ING-014", 2275, None, 3.4, "U2_EP005/PUBLICACION.md: '~3,4 s/fotograma' (con tramos rehechos)"),
    ("ING-015", 712, 3300, 4.6, "U2_EP006/PUBLICACION.md: '~4,6 s por fotograma: 712 fotogramas en unos 55 minutos'"),
]
# Logs que son el render del máster
ETAPAS_FINAL = {"render_final", "final", "720p_render"}

# Vínculo publicación -> video. Parte = None si es el video completo.
TT_MAP = {
    "7713399497350548754": "ING-002", "7713586595269528840": "ING-003", "7713697613849185544": "ING-006",
    "7713745827214282002": "ING-007", "7714125696271928582": "ING-004", "7714919086760660276": "ING-010",
    "7715138709930233094": "ING-011", "7715189419363323156": "ING-008", "7715331307370237205": "ING-012",
    "7715901281826557204": "ING-013", "7716094691992734997": "ING-014", "7716334216191020308": "ING-009",
    "7716441442138311956": "ING-015", "7716707811081637172": "ING-016", "7716713334707342613": "ING-017",
    "7716730689470729478": "ING-019", "7716740922712591622": "ING-020", "7716748154254757141": "ING-018",
    "7716909595360251156": "ING-021", "7716909830388075782": "ING-022", "7716910018850753793": "ING-023",
    "7716910241186663686": "ING-024", "7716910447194066197": "ING-025",
}
# Publicaciones de TikTok BORRADAS por decisión del propietario el 2026-12-08 (EP013–EP016, menos de 10 vistas):
# las va a resubir él desde el móvil. Se quitan de publications.csv y de performance_snapshots.csv al escribir,
# sin renumerar el resto. Los JSON de raw/ se conservan como evidencia.
TT_BORRADOS = {"7716909830388075782", "7716910018850753793", "7716910241186663686", "7716910447194066197"}
YT_MAP = {
    "_zdOrblGRps": ("ING-002", None), "HcVqZLStlBU": ("ING-003", None), "y0LMaLE4ES8": ("ING-006", None),
    "KC5r3J6STrY": ("ING-007", None), "7Y2g_KgQl8Y": ("ING-010", None), "bz4ZlT_oIlE": ("ING-004", None),
    "Cy_75s9fN2g": ("ING-011", None), "qdtnMgmgV78": ("ING-008", None), "2D051nEXqYc": ("ING-012", None),
    "83ljguWmycs": ("ING-013", None), "G3sEZqYiQCw": ("ING-014", None), "7UB5iS0REDU": ("ING-009", None),
    "RfhtV9Fc6WM": ("ING-009", "parte 1/3"), "jzg-wrf9Bdo": ("ING-009", "parte 2/3"),
    "toEBGKtOGVA": ("ING-009", "parte 3/3"), "9er1XDx9I_0": ("ING-015", None), "RHGAIbGINqs": ("ING-016", None),
    "NGzUSLbrPts": ("ING-017", None), "diwuCn23PCU": ("ING-019", None), "u4ifsQ_2WmQ": ("ING-020", None),
    "1ZcGeHE-jS0": ("ING-018", None),
    "U__9HzSYSbw": ("ING-021", None), "M658T0gsyiQ": ("ING-022", None), "73AT9zqKUTU": ("ING-023", None),
    "jdiIspgpF6k": ("ING-024", None), "3Bp5ce14IXU": ("ING-025", None),
}
IG_MAP = {
    "DgT0xayRtmi": ("ING-002", None), "DgU82GnR5cg": ("ING-003", None), "DgVuR-sOlrt": ("ING-006", None),
    "DgWDwU_xRfm": ("ING-007", None), "DgYsZBIRecs": ("ING-004", None), "DgeMutOuxwc": ("ING-010", None),
    "DgfuRA0OnJ3": ("ING-011", None), "DggE4tvuZhc": ("ING-008", None), "DghD-rAOpKK": ("ING-012", None),
    "DglA9n4uVns": ("ING-013", None), "DgmXCOmOIWU": ("ING-014", None),
    "DgoCsYWO_IA": ("ING-009", "parte 1/3"), "DgoDBINuWfF": ("ING-009", "parte 2/3"),
    "DgoDWRYOGA-": ("ING-009", "parte 3/3"), "Dgow0YjOsKX": ("ING-015", None), "DgqnIuAOI7c": ("ING-016", None),
    "Dgqpkn_O5xG": ("ING-017", None), "DgqxVwqum5z": ("ING-019", None), "Dgq1-_8uudx": ("ING-020", None),
    "Dgq5B6-Oph3": ("ING-018", None),
    "DgsBGz-ue8v": ("ING-021", None), "DgsBT1NOSDP": ("ING-022", None), "DgsBgHguZ3d": ("ING-023", None),
    "DgsBtKTucX9": ("ING-024", None), "DgsB5sOOIW_": ("ING-025", None),
}

# Aprobaciones y controles con respaldo documental (fecha solo de día -> audited_at nulo).
AUDITS = [
    ("ING-010", "aprobacion_final_propietario", "aprobado", "propietario", "CLAUDE.md: 'Aprobado por el propietario el 2026-12-02' (solo día)"),
    ("ING-011", "aprobacion_final_propietario", "aprobado", "propietario", "CLAUDE.md: 'Aprobado y publicado por orden del propietario el 2026-12-03' (solo día)"),
    ("ING-018", "asr_cobertura_guion_mp4_final", "100% (61/61 palabras)", "claude", "U2_EP009/PUBLICACION.md (2026-12-07, solo día)"),
    ("ING-018", "margen_mediano_voz_sobre_fondo_db", "20.9", "claude", "U2_EP009/PUBLICACION.md; voz -16,2 dB, peor 5 % +4,4 dB"),
    ("ING-019", "asr_cobertura_guion_mp4_final", "93%", "claude", "U2_EP010/PUBLICACION.md; el resto son cifras escritas como números"),
    ("ING-019", "margen_mediano_voz_sobre_fondo_db", "27", "claude", "U2_EP010/PUBLICACION.md; voz -16,6 dB"),
    ("ING-020", "asr_cobertura_guion_mp4_final", "90%", "claude", "U2_EP011/PUBLICACION.md"),
    ("ING-020", "margen_mediano_voz_sobre_fondo_db", "23.7", "claude", "U2_EP011/PUBLICACION.md; voz -16,4 dB"),
    ("ING-014", "revision_fotogramas_cada_10pct_render_final", "aprobado_con_tramos_rehechos", "claude", "U2_EP005/PUBLICACION.md, sección Render"),
    ("ING-015", "revision_fotogramas_cada_10pct_render_final", "sin_negros_no_intencionados", "claude", "U2_EP006/PUBLICACION.md, sección Render"),
]

B62 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"


def iso(dt: datetime) -> str:
    return dt.astimezone(EC).isoformat(timespec="seconds")


def tiktok_time(vid: str) -> str:
    return iso(datetime.fromtimestamp(int(vid) >> 32, timezone.utc))


def ig_time(media_id: str) -> str:
    ms = (int(media_id) >> 23) + 1314220021721
    return iso(datetime.fromtimestamp(ms / 1000, timezone.utc))


def parse_num(s):
    """'7,750' -> (7750, False); '26K' / '1.2 K' -> (26000, True); devuelve (valor, redondeado)."""
    if s is None:
        return None, False
    s = str(s).strip().replace(" ", "")
    m = re.fullmatch(r"([\d.]+)K", s)
    if m:
        return int(round(float(m.group(1)) * 1000)), True
    return float(s.replace(",", "")) if "." in s.replace(",", "") else int(s.replace(",", "")), False


def hms(s: str | None) -> int | None:
    if not s:
        return None
    m = re.fullmatch(r"(\d+)h:(\d+)m:(\d+)s", s)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def mp4_info(path: Path):
    """(duración s, ancho, alto, fps, fotogramas) del MP4, o Nones si no hay PyAV."""
    try:
        import av  # type: ignore
    except ImportError:
        return None, None, None, None, None
    try:
        with av.open(str(path)) as c:
            v = c.streams.video[0]
            return (round(c.duration / 1_000_000, 2) if c.duration else None, v.codec_context.width,
                    v.codec_context.height, round(float(v.average_rate), 3), v.frames or None)
    except Exception:
        return None, None, None, None, None


def leer_log(txt: str):
    """Analiza un log de Blender. Las marcas de tiempo vuelven a cero cuando el log junta varias sesiones.

    Devuelve dict con: sesiones, duración total (suma de la última marca de cada sesión), fotogramas
    guardados, primer y último número de fotograma, segundos hasta el primer guardado (carga + preparación
    + primer fotograma) y los intervalos entre guardados consecutivos dentro de cada sesión."""
    ts_re = re.compile(r"^(?:(\d+):)?(\d+):(\d+\.\d+)\s")
    num_re = re.compile(r"[\\/]f?(\d+)\.(?:png|jpg|jpeg|exr)'")
    sesiones, ult, prev_save = [], None, None
    intervalos, primeros, nums = [], [], []
    for line in txt.splitlines():
        m = ts_re.match(line)
        if not m:
            continue
        t = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        if ult is None or t < ult - 1:  # empieza otra sesión de Blender
            if ult is not None:
                sesiones.append(ult)
            prev_save = None
        ult = t
        if "Saved: '" in line:
            n = num_re.search(line)
            if n:
                nums.append(int(n.group(1)))
            if prev_save is None:
                primeros.append(t)
            else:
                intervalos.append(t - prev_save)
            prev_save = t
    if ult is not None:
        sesiones.append(ult)
    return dict(sesiones=len(sesiones), total=round(sum(sesiones), 1) if sesiones else None,
                frames=txt.count("Saved: '"), primer_num=min(nums) if nums else None,
                ultimo_num=max(nums) if nums else None,
                arranque=round(primeros[0], 1) if primeros else None, intervalos=intervalos)


VENTANAS = {"1h": 60, "24h": 1440, "72h": 4320, "7d": 10080, "30d": 43200}


def agregar_cortes_historicos(pubs, snaps, yt_curvas, tt_series):
    """Cortes 1h/24h/72h/7d desde las curvas de YouTube y series de TikTok.

    observed_at = instante al que se refiere el valor según el panel (no la hora de la consulta,
    que va en notes). Solo se asigna target_window cuando el punto coincide con la ventana."""
    pid_de = {(p["platform"].split("_")[0], p["platform_post_id"]): p for p in pubs}

    def fila(p, window, target_at, observed_at, metric, value, scope, src_type, ref, notes):
        snaps.append(dict(publication_id=p["publication_id"], target_window=window, target_at=target_at,
                          observed_at=observed_at, metric_name=metric, metric_value=value, metric_unit="count",
                          metric_scope=scope, source_type=src_type, source_ref=ref, notes=notes))

    for nombre in [yt_curvas]:
        if not (RAW / nombre).is_file():
            continue
        yt = json.loads((RAW / nombre).read_text(encoding="utf-8"))
        for vid, d in yt["videos"].items():
            p = pid_de[("youtube", vid)]
            pub = datetime.strptime(d["pub"], "%Y-%m-%d %H:%M").replace(tzinfo=EC)
            consulta = d["last"][0]
            for w, (t, v) in d["cuts"].items():
                punto = datetime.strptime(t, "%Y-%m-%d %H:%M").replace(tzinfo=EC)
                target = pub + timedelta(minutes=VENTANAS[w])
                dif = int((punto - target).total_seconds() // 60)
                fila(p, w, iso(target), iso(punto), "youtube_views_analytics", v, "acumulado_publicacion", "panel_nativo",
                     f"raw/{nombre}",
                     f"valor del gráfico 'Desde que se publicó' en el punto '{t}'; diferencia con la ventana {dif} min; "
                     f"leído el {consulta}; la publicación según el panel fue {d['pub']}")

    for nombre in [tt_series]:
        if not (RAW / nombre).is_file():
            continue
        tt = json.loads((RAW / nombre).read_text(encoding="utf-8"))
        for vid, d in tt["daily"].items():
            p = pid_de[("tiktok", vid)]
            for day, v in zip(d["days"], d["views"]):
                fin = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=EC) + timedelta(days=1)
                fila(p, None, None, iso(fin), "tiktok_views_chart", v, "intervalo_dia_calendario", "panel_nativo",
                     f"raw/{nombre}",
                     f"vistas del día {day} (día de calendario, -05:00 supuesto); el primer día empieza en la publicación; "
                     "la serie del gráfico no coincide con tiktok_views de la cabecera")
        for vid, d in tt["hourly"].items():
            p = pid_de[("tiktok", vid)]
            pub = datetime.fromisoformat(p["published_at"])
            consulta = datetime.fromisoformat(d["consulted_utc"].replace("Z", "+00:00"))
            transcurrido = (consulta - pub).total_seconds() / 60
            acum = 0
            for n, v in enumerate(d["views"]):
                acum += v
                if n == 0:
                    continue
                completa = n * 60 <= transcurrido
                fila(p, None, None, iso(pub + timedelta(hours=n)), "tiktok_views_chart", v,
                     "intervalo_hora_desde_publicacion", "panel_nativo", f"raw/{nombre}",
                     f"vistas entre la hora {n-1} y la {n} desde la publicación (casilla '{n}h')"
                     + ("" if completa else "; casilla incompleta en el momento de la consulta"))
                for w, m in VENTANAS.items():
                    if m == n * 60 and completa:
                        fila(p, w, iso(pub + timedelta(minutes=m)), iso(pub + timedelta(minutes=m)),
                             "tiktok_views_chart", acum, "acumulado_publicacion", "derivado_de_panel", f"raw/{nombre}",
                             f"suma de las casillas 0h–{n}h del gráfico horario, leído el {iso(consulta)}; "
                             "no comparable con tiktok_views de la cabecera")


def write(name, fields, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})
    print(f"{name}: {len(rows)} filas")


def main():

    # ------------------------------------------------------------ videos.csv
    videos = []
    for vid, title, fmt, uni, ep, folder, mp4, status, note in VIDEOS:
        dur, ref = None, f"{folder}"
        w = h = fps = nfr = None
        if mp4:
            p = RAIZ / folder / mp4
            if p.is_dir():  # nombres con tildes: se toma el único .mp4 de Video/
                cands = sorted(p.glob("*.mp4"))
                p = cands[0] if cands else p
            if p.is_file():
                dur, w, h, fps, nfr = mp4_info(p)
                ref = str(p.relative_to(RAIZ)).replace("\\", "/")
        eng, dev, smp, rw, rh, rref = RENDER[vid]
        videos.append(dict(video_id=vid, channel="ING", title=title, format=fmt, universe=uni,
                           episode_number=ep, duration_seconds=dur, created_at=None, approved_at=None,
                           status=status, source_type="archivo_local" if dur else "documento_proyecto",
                           source_ref=(ref + (f" · {note}" if note else "")).strip(),
                           master_width=w, master_height=h, master_fps=fps, master_frames=nfr,
                           render_engine=eng, render_device=dev, render_samples=smp,
                           render_width=rw, render_height=rh, render_source_ref=rref))
    write("videos.csv", ["video_id", "channel", "title", "format", "universe", "episode_number",
                         "duration_seconds", "created_at", "approved_at", "status", "source_type", "source_ref",
                         "master_width", "master_height", "master_fps", "master_frames",
                         "render_engine", "render_device", "render_samples", "render_width", "render_height",
                         "render_source_ref"], videos)

    # ------------------------------------------------------ publications.csv
    pubs, snaps = [], []
    n = 0

    ya = {}  # (plataforma, post_id) -> publication_id, para lecturas repetidas en lotes posteriores

    def new_pub(video_id, platform, post_id, published_at, src_type, src_ref, notes=""):
        nonlocal n
        if (platform, post_id) in ya:
            return ya[(platform, post_id)]
        n += 1
        pid = f"ING-PUB-{n:03d}"
        pubs.append(dict(publication_id=pid, video_id=video_id, platform=platform, platform_post_id=post_id,
                         published_at=published_at, status="publicada", source_type=src_type,
                         source_ref=src_ref, notes=notes))
        ya[(platform, post_id)] = pid
        return pid

    def snap(pid, observed, metric, value, unit, scope, src_type, src_ref, notes="", window=None):
        """Lectura de cabecera. Con window ("1h"…) y la lectura a menos de TOLERANCIA_VENTANA_MIN de la
        ventana, la fila lleva target_window; si no, queda como observación adicional fuera de ventana."""
        if value is None:
            return
        tw = ta = None
        pref = "observación adicional fuera de ventana; "
        if window:
            pub = datetime.fromisoformat(next(p["published_at"] for p in pubs if p["publication_id"] == pid))
            target = pub + timedelta(minutes=VENTANAS[window])
            dif = round((datetime.fromisoformat(observed) - target).total_seconds() / 60)
            if abs(dif) <= TOLERANCIA_VENTANA_MIN:
                tw, ta = window, iso(target)
                pref = f"lectura de la cabecera a la hora de la ventana {window}; diferencia con la ventana {dif:+d} min; "
            else:
                pref += f"leída para la ventana {window} pero con {dif:+d} min de diferencia (más que la tolerancia); "
        snaps.append(dict(publication_id=pid, target_window=tw, target_at=ta, observed_at=observed,
                          metric_name=metric, metric_value=value, metric_unit=unit, metric_scope=scope,
                          source_type=src_type, source_ref=src_ref,
                          notes=(pref + notes).strip("; ")))

    def cargar(nombre, vacio):
        return json.loads((RAW / nombre).read_text(encoding="utf-8")) if (RAW / nombre).is_file() else vacio

    for lote in LOTES:
        tt = cargar(lote["tt"], {"videos": []})
        yt = cargar(lote["yt"], {"videos": []})
        ig = cargar(lote["ig"], {"fields": [], "reels": []})

        # TikTok: hora exacta = 32 bits altos del ID (coincide al minuto con 'Creada el' del panel)
        for v in sorted(tt["videos"], key=lambda x: int(x["id"])):
            pid = new_pub(TT_MAP[v["id"]], "tiktok", v["id"], tiktok_time(v["id"]), "id_plataforma_decodificado",
                          f"raw/{lote['tt']}; ID>>32 = epoch; contrastado con 'Creada el' {v['created_list']}")
            ref = f"raw/{lote['tt']}"
            TT_OBS, win = v.get("observed", lote["tt_obs"]), v.get("target_window")
            h = v["header"]
            for metric, raw in zip(["views", "likes", "comments", "shares", "saves"], h):
                val, rounded = parse_num(raw)
                snap(pid, TT_OBS, f"tiktok_{metric}", val, "count", "acumulado_publicacion", "panel_nativo", ref,
                     f"el panel muestra '{raw}', redondeado" if rounded else "", window=win)
            snap(pid, TT_OBS, "tiktok_total_watch_time", hms(v.get("total_watch")), "seconds", "acumulado_publicacion",
                 "panel_nativo", ref, f"panel: {v.get('total_watch')}", window=win)
            snap(pid, TT_OBS, "tiktok_avg_watch_time", v.get("avg_watch_s"), "seconds", "acumulado_publicacion", "panel_nativo", ref, window=win)
            snap(pid, TT_OBS, "tiktok_watched_full_video", v.get("full_watch_pct"), "percent", "acumulado_publicacion", "panel_nativo", ref, window=win)
            snap(pid, TT_OBS, "tiktok_new_followers", v.get("new_followers"), "count", "acumulado_publicacion", "panel_nativo", ref, window=win)
            snap(pid, TT_OBS, "tiktok_traffic_for_you", v.get("fyp_pct"), "percent", "acumulado_publicacion", "panel_nativo", ref, window=win)

        # YouTube: hora = inicio del gráfico 'Desde que se publicó' (precisión al minuto)
        for v in sorted(yt["videos"], key=lambda x: x["chart_start"]):
            video_id, part = YT_MAP[v["id"]]
            start = datetime.strptime(v["chart_start"], "%Y-%m-%d %H:%M").replace(tzinfo=EC)
            end = datetime.strptime(v["chart_end"], "%Y-%m-%d %H:%M").replace(tzinfo=EC)
            plat = "youtube_shorts" if v["type"] == "short" else "youtube"
            pid = new_pub(video_id, plat, v["id"], iso(start), "panel_nativo",
                          f"raw/{lote['yt']}; inicio del eje del gráfico 'Desde que se publicó' (al minuto); lista: {v['date_list']}",
                          part or "")
            ref = f"raw/{lote['yt']}"
            YT_LIST_OBS = v.get("observed_list", lote["yt_list_obs"])
            snap(pid, YT_LIST_OBS, "youtube_views_content_list", v["list_views"], "count", "acumulado_publicacion",
                 "panel_nativo", ref + " (lista de contenido)")
            snap(pid, YT_LIST_OBS, "youtube_comments", v["list_comments"], "count", "acumulado_publicacion",
                 "panel_nativo", ref + " (lista de contenido)")
            obs = iso(end)
            val, rounded = parse_num(v["an_views"])
            snap(pid, obs, "youtube_views_analytics", val, "count", "acumulado_publicacion", "panel_nativo", ref,
                 (f"el panel muestra '{v['an_views']}', redondeado; " if rounded else "") +
                 "incluye visualizaciones en compañía en TV según aviso del panel")
            snap(pid, obs, "youtube_watch_time", v["watch_hours"], "hours", "acumulado_publicacion", "panel_nativo", ref,
                 "una cifra decimal")
            snap(pid, obs, "youtube_subscribers_net", v["subs"], "count", "acumulado_publicacion", "panel_nativo", ref)
            snap(pid, obs, "youtube_shorts_stayed_to_watch", v.get("stayed_pct"), "percent", "acumulado_publicacion",
                 "panel_nativo", ref, "'Se quedaron para mirar'")
            snap(pid, obs, "youtube_likes", v.get("likes"), "count", "acumulado_publicacion", "panel_nativo", ref)
            snap(pid, obs, "youtube_impressions", v.get("impressions"), "count", "acumulado_publicacion", "panel_nativo", ref)
            snap(pid, obs, "youtube_impressions_ctr", v.get("ctr_pct"), "percent", "acumulado_publicacion", "panel_nativo", ref)

        # Instagram: hora = media_id >> 23 sobre la época de Instagram
        names = ig["fields"]
        for row in sorted(ig["reels"], key=lambda r: int(r["media_id"] if isinstance(r, dict) else r[1])):
            r = row if isinstance(row, dict) else dict(zip(names, row))
            video_id, part = IG_MAP[r["shortcode"]]
            pid = new_pub(video_id, "instagram", r["shortcode"], ig_time(r["media_id"]), "id_plataforma_decodificado",
                          f"raw/{lote['ig']}; media_id {r['media_id']} (>>23 + época IG)", part or "")
            ref = f"raw/{lote['ig']}"
            IG_OBS, win = r.get("observed") or lote["ig_obs"], r.get("target_window")
            for k, unit, label in [("views", "count", "Visualizaciones"), ("views_followers_pct", "percent", "Visualizaciones de seguidores"),
                                   ("viewers", "count", "Espectadores"), ("interactions", "count", "Interacciones"),
                                   ("likes", "count", "Me gusta"), ("comments", "count", "Comentarios"),
                                   ("saves", "count", "Veces que se guardó"), ("shares", "count", "Veces que se compartió"),
                                   ("accounts_engaged", "count", "Cuentas que interactuaron"),
                                   ("profile_activity", "count", "Actividad del perfil"), ("follows", "count", "Seguidores (perfil)")]:
                snap(pid, IG_OBS, f"instagram_{k}", r.get(k), unit, "acumulado_publicacion", "panel_nativo", ref, f"etiqueta: {label}", window=win)

        # Cortes de las curvas y series de este lote, al final de sus filas (las de lotes anteriores no se mueven).
        agregar_cortes_historicos(pubs, snaps, lote["yt_curvas"], lote["tt_series"])


    fuera = {p["publication_id"] for p in pubs if p["platform"] == "tiktok" and p["platform_post_id"] in TT_BORRADOS}
    pubs = [p for p in pubs if p["publication_id"] not in fuera]
    snaps = [r for r in snaps if r["publication_id"] not in fuera]
    write("publications.csv",["publication_id", "video_id", "platform", "platform_post_id", "published_at",
                               "status", "source_type", "source_ref", "notes"], pubs)
    write("performance_snapshots.csv", ["publication_id", "target_window", "target_at", "observed_at", "metric_name",
                                        "metric_value", "metric_unit", "metric_scope", "source_type", "source_ref",
                                        "notes"], snaps)

    # ---------------------------------------------------- production_runs.csv
    folder_to_vid = {v[5]: v[0] for v in VIDEOS}
    folder_to_vid[f"{TE}/EXP001_Pueblo_0317_Parte_I"] = "ING-007"
    runs = []
    logs = []
    for folder, vid in folder_to_vid.items():
        base = RAIZ / folder
        if base.is_dir():
            logs += [(vid, p) for p in base.rglob("*.log")]
    corto = {k for k, v in RENDER.items() if v is _CORTO}
    for vid, p in sorted(logs, key=lambda x: (x[0], os.path.getmtime(x[1]))):
        txt = p.read_text(encoding="utf-8", errors="replace")
        info = leer_log(txt)
        is_blender = "Blender" in txt or " render " in txt or "| Saved:" in txt
        frames = info["frames"]
        end = datetime.fromtimestamp(os.path.getmtime(p), timezone.utc)
        dur = info["total"] if is_blender else None
        # Los logs de U1 y Terror se copiaron en bloque el 2026-12-01 18:44–18:48: su mtime es de la copia.
        copia = COPIA_INI <= end <= COPIA_FIN
        # Con varias sesiones en un log no se sabe cuánto hubo entre ellas: solo se da la hora de fin.
        start = iso(end - timedelta(seconds=dur)) if (dur and not copia and info["sesiones"] == 1) else None
        stage = p.stem
        ref = str(p.relative_to(RAIZ)).replace(chr(92), "/")
        ref += ("; sin hora fiable: la fecha del archivo es de la copia del 2026-12-01" if copia
                else "; ended_at = fecha de modificación del log")
        if dur:
            ref += f"; duración = suma de la última marca de tiempo de cada sesión de Blender ({info['sesiones']})"

        # Motor y resolución: solo cuando el script que generó ese log los fija sin ambigüedad.
        eng = dev = smp = rx = ry = None
        r_eng, r_dev, r_smp, r_w, r_h, _ = RENDER[vid]
        if frames:
            if stage in ETAPAS_FINAL:
                eng, dev, smp, rx, ry = r_eng, r_dev, r_smp, r_w, r_h
            elif vid in corto and (stage.startswith(("fotos", "laminas", "render_parche"))):
                eng, dev, smp, rx, ry = r_eng, r_dev, r_smp, r_w, r_h   # corto.py no cambia el % en fotos
            elif r_eng == "EEVEE" and vid not in corto:
                eng, dev = "EEVEE", "GPU"   # U1 y Terror solo usan EEVEE; resolución y muestras varían por modo
        iv = info["intervalos"]
        steady = round(sum(iv) / len(iv), 3) if iv else None
        med = round(sorted(iv)[len(iv) // 2], 3) if iv else None
        total_pf = round(dur / frames, 3) if (dur and frames) else None
        runs.append(dict(video_id=vid, stage=stage,
                         tool="Blender 5.3.0" if "Blender 5.3" in txt else ("Blender" if is_blender else None),
                         started_at=start, ended_at=None if copia else iso(end), duration_seconds=dur,
                         status="completado" if "Blender quit" in txt else None,
                         source_type="log_produccion", source_ref=ref,
                         engine=eng, device=dev, samples=smp, res_x=rx, res_y=ry,
                         frames_processed=frames if is_blender else None,
                         first_frame_number=info["primer_num"], last_frame_number=info["ultimo_num"],
                         blender_sessions=info["sesiones"] if is_blender else None,
                         startup_plus_first_frame_s=info["arranque"],
                         s_per_frame_total=total_pf, s_per_frame_steady=steady, s_per_frame_median=med))
    for vid, fr_, secs, spf, ref in RENDERS_ANOTADOS:
        e, d, s_, w_, h_, _ = RENDER[vid]
        runs.append(dict(video_id=vid, stage="render_final", tool="Blender 5.3.0", duration_seconds=secs,
                         status="completado", source_type="anotacion_manual",
                         source_ref=ref + "; log borrado tras publicar; cifras aproximadas",
                         engine=e, device=d, samples=s_, res_x=w_, res_y=h_, frames_processed=fr_,
                         s_per_frame_total=spf))
    runs.sort(key=lambda r: (r["video_id"], r["source_type"] != "anotacion_manual"))
    for i, r in enumerate(runs, 1):
        r["run_id"] = f"ING-RUN-{i:03d}"
    # Solapes con otros procesos de Blender registrados (carga concurrente: el tiempo no es comparable).
    con_hora = [(datetime.fromisoformat(r["started_at"]), datetime.fromisoformat(r["ended_at"]), r)
                for r in runs if r.get("started_at") and r.get("ended_at")]
    for a0, a1, a in con_hora:
        otros = [b["run_id"] for b0, b1, b in con_hora if b is not a and b0 < a1 and a0 < b1]
        a["overlapping_runs"] = " ".join(otros) or "ninguno_registrado"
    write("production_runs.csv", ["run_id", "video_id", "stage", "tool", "started_at", "ended_at",
                                  "duration_seconds", "status", "source_type", "source_ref",
                                  "engine", "device", "samples", "res_x", "res_y", "frames_processed",
                                  "first_frame_number", "last_frame_number", "blender_sessions",
                                  "startup_plus_first_frame_s", "s_per_frame_total", "s_per_frame_steady",
                                  "s_per_frame_median", "overlapping_runs", "energy_wh", "energy_scope",
                                  "energy_method"], runs)

    # ---------------------------------------------------- quality_audits.csv
    audits = [dict(audit_id=f"ING-AUD-{i:03d}", video_id=v, run_id=None, audited_at=None, criterion=c, result=r,
                   reviewer_role=role, notes=None, source_type="documento_proyecto", source_ref=ref)
              for i, (v, c, r, role, ref) in enumerate(AUDITS, 1)]
    write("quality_audits.csv", ["audit_id", "video_id", "run_id", "audited_at", "criterion", "result",
                                 "reviewer_role", "notes", "source_type", "source_ref"], audits)

    # ------------------------------------------------------------ costs.csv
    write("costs.csv", ["cost_id", "video_id", "run_id", "incurred_at", "category", "amount", "currency",
                        "amount_type", "source_type", "source_ref"], [])


if __name__ == "__main__":
    main()
