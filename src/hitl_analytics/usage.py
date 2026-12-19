"""Uso de los agentes (Claude Code y Codex) leído de sus registros locales y asignado a cada video.

Privacidad: de cada registro solo se leen contadores de tokens, la hora, el modelo y las menciones de
episodio (U2_EPnnn). No se guarda texto de las conversaciones. Los demás proyectos del propietario
quedan como 'otros_proyectos', sin nombre.

Reglas de asignación (ver docs/costes.md):
- Cada mensaje del agente se asigna al último episodio mencionado en esa sesión.
- Si el mensaje es posterior a la primera publicación de ese episodio + 12 h, cuenta como 'referencia'
  (se está citando un episodio terminado, no produciéndolo) y va a gastos generales.
- Las sesiones de data/catalog/agent_sessions.csv tienen actividad fija (analítica, mantenimiento…)."""
from __future__ import annotations

import csv
import glob
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from . import tables
from .config import CATALOG, RAW, TZ

EP_RE = re.compile(r"U2_EP0(\d{2})")
II_MARKERS = ("Ingenieria_Innecesaria", "Ingenieria Innecesaria", "Ingeniería Innecesaria", "U2_EP")
OTHER_BRAND_MARKERS = ("CANAL NEW", "Archivo Inusual")
REFERENCE_GRACE = timedelta(hours=12)

USAGE_COLS = ["usage_date", "agent", "model", "scope", "activity", "video_id", "requests", "input_tokens",
              "cache_write_tokens", "cache_read_tokens", "output_tokens", "human_messages", "api_equivalent_usd"]


def load_prices() -> dict[str, float]:
    with (CATALOG / "assumptions.csv").open(encoding="utf-8", newline="") as f:
        return {r["name"]: float(r["value"]) for r in csv.DictReader(f)}


def claude_cost(model: str, u: dict, p: dict) -> float:
    key = {"claude-opus-5-5": "claude_opus_5_5", "claude-fable-5-2": "claude_fable_5_2",
           "claude-sonnet-5-5": "claude_sonnet_5_5"}.get(model)
    if not key:
        return 0.0
    cc = u.get("cache_creation") or {}
    w1h = cc.get("ephemeral_1h_input_tokens")
    w5m = cc.get("ephemeral_5m_input_tokens")
    total_w = u.get("cache_creation_input_tokens", 0)
    if w1h is None and w5m is None:
        w1h, w5m = total_w, 0          # Claude Code usa TTL de 1 h
    return (u.get("input_tokens", 0) * p[f"{key}_input"] + (w1h or 0) * p[f"{key}_cache_write_1h"]
            + (w5m or 0) * p[f"{key}_cache_write_5m"] + u.get("cache_read_input_tokens", 0) * p[f"{key}_cache_read"]
            + u.get("output_tokens", 0) * p[f"{key}_output"]) / 1e6


def codex_cost(model: str, inc: dict, last_input: int, p: dict) -> float:
    if not (model or "").startswith("gpt-6.2-sol"):
        return 0.0
    long = "long_" if last_input > 272_000 else ""
    cached = inc["cached_input_tokens"]
    fresh = max(inc["input_tokens"] - cached, 0)
    return (fresh * p[f"gpt_6_2_sol_{long}input"] + cached * p[f"gpt_6_2_sol_{long}cached_input"]
            + inc["output_tokens"] * p[f"gpt_6_2_sol_{long}output"]) / 1e6


def video_windows() -> tuple[dict[str, str], dict[str, datetime]]:
    """episodio -> video_id y video_id -> primera publicación."""
    ep2vid = {v["episode_number"]: v["video_id"] for v in tables.read("videos")}
    first: dict[str, datetime] = {}
    for p in tables.read("publications"):
        if p["published_at"]:
            t = datetime.fromisoformat(p["published_at"])
            first[p["video_id"]] = min(first.get(p["video_id"], t), t)
    return ep2vid, first


def session_activities(agent: str) -> dict[str, str]:
    with (CATALOG / "agent_sessions.csv").open(encoding="utf-8", newline="") as f:
        return {r["session_prefix"]: r["activity"] for r in csv.DictReader(f) if r["agent"] == agent}


class Aggregator:
    def __init__(self):
        self.ep2vid, self.first_pub = video_windows()
        self.rows: dict[tuple, dict] = defaultdict(lambda: dict.fromkeys(USAGE_COLS[6:], 0))

    def classify(self, scope: str, fixed: str | None, episode: str | None, ts: datetime) -> tuple[str, str | None]:
        if scope != "ingenieria_innecesaria":
            return "otros", None
        if fixed:
            return fixed, None
        vid = self.ep2vid.get(episode) if episode else None
        if vid is None:
            return "overhead_produccion", None
        fp = self.first_pub.get(vid)
        if fp and ts > fp + REFERENCE_GRACE:
            return "referencia", None
        return "produccion", vid

    def add(self, ts: datetime, agent: str, model: str, scope: str, activity: str, vid: str | None, **vals):
        key = (ts.astimezone(TZ).date().isoformat(), agent, model or "", scope, activity, vid or "")
        r = self.rows[key]
        for k, v in vals.items():
            r[k] += v

    def table(self) -> list[dict]:
        out = []
        for key, vals in sorted(self.rows.items()):
            row = dict(zip(USAGE_COLS[:6], key))
            row.update(vals)
            row["api_equivalent_usd"] = round(row["api_equivalent_usd"], 4)
            out.append(row)
        return out


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def scan_claude(agg: Aggregator, root: Path, prices: dict) -> None:
    fixed = session_activities("claude_code")
    seen_sessions, seen_msgs = set(), set()
    files = sorted(glob.glob(str(root / "*" / "*.jsonl")), key=os.path.getsize, reverse=True)
    for f in files:
        sid = Path(f).stem
        if sid in seen_sessions:           # el mismo chat copiado en dos carpetas al mover el proyecto
            continue
        seen_sessions.add(sid)
        scope = "ingenieria_innecesaria" if "Ingenieria-Innecesaria" in Path(f).parent.name else "otros_proyectos"
        act = next((a for pre, a in fixed.items() if sid.startswith(pre)), None)
        cur = None
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                eps = EP_RE.findall(line)
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                t, ts = o.get("type"), o.get("timestamp")
                if eps and t in ("user", "assistant"):
                    cur = "U2_EP0" + eps[-1]
                if not ts:
                    continue
                msg = o.get("message") or {}
                if t == "user" and not o.get("isSidechain") and isinstance(msg.get("content"), str):
                    c = msg["content"]
                    if not c.startswith(("This session is being continued", "<command", "<local-command",
                                         "<system-reminder", "Caveat:")):
                        when = _ts(ts)
                        activity, vid = agg.classify(scope, act, cur, when)
                        agg.add(when, "claude_code", "", scope, activity, vid, human_messages=1)
                    continue
                u = msg.get("usage")
                mid = msg.get("id") or o.get("uuid")
                if t != "assistant" or not u or mid in seen_msgs or msg.get("model") == "<synthetic>":
                    continue
                seen_msgs.add(mid)
                when = _ts(ts)
                activity, vid = agg.classify(scope, act, cur, when)
                agg.add(when, "claude_code", msg.get("model"), scope, activity, vid, requests=1,
                        input_tokens=u.get("input_tokens", 0), cache_write_tokens=u.get("cache_creation_input_tokens", 0),
                        cache_read_tokens=u.get("cache_read_input_tokens", 0), output_tokens=u.get("output_tokens", 0),
                        api_equivalent_usd=claude_cost(msg.get("model"), u, prices))


def scan_codex(agg: Aggregator, root: Path, prices: dict) -> None:
    for f in sorted(glob.glob(str(root / "**" / "*.jsonl"), recursive=True)):
        model, prev, cur_ep, scope = None, None, None, "otros_proyectos"
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if any(m in line for m in II_MARKERS):
                    scope = "ingenieria_innecesaria"
                elif any(m in line for m in OTHER_BRAND_MARKERS):
                    scope = "otra_marca"
                eps = EP_RE.findall(line)
                if eps:
                    cur_ep = "U2_EP0" + eps[-1]
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                p = o.get("payload") or {}
                if o.get("type") == "turn_context":
                    model = p.get("model") or model
                if p.get("type") != "token_count" or not p.get("info"):
                    continue
                tot = p["info"]["total_token_usage"]
                if prev is not None and tot == prev:
                    continue
                inc = {k: tot.get(k, 0) - (prev or {}).get(k, 0) for k in
                       ("input_tokens", "cached_input_tokens", "output_tokens")}
                prev = tot
                if all(v <= 0 for v in inc.values()):
                    continue
                last_in = (p["info"].get("last_token_usage") or {}).get("input_tokens", 0)
                when = _ts(o["timestamp"])
                activity, vid = agg.classify(scope, None, cur_ep, when)
                agg.add(when, "codex", model, scope, activity, vid, requests=1,
                        input_tokens=max(inc["input_tokens"] - inc["cached_input_tokens"], 0),
                        cache_read_tokens=inc["cached_input_tokens"], output_tokens=inc["output_tokens"],
                        api_equivalent_usd=codex_cost(model, inc, last_in, prices))


def collect(date: str, claude_root: Path | None = None, codex_root: Path | None = None) -> Path:
    """Escanea los registros locales y guarda el agregado en data/raw/<fecha>/agent_usage_<fecha>.csv."""
    claude_root = claude_root or Path.home() / ".claude" / "projects"
    codex_root = codex_root or Path.home() / ".codex" / "sessions"
    prices = load_prices()
    agg = Aggregator()
    scan_claude(agg, claude_root, prices)
    scan_codex(agg, codex_root, prices)
    out = RAW / date / f"agent_usage_{date}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=USAGE_COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(agg.table())
    return out
