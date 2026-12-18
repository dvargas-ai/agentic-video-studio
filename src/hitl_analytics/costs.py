"""Costes por video a partir del uso de los agentes, las suscripciones, las voces y el render.

Tipos de importe (costs.amount_type):
- prorrateo_suscripcion  parte de un plan de tarifa fija, repartida según el uso equivalente en API del
                         periodo. Es provisional mientras el periodo de facturación no ha terminado.
- pago_real              importe pagado tal cual (p. ej. 0 en las voces gratuitas de Gemini).
- estimado_supuesto      electricidad del render: horas × potencia supuesta × tarifa supuesta.
- equivalente_api        lo que costaría el mismo uso pagando la API por token (referencia, no dinero pagado).
"""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, datetime

from . import tables
from .config import CATALOG, CHANNEL, RAW
from .usage import USAGE_COLS

AGENT_SERVICE = {"claude_code": "claude", "codex": "chatgpt"}
CATEGORY = {"claude_code": "agente_claude_code", "codex": "agente_codex"}


def _csv(path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_usage(snapshot: str) -> list[dict]:
    rows = _csv(RAW / snapshot / f"agent_usage_{snapshot}.csv")
    for r in rows:
        for c in USAGE_COLS[6:-1]:
            r[c] = int(r[c])
        r["api_equivalent_usd"] = float(r["api_equivalent_usd"])
    return rows


def _day(d: str) -> str:
    return f"{d}T00:00:00-05:00"


def build(snapshot: str) -> tuple[list[dict], list[dict]]:
    """Devuelve (agent_usage, costs) para el corte indicado."""
    usage = load_usage(snapshot)
    subs = _csv(CATALOG / "subscriptions.csv")
    assume = {r["name"]: r for r in _csv(CATALOG / "assumptions.csv")}
    cutoff = date.fromisoformat(snapshot)
    costs: list[dict] = []
    ref_usage = f"raw/{snapshot}/agent_usage_{snapshot}.csv"

    # ---------------------------------------------------------------- agentes (suscripciones)
    for agent, service in AGENT_SERVICE.items():
        for s in (x for x in subs if x["service"] == service):
            start, end = s["period_start"], s["period_end"]
            inside = [u for u in usage if u["agent"] == agent and start <= u["usage_date"] <= end]
            total = sum(u["api_equivalent_usd"] for u in inside)
            if not total:
                continue
            ii = defaultdict(float)
            for u in inside:
                if u["scope"] == "ingenieria_innecesaria":
                    ii[(u["video_id"], u["activity"])] += u["api_equivalent_usd"]
            ii_share = sum(ii.values()) / total
            provisional = date.fromisoformat(end) > cutoff
            note = (f"{s['plan']} ${s['paid_usd']} ({start} a {end}) repartido por uso equivalente en API; "
                    f"Ingeniería Innecesaria = {ii_share:.1%} del uso del periodo"
                    + ("; PROVISIONAL: el periodo sigue abierto" if provisional else ""))
            for (vid, activity), w in sorted(ii.items()):
                costs.append(dict(video_id=vid or None, incurred_at=_day(s["paid_at"] or start),
                                  category=CATEGORY[agent] + ("" if vid else f"_{activity}"),
                                  amount=round(float(s["paid_usd"]) * w / total, 4), currency="USD",
                                  amount_type="prorrateo_suscripcion", source_type="derivado_de_registros",
                                  source_ref=f"{ref_usage}; data/catalog/subscriptions.csv; {note}"))
        # Equivalente API por video (solo producción directa)
        per_vid = defaultdict(float)
        for u in usage:
            if u["agent"] == agent and u["video_id"]:
                per_vid[u["video_id"]] += u["api_equivalent_usd"]
        for vid, usd in sorted(per_vid.items()):
            costs.append(dict(video_id=vid, incurred_at=None, category=CATEGORY[agent], amount=round(usd, 4),
                              currency="USD", amount_type="equivalente_api", source_type="derivado_de_registros",
                              source_ref=f"{ref_usage}; precios oficiales en data/catalog/assumptions.csv; "
                                         "referencia: no es dinero pagado"))

    # ---------------------------------------------------------------- voces
    videos = {v["episode_number"]: v["video_id"] for v in tables.read("videos")}
    voices = [v for v in _csv(CATALOG / "voices.csv") if v["episode_number"] in videos]
    # Cada pago se reparte solo entre las voces generadas dentro de su periodo, por caracteres del guion.
    for s in (s for s in subs if s["service"] == "elevenlabs"):
        el = [v for v in voices if v["voice_provider"] == "elevenlabs"
              and s["period_start"] <= v["voice_date"] <= s["period_end"]]
        chars = sum(int(v["script_chars"]) for v in el)
        provisional = s["period_end"] >= snapshot
        for v in el:
            costs.append(dict(video_id=videos[v["episode_number"]], incurred_at=_day(s["paid_at"] or s["period_start"]),
                              category="voz_elevenlabs",
                              amount=round(float(s["paid_usd"]) * int(v["script_chars"]) / chars, 4), currency="USD",
                              amount_type="prorrateo_suscripcion", source_type="derivado_de_registros",
                              source_ref=f"ElevenLabs {s['plan']} (${float(s['paid_usd']):g}, {s['period_start']} → "
                                         f"{s['period_end']}) repartido por caracteres del guion entre las voces del "
                                         f"periodo ({v['script_chars']} de {chars}); las tomas repetidas no se cuentan"
                                         + ("; PROVISIONAL: el periodo sigue abierto" if provisional else "")
                                         + "; data/catalog/voices.csv"))
    for v in voices:
        vid = videos[v["episode_number"]]
        if v["voice_provider"] == "elevenlabs":
            continue
        else:
            costs.append(dict(video_id=vid, incurred_at=None, category="voz_gemini", amount=0, currency="USD",
                              amount_type="pago_real", source_type="anotacion_manual",
                              source_ref="data/catalog/subscriptions.csv: voces de Gemini gratis según el propietario"))

    # ---------------------------------------------------------------- electricidad del render
    watts = float(assume["render_system_power"]["value"])
    price = float(assume["electricity_price"]["value"])
    secs, last = defaultdict(float), {}
    for r in tables.read("production_runs"):
        if r["tool"].startswith("Blender") and r["duration_seconds"]:
            secs[r["video_id"]] += float(r["duration_seconds"])
            if r["ended_at"]:
                last[r["video_id"]] = max(last.get(r["video_id"], r["ended_at"]), r["ended_at"])
    for vid, s in sorted(secs.items()):
        kwh = s / 3600 * watts / 1000
        costs.append(dict(video_id=vid, incurred_at=last.get(vid), category="electricidad_render",
                          amount=round(kwh * price, 5), currency="USD", amount_type="estimado_supuesto",
                          source_type="derivado_de_registros",
                          source_ref=f"production_runs: {s / 3600:.2f} h de Blender × {watts:g} W supuestos × "
                                     f"{price} USD/kWh (data/catalog/assumptions.csv)"))

    costs.sort(key=lambda c: (c["video_id"] or "~", c["category"], c["amount_type"]))
    for i, c in enumerate(costs, 1):
        c["cost_id"] = f"{CHANNEL}-COST-{i:03d}"
        c["run_id"] = None
    agent_usage = [dict(u, snapshot=snapshot) for u in usage]
    return agent_usage, costs


def update(snapshot: str) -> dict:
    agent_usage, costs = build(snapshot)
    tables.write("agent_usage", agent_usage)
    tables.write("costs", costs)
    return dict(agent_usage=len(agent_usage), costs=len(costs))
