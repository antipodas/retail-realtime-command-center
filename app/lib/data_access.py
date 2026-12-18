"""App data-access layer.

Wraps the SQL query library with Streamlit caching and a graceful DEMO_MODE
fallback. If the warehouse is unreachable (e.g. before `databricks auth login`),
the app switches to a small deterministic in-memory dataset derived from the same
generator so the UI still renders end-to-end for a walkthrough, clearly badged
as demo/offline so measured claims are never faked.
"""
from __future__ import annotations

import functools

import pandas as pd
from lib import queries as Q
from lib.db import healthcheck, schema_prefix

_HEALTH: dict | None = None


def connectivity() -> dict:
    global _HEALTH
    if _HEALTH is None:
        _HEALTH = healthcheck()
    return _HEALTH


def is_live() -> bool:
    return bool(connectivity().get("ok"))


# --- Active warehouse (user-selectable) + query log --------------------------
def active_warehouse_id() -> str | None:
    """The warehouse the app currently routes reads to (set via the sidebar)."""
    try:
        import streamlit as st
        return st.session_state.get("rt_active_warehouse_id")
    except Exception:
        return None


def _log_query(sql: str, elapsed_s: float | None = None) -> None:
    """Record the SQL the app issued + its round-trip time so the UI can show
    'queries run' with real latency per warehouse."""
    try:
        import streamlit as st
        log = st.session_state.setdefault("rt_query_log", [])
        ms = round(elapsed_s * 1000, 0) if elapsed_s is not None else None
        wid = active_warehouse_id()
        wname = _warehouse_name(wid)
        log.append({"sql": sql, "ms": ms, "warehouse": wname})
        if len(log) > 40:
            del log[: len(log) - 40]
    except Exception:
        pass


def _warehouse_name(wid: str | None) -> str:
    try:
        from config.loader import load
        for w in load().get("warehouses", []):
            if w["id"] == wid:
                return w["name"]
    except Exception:
        pass
    return "serving"


def query_log() -> list[dict]:
    try:
        import streamlit as st
        return list(st.session_state.get("rt_query_log", []))
    except Exception:
        return []


def clear_query_log() -> None:
    try:
        import streamlit as st
        st.session_state["rt_query_log"] = []
    except Exception:
        pass


def _cache(ttl: int = 30):
    """Use st.cache_data if streamlit present, else a no-op lru_cache."""
    try:
        import streamlit as st

        return st.cache_data(ttl=ttl, show_spinner=False)
    except Exception:
        def deco(fn):
            return functools.lru_cache(maxsize=64)(fn)
        return deco


def _render(sql: str, **fmt) -> str:
    c = schema_prefix()
    params = {"c": c}
    for key in ("days", "brand_filter", "region_filter", "channel_filter",
                "category_filter"):
        if "{" + key + "}" in sql:
            params[key] = fmt.get(key, "" if key != "days" else 7)
    params.update({k: v for k, v in fmt.items()})
    return sql.format(**params)


def _filter_clause(col: str, value: str | None) -> str:
    if not value or value == "All":
        return ""
    safe = value.replace("'", "''")
    return f"AND {col} = '{safe}'"


# ---------------------------------------------------------------------------
# Live queries (cached). Each returns a DataFrame.
# ---------------------------------------------------------------------------
def exec_headline(days: int = 7) -> pd.DataFrame:
    if not is_live():
        return _demo_headline()
    return _run(_render(Q.EXEC_KPI_HEADLINE, days=days))


def revenue_trend(days: int = 14) -> pd.DataFrame:
    if not is_live():
        return _demo_trend()
    return _run(_render(Q.EXEC_REVENUE_TREND, days=days))


def region_mix(days: int = 7) -> pd.DataFrame:
    if not is_live():
        return _demo_region_mix()
    return _run(_render(Q.EXEC_REGION_MIX, days=days))


def conversion_trend(days: int = 14) -> pd.DataFrame:
    if not is_live():
        return _demo_conv_trend()
    return _run(_render(Q.EXEC_CONVERSION_TREND, days=days))


def drilldown(days: int, brand: str, region: str, channel: str) -> pd.DataFrame:
    if not is_live():
        return _demo_drilldown(brand, region, channel)
    sql = _render(Q.DRILL_SALES, days=days,
                  brand_filter=_filter_clause("brand", brand),
                  region_filter=_filter_clause("region", region),
                  channel_filter=_filter_clause("channel_type", channel))
    return _run(sql)


def pulse_movers() -> pd.DataFrame:
    if not is_live():
        return _demo_pulse()
    return _run(_render(Q.PULSE_MOVERS))


def pulse_anomalies() -> pd.DataFrame:
    if not is_live():
        return _demo_pulse().head(6)
    return _run(_render(Q.PULSE_ANOMALIES))


def persona_segments(days: int = 7, region: str | None = None) -> pd.DataFrame:
    if not is_live():
        return _demo_segments()
    return _run(_render(Q.PERSONA_SEGMENTS, days=days,
                        region_filter=_filter_clause("region", region)))


def stock_aware_offers(brand: str | None = None, region: str | None = None) -> pd.DataFrame:
    if not is_live():
        return _demo_offers()
    return _run(_render(Q.PERSONA_STOCK_AWARE_OFFERS,
                        brand_filter=_filter_clause("h.brand", brand),
                        region_filter=_filter_clause("h.region", region)))


def segment_brand() -> pd.DataFrame:
    if not is_live():
        return _demo_segment_brand()
    return _run(_render(Q.PERSONA_SEGMENT_BRAND))


def low_stock_high_demand(region: str | None = None) -> pd.DataFrame:
    if not is_live():
        return _demo_low_stock()
    return _run(_render(Q.INV_LOW_STOCK_HIGH_DEMAND,
                        region_filter=_filter_clause("region", region)))


def margin_at_risk(region: str | None = None) -> pd.DataFrame:
    if not is_live():
        return _demo_margin_risk()
    return _run(_render(Q.INV_MARGIN_AT_RISK,
                        region_filter=_filter_clause("region", region)))


def markdown_candidates(region: str | None = None) -> pd.DataFrame:
    if not is_live():
        return _demo_margin_risk()
    return _run(_render(Q.INV_MARKDOWN_CANDIDATES,
                        region_filter=_filter_clause("region", region)))


def best_sellers(region: str | None = None) -> pd.DataFrame:
    if not is_live():
        return _demo_best_sellers()
    return _run(_render(Q.INV_BEST_SELLERS,
                        region_filter=("WHERE region = '%s'" % region) if region and region != "All" else ""))


def fulfillment_region() -> pd.DataFrame:
    if not is_live():
        return _demo_fulfillment()
    return _run(_render(Q.FULFILLMENT_REGION))


def fulfillment_nodes(region: str | None = None) -> pd.DataFrame:
    if not is_live():
        return _demo_fulfillment_nodes()
    return _run(_render(Q.FULFILLMENT_NODES,
                        region_filter=("WHERE region = '%s'" % region) if region and region != "All" else ""))


def campaign_perf() -> pd.DataFrame:
    if not is_live():
        return _demo_campaigns()
    return _run(_render(Q.CAMPAIGN_PERF))


def campaign_by_audience() -> pd.DataFrame:
    if not is_live():
        return _demo_campaign_audience()
    return _run(_render(Q.CAMPAIGN_BY_AUDIENCE))


def scenario_conversion_drop(region: str, brand: str) -> pd.DataFrame:
    if not is_live():
        return pd.DataFrame([{"conv_today": 0.018, "conv_avg": 0.031,
                              "stockout_skus": 14, "underperforming_campaigns": 1,
                              "fulfillment_pressure": 0.34}])
    # region/brand come from fixed dropdowns; escape single quotes defensively.
    r = str(region).replace("'", "''")
    b = str(brand).replace("'", "''")
    sql = Q.SCENARIO_CONVERSION_DROP.format(c=schema_prefix(), region=r, brand=b)
    return _run(sql)


def run_adhoc(sql: str, params: dict | None = None) -> pd.DataFrame:
    from lib.db import run_query

    wid = active_warehouse_id()
    cols, rows, elapsed = run_query(sql, params, warehouse_id=wid)
    _log_query(sql, elapsed)
    return pd.DataFrame(rows, columns=cols)


# ---------------------------------------------------------------------------
def _run(sql: str) -> pd.DataFrame:
    """Execute a read with NO caching, every panel issues a real query so the
    audience sees the true latency of the selected warehouse. Timing is recorded
    per query (see query_log) alongside the SQL."""
    import pandas as pd
    from lib.db import run_query

    wid = active_warehouse_id()
    cols, rows, elapsed = run_query(sql, warehouse_id=wid)
    _log_query(sql, elapsed)
    return pd.DataFrame(rows, columns=cols)


# ---------------------------------------------------------------------------
# DEMO_MODE fallbacks, deterministic, clearly synthetic, so the UI never breaks.
# ---------------------------------------------------------------------------
_REGIONS = ["Iberia", "Northern Europe", "Southern Europe", "Americas", "APAC"]
_BRANDS = ["AURORA", "MAISON", "PULSE", "TERRA", "LUME", "ORIGIN"]


def _demo_headline() -> pd.DataFrame:
    return pd.DataFrame([{"revenue": 48_920_000, "gross_profit": 25_140_000,
                          "units": 1_284_000, "margin_pct": 0.514,
                          "revenue_at_returns_risk": 3_120_000}])


def _demo_trend() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(7)
    hours = pd.date_range(end=pd.Timestamp.utcnow().floor("h"), periods=72, freq="h")
    base = 620000 + 260000 * np.sin(np.arange(72) / 3.4) + rng.normal(0, 40000, 72)
    rev = np.clip(base, 120000, None)
    return pd.DataFrame({"event_hour": hours, "revenue": rev,
                         "gross_profit": rev * 0.51,
                         "margin_pct": np.clip(0.51 + rng.normal(0, 0.02, 72), 0.4, 0.6)})


def _demo_region_mix() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(3)
    rev = rng.uniform(6e6, 15e6, len(_REGIONS))
    return pd.DataFrame({"region": _REGIONS, "revenue": rev,
                         "units": rev / 38, "margin_pct": rng.uniform(0.46, 0.56, len(_REGIONS))})


def _demo_drilldown(brand: str, region: str, channel: str) -> pd.DataFrame:
    """Offline fallback matching the DRILL_SALES columns
    (brand, region, channel_type, revenue, units, avg_discount, margin_pct),
    honoring the active filters so the UI feels responsive."""
    import numpy as np
    rng = np.random.default_rng(41)
    brands = [brand] if brand and brand != "All" else _BRANDS
    regions = [region] if region and region != "All" else _REGIONS
    channels = [channel] if channel and channel != "All" else ["store", "digital"]
    rows = []
    for b in brands:
        for r in regions:
            for ch in channels:
                rev = float(rng.uniform(3e5, 4e6))
                rows.append({"brand": b, "region": r, "channel_type": ch,
                             "revenue": rev, "units": rev / rng.uniform(30, 55),
                             "avg_discount": float(rng.uniform(0.03, 0.28)),
                             "margin_pct": float(rng.uniform(0.42, 0.58))})
    return pd.DataFrame(rows)


def _demo_conv_trend() -> pd.DataFrame:
    import numpy as np
    days = pd.date_range(end=pd.Timestamp.utcnow().normalize(), periods=14, freq="D")
    conv = np.clip(0.031 + np.linspace(0, -0.006, 14) + np.random.default_rng(5).normal(0, 0.001, 14), 0.01, 0.05)
    return pd.DataFrame({"event_date": days, "conversion_rate": conv,
                         "views": np.random.default_rng(5).integers(80000, 140000, 14),
                         "purchases": conv * 110000})


def _demo_pulse() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(11)
    rows = []
    rows.append({"region": "Northern Europe", "brand": "AURORA", "category": "Outerwear",
                 "rev_15m": 184000, "units_15m": 1120, "rev_prev": 61000,
                 "rev_change_pct": 2.01, "units_delta": 690})
    for _ in range(12):
        rows.append({"region": rng.choice(_REGIONS), "brand": rng.choice(_BRANDS),
                     "category": rng.choice(["Tops", "Bottoms", "Footwear", "Dresses", "Bags"]),
                     "rev_15m": float(rng.uniform(8000, 60000)),
                     "units_15m": int(rng.integers(40, 400)),
                     "rev_prev": float(rng.uniform(8000, 60000)),
                     "rev_change_pct": float(rng.uniform(-0.4, 0.6)),
                     "units_delta": int(rng.integers(-120, 180))})
    return pd.DataFrame(rows)


def _demo_segments() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(2)
    segs = ["SEG-TRENDSETTER", "SEG-VALUE", "SEG-PREMIUM", "SEG-BASICS", "SEG-OCCASION", "SEG-NEW"]
    views = rng.integers(40000, 200000, len(segs))
    conv = rng.uniform(0.02, 0.06, len(segs))
    return pd.DataFrame({"segment_id": segs, "views": views, "adds": views * 0.3,
                         "purchases": views * conv, "conversion_rate": conv,
                         "add_to_cart_rate": rng.uniform(0.2, 0.4, len(segs))})


def _demo_offers() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(9)
    n = 12
    return pd.DataFrame({
        "brand": rng.choice(_BRANDS, n), "category": rng.choice(["Tops", "Knitwear", "Dresses"], n),
        "sku_id": [f"SKU-{rng.integers(1,999999):07d}" for _ in range(n)],
        "gross_margin_pct": rng.uniform(0.5, 0.68, n),
        "available_to_promise": rng.integers(10, 60, n),
        "units_7d": rng.integers(50, 500, n), "region": rng.choice(_REGIONS, n)})


def _demo_segment_brand() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(4)
    rows = []
    for s in ["SEG-TRENDSETTER", "SEG-PREMIUM", "SEG-VALUE", "SEG-BASICS"]:
        for b in _BRANDS:
            rows.append({"segment_id": s, "brand_affinity": b,
                         "propensity_score": float(rng.uniform(0.1, 0.8)),
                         "conversion_rate": float(rng.uniform(0.02, 0.07)),
                         "add_to_cart_rate": float(rng.uniform(0.2, 0.45)),
                         "sessions": int(rng.integers(2000, 40000))})
    return pd.DataFrame(rows)


def _demo_low_stock() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(13)
    n = 12
    return pd.DataFrame({
        "sku_id": [f"SKU-{rng.integers(1,999999):07d}" for _ in range(n)],
        "brand": rng.choice(_BRANDS, n), "category": rng.choice(["Outerwear", "Knitwear", "Dresses"], n),
        "region": ["Iberia"] * n, "available_to_promise": rng.integers(0, 3, n),
        "units_7d": rng.integers(120, 600, n), "days_of_cover": rng.uniform(0.1, 1.5, n),
        "gross_margin_pct": rng.uniform(0.45, 0.65, n), "stock_risk_flag": ["stockout_risk"] * n})


def _demo_margin_risk() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(17)
    n = 12
    return pd.DataFrame({
        "sku_id": [f"SKU-{rng.integers(1,999999):07d}" for _ in range(n)],
        "brand": rng.choice(_BRANDS, n), "category": rng.choice(["Footwear", "Bags"], n),
        "region": rng.choice(_REGIONS, n), "stock_age_days": rng.integers(120, 220, n),
        "gross_margin_pct": rng.uniform(0.5, 0.7, n), "on_hand": rng.integers(30, 120, n),
        "list_price": rng.uniform(40, 160, n)})


def _demo_best_sellers() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(19)
    n = 12
    return pd.DataFrame({
        "sku_id": [f"SKU-{rng.integers(1,999999):07d}" for _ in range(n)],
        "brand": rng.choice(_BRANDS, n), "category": rng.choice(["Tops", "Bottoms", "Footwear"], n),
        "revenue_7d": np.sort(rng.uniform(60000, 400000, n))[::-1],
        "units_7d": np.sort(rng.integers(400, 3000, n))[::-1]})


def _demo_fulfillment() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(23)
    pressure = np.array([0.34, 0.41, 0.38, 0.78, 0.44])
    return pd.DataFrame({"region": _REGIONS, "nodes": rng.integers(6, 12, 5),
                         "avg_delay_risk": pressure * 0.9, "max_delay_risk": np.clip(pressure + 0.15, 0, 1),
                         "total_backlog": (pressure * 40000).astype(int),
                         "avg_labor_pressure": pressure * 0.8, "avg_shipping_pressure": pressure * 0.85,
                         "avg_on_time_pct": np.clip(1 - pressure, 0.3, 0.99), "pressure_index": pressure})


def _demo_fulfillment_nodes() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(29)
    n = 16
    return pd.DataFrame({
        "node_id": [f"FN-{i:04d}" for i in range(n)],
        "node_type": rng.choice(["DC", "Micro-Fulfillment", "Dark-Store", "Store-Ship"], n),
        "region": rng.choice(_REGIONS, n), "pick_pack_backlog": rng.integers(0, 12000, n),
        "labor_pressure": rng.uniform(0.1, 0.95, n), "shipping_pressure": rng.uniform(0.1, 0.95, n),
        "delay_risk": rng.uniform(0.1, 0.95, n), "on_time_pct": rng.uniform(0.4, 0.98, n)})


def _demo_campaigns() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(31)
    n = 14
    flag = ["on_plan"] * n
    flag[3] = "underperforming"
    return pd.DataFrame({
        "campaign_id": [f"CMP-{i:04d}" for i in range(n)],
        "campaign_type": rng.choice(["Flash Sale", "Loyalty Exclusive", "New Arrivals"], n),
        "audience_segment": rng.choice(["SEG-PREMIUM", "SEG-VALUE", "SEG-OCCASION"], n),
        "channel_id": rng.choice(["WEB-EU", "APP-EU", "APP-AM"], n),
        "brand": rng.choice(_BRANDS, n), "exposures": rng.integers(50000, 800000, n),
        "clicks": rng.integers(3000, 40000, n), "conversions": rng.integers(200, 4000, n),
        "ctr": rng.uniform(0.03, 0.07, n), "cvr": rng.uniform(0.01, 0.06, n),
        "cvr_vs_type_pct": rng.uniform(-0.7, 0.4, n), "performance_flag": flag,
        "attributed_revenue": rng.uniform(50000, 900000, n)})


def _demo_campaign_audience() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(37)
    segs = ["SEG-PREMIUM", "SEG-VALUE", "SEG-OCCASION", "SEG-BASICS", "SEG-TRENDSETTER"]
    return pd.DataFrame({"audience_segment": segs, "exposures": rng.integers(2e5, 1e6, 5),
                         "conversions": rng.integers(3000, 30000, 5), "cvr": rng.uniform(0.02, 0.06, 5),
                         "revenue": rng.uniform(3e5, 2e6, 5)})
