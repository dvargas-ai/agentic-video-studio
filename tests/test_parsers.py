from datetime import datetime
from pathlib import Path

import pytest

from hitl_analytics.config import TZ
from hitl_analytics.parsers import instagram as IG
from hitl_analytics.parsers import tiktok as TT
from hitl_analytics.parsers import youtube as YT
from hitl_analytics.parsers.common import parse_hms, parse_number

FIX = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def as_dict(metrics):
    return {m.name: m.value for m in metrics}


@pytest.mark.parametrize("raw, value, rounded", [
    ("27,538", 27538, False),
    ("27.6\xa0k", 27600, True),
    ("2.8K", 2800, True),
    ("80.8%", 80.8, False),
    ("+25", 25, False),
    ("<0.1%", None, False),
    ("--", None, False),
    ("", None, False),
])
def test_parse_number(raw, value, rounded):
    assert parse_number(raw) == (value, rounded)


def test_parse_hms():
    assert parse_hms("0h:53m:01s") == 3181
    assert parse_hms("1h:00m:00s") == 3600
    assert parse_hms("13.83s") is None


def test_youtube_overview_without_period_selector():
    metrics, published = YT.parse_overview(fixture("yt_overview_sin_selector.txt"))
    m = as_dict(metrics)
    assert published == datetime(2026, 12, 14, 17, 0, tzinfo=TZ)
    assert m["youtube_views_analytics"] == 27600          # abreviado en el panel
    assert m["youtube_watch_time"] == 116.1
    assert m["youtube_subscribers_net"] == 25
    assert m["youtube_shorts_stayed_to_watch"] == 80.8
    assert m["youtube_likes"] == 319
    assert m["youtube_unique_viewers_new_pct"] == 36
    rounded = next(x for x in metrics if x.name == "youtube_views_analytics")
    assert rounded.rounded and "redondeado" in rounded.notes[0]


def test_youtube_overview_with_period_selector():
    metrics, published = YT.parse_overview(fixture("yt_overview_con_selector.txt"))
    m = as_dict(metrics)
    assert published == datetime(2026, 11, 29, 18, 59, tzinfo=TZ)
    assert m["youtube_views_analytics"] == 38
    assert "youtube_unique_viewers_new_pct" not in m       # 'No hay suficientes datos'


def test_tiktok_realtime_layout():
    metrics, info = TT.parse_video(fixture("tt_layout_tiempo_real.txt"))
    m = as_dict(metrics)
    assert "data_as_of" not in info
    assert m["tiktok_views"] == 2827
    assert m["tiktok_total_watch_time"] == 65769
    assert m["tiktok_avg_watch_time"] == 16.36
    assert m["tiktok_watched_full_video"] == 21.7
    assert m["tiktok_traffic_for_you"] == 99.6


def test_tiktok_updated_layout_is_flagged_and_rounded():
    metrics, info = TT.parse_video(fixture("tt_layout_actualizado.txt"))
    views = next(x for x in metrics if x.name == "tiktok_views")
    assert info["data_as_of"] == "2026-12-16"
    assert views.value == 26000 and views.rounded
    assert any("no en tiempo real" in n for n in views.notes)


def test_tiktok_scheduled_post_uses_listing_time():
    obs = datetime(2026, 12, 17, 19, 38, tzinfo=TZ)
    when, how = TT.publication_time("7718978643074026773", "00:23 | texto | 17 dic, 18:00", obs)
    assert when == datetime(2026, 12, 17, 18, 0, tzinfo=TZ)
    assert "programada" in how
    when, how = TT.publication_time("7717089845218249992", "00:29 | texto | 8 dic, 19:10", obs)
    assert when.astimezone(TZ).replace(tzinfo=None) == datetime(2026, 12, 8, 19, 9, 55)
    assert how.startswith("ID")


def test_tiktok_listing_year_rollover():
    obs = datetime(2027, 1, 2, 10, 0, tzinfo=TZ)
    assert TT.listing_time("x | 30 dic, 18:00", obs).year == 2026


def test_instagram_thousands_separator():
    m = as_dict(IG.parse_insights(fixture("ig_insights_miles.txt")))
    assert m["instagram_views"] == 102041
    assert m["instagram_viewers"] == 71983
    assert m["instagram_views_followers_pct"] == 0.2


def test_instagram_missing_values_are_null_not_zero():
    m = as_dict(IG.parse_insights(fixture("ig_insights_sin_datos.txt")))
    assert m["instagram_views"] == 38
    assert "instagram_interactions" not in m               # el panel muestra '--'
    assert m["instagram_likes"] == 0                       # el panel muestra 0


def test_instagram_shortcode_to_media_id():
    assert IG.media_id_from_shortcode("DgU82GnR5cg") == 4041122366402041632
