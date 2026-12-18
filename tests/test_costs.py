import json
import sqlite3
from collections import defaultdict

from hitl_analytics import tables
from hitl_analytics.build_db import build
from hitl_analytics.costs import build as build_costs
from hitl_analytics.usage import Aggregator, claude_cost, codex_cost, load_prices, scan_claude


def test_claude_cost_uses_official_prices():
    p = load_prices()
    u = {"input_tokens": 1_000_000, "cache_creation_input_tokens": 1_000_000,
         "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000, "ephemeral_5m_input_tokens": 0},
         "cache_read_input_tokens": 1_000_000, "output_tokens": 1_000_000}
    assert round(claude_cost("claude-opus-5-5", u, p), 4) == 4 + 8 + 0.2 + 20


def test_codex_long_context_tier():
    p = load_prices()
    inc = {"input_tokens": 1_000_000, "cached_input_tokens": 0, "output_tokens": 0}
    assert codex_cost("gpt-6.2-sol", inc, 100_000, p) == 2.0
    assert codex_cost("gpt-6.2-sol", inc, 300_000, p) == 4.0


def test_subscriptions_are_fully_allocated():
    """Lo repartido a II más lo que va a otros proyectos suma lo pagado: no se crea ni se pierde dinero."""
    _, costs = build_costs("2026-12-17")
    paid = defaultdict(float)
    for c in costs:
        if c["amount_type"] == "prorrateo_suscripcion" and c["category"].startswith("voz_elevenlabs"):
            paid["elevenlabs"] += c["amount"]
    assert abs(paid["elevenlabs"] - 12.0) < 0.01
    assert all(c["amount"] >= 0 for c in costs)


def test_no_conversation_text_in_usage_snapshot():
    rows = tables.read("agent_usage")
    assert rows, "agent_usage vacío"
    assert set(rows[0]) == set(tables.SCHEMAS["agent_usage"])
    assert {r["scope"] for r in rows} <= {"ingenieria_innecesaria", "otra_marca", "otros_proyectos"}


def test_reference_rule(tmp_path):
    """Un mensaje que menciona un episodio ya publicado hace días cuenta como referencia, no como producción."""
    proj = tmp_path / "C--x-Ingenieria-Innecesaria"
    proj.mkdir()
    lines = [
        {"type": "user", "timestamp": "2026-12-01T10:00:00Z", "message": {"content": "hagamos U2_EP001"}},
        {"type": "assistant", "timestamp": "2026-12-01T10:01:00Z",
         "message": {"id": "a", "model": "claude-opus-5-5", "content": [],
                     "usage": {"input_tokens": 10, "output_tokens": 10}}},
        {"type": "assistant", "timestamp": "2026-12-15T10:01:00Z",
         "message": {"id": "b", "model": "claude-opus-5-5", "content": [],
                     "usage": {"input_tokens": 10, "output_tokens": 10}}},
    ]
    (proj / "s1.jsonl").write_text("\n".join(json.dumps(x) for x in lines), encoding="utf-8")
    agg = Aggregator()
    scan_claude(agg, tmp_path, load_prices())
    acts = {(r["activity"], r["video_id"]) for r in agg.table() if r["requests"]}
    assert ("produccion", "ING-010") in acts
    assert ("referencia", "") in acts


def test_video_cost_view(tmp_path):
    db = tmp_path / "c.sqlite"
    build(db)
    con = sqlite3.connect(db)
    total, overhead = con.execute("SELECT SUM(paid_total), SUM(overhead_share) FROM v_video_cost").fetchone()
    paid = con.execute("""SELECT SUM(amount) FROM costs
                          WHERE amount_type IN ('prorrateo_suscripcion', 'pago_real')""").fetchone()[0]
    assert abs(total - paid) < 0.05          # el reparto de gastos generales no inventa ni pierde dinero
    assert overhead > 0
