#!/usr/bin/env python3
"""Synthetic Nimbus Group-style retail data generator.

Produces 10 realistic, internally-consistent datasets plus a scripted set of
"storyline events" that create dramatic moments for the demo. Output is Parquet
(one folder per table) under data_gen/output/ by default.

Design goals:
  * REALISM: seasonality, diurnal traffic, brand/region/segment affinities,
    stock-aware conversion, markdown-driven margin erosion, coherent joins.
  * SCALE: NumPy-vectorized; the "demo" profile generates in ~1-2 min locally.
  * REPRODUCIBILITY: a single --seed drives everything.
  * STORYLINE: last-15-min spike, localized stock-out, underperforming campaign,
    cannibalization, regional fulfillment disruption, margin erosion, loyalty dip.

Usage:
    python -m data_gen.generate --scale demo --seed 42
    python -m data_gen.generate --scale small --out data_gen/output
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

# Allow running both as module and as a script.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.loader import load, scale_profile  # noqa: E402
from data_gen import model as M  # noqa: E402

RNG_GLOBAL: np.random.Generator | None = None


def _rng() -> np.random.Generator:
    assert RNG_GLOBAL is not None, "generator not seeded"
    return RNG_GLOBAL


# ---------------------------------------------------------------------------
# Dimensions
# ---------------------------------------------------------------------------
def gen_product_catalog(n: int, cfg: dict) -> pd.DataFrame:
    rng = _rng()
    brands = cfg["brands"]
    brand_codes = [b["code"] for b in brands]
    brand_w = np.array([b["weight"] for b in brands])
    brand_w = brand_w / brand_w.sum()
    price_idx = {b["code"]: b["price_index"] for b in brands}

    cats = list(M.CATEGORIES.keys())
    cat_w = np.array([M.CATEGORY_WEIGHTS[c] for c in cats])
    cat_w = cat_w / cat_w.sum()

    b = rng.choice(brand_codes, size=n, p=brand_w)
    c = rng.choice(cats, size=n, p=cat_w)
    subcat = np.array([rng.choice(M.CATEGORIES[cat]) for cat in c])
    color = rng.choice(M.COLORS, size=n)

    year = rng.choice([2024, 2025], size=n, p=[0.35, 0.65])
    season_code = rng.choice(M.SEASONS, size=n)
    season = np.array([f"{s}{str(y)[2:]}" for s, y in zip(season_code, year)])

    curve = np.array([M.CURVE_BY_CATEGORY.get(cat, "apparel") for cat in c])
    size_curve = np.array([",".join(M.SIZE_CURVES[cv]) for cv in curve])

    band = rng.choice(M.MARGIN_BANDS, size=n, p=M.MARGIN_BAND_WEIGHTS)
    gm = np.array([M.MARGIN_BAND_GM[x] for x in band]) + rng.normal(0, 0.03, n)
    gm = np.clip(gm, 0.05, 0.75)

    lifecycle = rng.choice(M.LIFECYCLE, size=n, p=M.LIFECYCLE_WEIGHTS)

    # Base price: category baseline * brand index * noise.
    cat_base = {
        "Outerwear": 99, "Knitwear": 59, "Dresses": 69, "Tops": 29, "Bottoms": 49,
        "Footwear": 79, "Bags": 89, "Accessories": 25, "Intimates": 22, "Home": 39,
    }
    base = np.array([cat_base[cat] for cat in c])
    bidx = np.array([price_idx[x] for x in b])
    list_price = np.round(base * bidx * rng.uniform(0.85, 1.6, n), 2)

    sku_id = np.array([f"SKU-{i:07d}" for i in range(1, n + 1)])
    style_id = np.array([f"STY-{(i // 3):06d}" for i in range(1, n + 1)])  # ~3 SKUs/style

    df = pd.DataFrame({
        "sku_id": sku_id,
        "style_id": style_id,
        "brand": b,
        "category": c,
        "subcategory": subcat,
        "season": season,
        "color": color,
        "size_curve": size_curve,
        "list_price": list_price,
        "gross_margin_pct": np.round(gm, 4),
        "margin_band": band,
        "lifecycle_status": lifecycle,
        "is_online_exclusive": rng.random(n) < 0.12,
        "sustainability_score": np.round(rng.uniform(0.2, 0.98, n), 2),
    })
    return df


def gen_store_dimension(n: int, cfg: dict) -> pd.DataFrame:
    rng = _rng()
    geo = cfg["geography"]
    # Flatten geography into (region, country, city) weighted picks.
    flat = []
    for g in geo:
        for country, cities in g["countries"].items():
            for city in cities:
                flat.append((g["region"], country, city))
    idx = rng.integers(0, len(flat), size=n)

    region = np.array([flat[i][0] for i in idx])
    country = np.array([flat[i][1] for i in idx])
    city = np.array([flat[i][2] for i in idx])

    fmt = rng.choice(M.STORE_FORMATS, size=n, p=M.STORE_FORMAT_WEIGHTS)
    cluster = rng.choice(M.STORE_CLUSTERS, size=n)
    # Channel mix: fraction of store demand that is omni (BOPIS/ship-from-store).
    omni_share = np.clip(rng.normal(0.28, 0.1, n), 0.02, 0.6)

    store_id = np.array([f"ST-{i:05d}" for i in range(1, n + 1)])
    sqm = np.where(fmt == "Flagship", rng.integers(1200, 3500, n),
          np.where(fmt == "Standard", rng.integers(400, 1200, n),
          np.where(fmt == "Mall", rng.integers(300, 900, n),
          np.where(fmt == "Outlet", rng.integers(500, 1500, n),
                   rng.integers(80, 300, n)))))

    df = pd.DataFrame({
        "location_id": store_id,       # unified location key (stores + digital)
        "store_id": store_id,
        "region": region,
        "country": country,
        "city": city,
        "format": fmt,
        "cluster": cluster,
        "omni_share": np.round(omni_share, 3),
        "sqm": sqm,
        "channel_type": "store",
    })
    return df


def gen_digital_channels(cfg: dict) -> pd.DataFrame:
    rows = []
    for ch in M.DIGITAL_CHANNELS:
        rows.append({
            "location_id": ch["channel_id"],
            "store_id": None,
            "region": ch["region_scope"],
            "country": None,
            "city": None,
            "format": ch["platform"],
            "cluster": ch["device_mix"],
            "omni_share": 1.0,
            "sqm": None,
            "channel_type": "digital",
            "platform": ch["platform"],
            "device_mix": ch["device_mix"],
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Time helpers + demand shaping
# ---------------------------------------------------------------------------
def _diurnal_weight(hours: np.ndarray) -> np.ndarray:
    """Retail traffic curve: low overnight, twin peaks lunch + evening."""
    h = hours.astype(float)
    morning = np.exp(-((h - 12) ** 2) / 8.0)
    evening = np.exp(-((h - 19) ** 2) / 6.0)
    base = 0.05 + 0.55 * morning + 0.85 * evening
    return base / base.max()


def _weekly_weight(dow: np.ndarray) -> np.ndarray:
    """Mon=0..Sun=6. Weekend uplift, mild midweek dip."""
    w = np.array([0.9, 0.85, 0.88, 0.95, 1.15, 1.35, 1.2])
    return w[dow]


def _seasonal_category_multiplier(category: str, month: int) -> float:
    """Fashion seasonality: outerwear/knit peak in cold months, etc."""
    cold = {"Outerwear": 1.0, "Knitwear": 1.0}
    warm = {"Dresses": 1.0, "Footwear": 0.4, "Bags": 0.2, "Accessories": 0.3}
    winter = month in (11, 12, 1, 2)
    summer = month in (5, 6, 7, 8)
    m = 1.0
    if category in cold:
        m *= 1.35 if winter else (0.7 if summer else 1.0)
    if category in warm and category == "Dresses":
        m *= 1.3 if summer else (0.8 if winter else 1.0)
    return m


# ---------------------------------------------------------------------------
# Facts: sales, behavior, inventory, campaigns, fulfillment
# ---------------------------------------------------------------------------
def gen_sales_facts(n: int, products: pd.DataFrame, stores: pd.DataFrame,
                    digital: pd.DataFrame, anchor: datetime, days: int,
                    cfg: dict) -> pd.DataFrame:
    rng = _rng()
    start = anchor - timedelta(days=days)

    # Sampling weights.
    p_life = products["lifecycle_status"].map(
        {"new": 1.2, "core": 1.5, "trending": 2.2, "declining": 0.7,
         "markdown": 1.1, "discontinued": 0.15}).to_numpy()
    p_weight = p_life / p_life.sum()
    prod_idx = rng.choice(len(products), size=n, p=p_weight)

    # 62% store, 38% digital (omnichannel fashion).
    is_digital = rng.random(n) < 0.38
    loc = np.empty(n, dtype=object)
    store_idx = rng.integers(0, len(stores), size=n)
    dig_idx = rng.integers(0, len(digital), size=n)
    loc[~is_digital] = stores["location_id"].to_numpy()[store_idx[~is_digital]]
    loc[is_digital] = digital["location_id"].to_numpy()[dig_idx[is_digital]]

    # Timestamps: spread across history with diurnal + weekly shaping.
    rand_days = rng.integers(0, days, size=n)
    rand_secs = rng.integers(0, 86400, size=n)
    ts = np.array([start + timedelta(days=int(d), seconds=int(s))
                   for d, s in zip(rand_days, rand_secs)])
    hours = np.array([t.hour for t in ts])
    dows = np.array([t.weekday() for t in ts])
    keep_prob = _diurnal_weight(hours) * _weekly_weight(dows)
    keep_prob = keep_prob / keep_prob.max()
    keep = rng.random(n) < keep_prob
    # Re-roll dropped rows toward peak times by simple resampling.
    ts = ts[keep]; hours = hours[keep]; prod_idx = prod_idx[keep]
    loc = loc[keep]; is_digital = is_digital[keep]
    n = len(ts)

    prod = products.iloc[prod_idx].reset_index(drop=True)
    list_price = prod["list_price"].to_numpy()
    gm = prod["gross_margin_pct"].to_numpy()
    life = prod["lifecycle_status"].to_numpy()

    # Units per transaction line: mostly 1-2, occasional multi.
    units = rng.choice([1, 1, 1, 2, 2, 3, 4], size=n)

    # Discount driven by lifecycle + margin band.
    base_disc = np.where(np.isin(life, ["markdown", "declining"]),
                         rng.uniform(0.2, 0.55, n), rng.uniform(0.0, 0.15, n))
    promo_flag = rng.random(n) < 0.22
    base_disc = np.where(promo_flag, np.maximum(base_disc, rng.uniform(0.1, 0.4, n)), base_disc)
    discount = np.round(base_disc, 3)

    unit_price = list_price * (1 - discount)
    revenue = np.round(unit_price * units, 2)
    cost = list_price * (1 - gm)
    gross_profit = np.round((unit_price - cost) * units, 2)

    # Returns risk: higher for footwear/apparel online + high discount.
    cat = prod["category"].to_numpy()
    rr = 0.04 + 0.06 * is_digital + 0.05 * np.isin(cat, ["Footwear", "Dresses"]) + 0.15 * discount
    returns_risk = np.round(np.clip(rr, 0.01, 0.6), 3)

    df = pd.DataFrame({
        "event_ts": ts,
        "sku_id": prod["sku_id"].to_numpy(),
        "location_id": loc,
        "channel_type": np.where(is_digital, "digital", "store"),
        "units": units,
        "unit_list_price": np.round(list_price, 2),
        "discount_pct": discount,
        "revenue": revenue,
        "gross_profit": gross_profit,
        "returns_risk": returns_risk,
        "promotion_flag": promo_flag,
        "brand": prod["brand"].to_numpy(),
        "category": cat,
    })
    return df


def gen_behavior_events(n: int, products: pd.DataFrame, digital: pd.DataFrame,
                        stores: pd.DataFrame, anchor: datetime, days: int,
                        cfg: dict) -> pd.DataFrame:
    rng = _rng()
    start = anchor - timedelta(days=days)
    segs = M.SEGMENTS
    seg_ids = [s["segment_id"] for s in segs]
    seg_prop = {s["segment_id"]: s["propensity"] for s in segs}

    seg = rng.choice(seg_ids, size=n)
    ch_idx = rng.integers(0, len(digital), size=n)
    channel = digital["location_id"].to_numpy()[ch_idx]
    # Use the SAME fine-grained regions as sales/stores (Iberia, Northern Europe,
    # ...) so funnel/conversion queries join cleanly with the rest of the estate.
    # (Previously used the digital channel's coarse scope EU/Americas/APAC/Global,
    # which broke "conversion for X in Northern Europe" style questions.)
    fine_regions = stores["region"].unique()
    region = rng.choice(fine_regions, size=n)

    prod_idx = rng.integers(0, len(products), size=n)
    prod = products.iloc[prod_idx].reset_index(drop=True)
    brand_affinity = prod["brand"].to_numpy()

    rand_days = rng.integers(0, days, size=n)
    rand_secs = rng.integers(0, 86400, size=n)
    ts = np.array([start + timedelta(days=int(d), seconds=int(s))
                   for d, s in zip(rand_days, rand_secs)])
    hours = np.array([t.hour for t in ts])
    keep = rng.random(n) < _diurnal_weight(hours)
    ts = ts[keep]; hours = hours[keep]; seg = seg[keep]; channel = channel[keep]
    region = region[keep]; brand_affinity = brand_affinity[keep]; prod = prod.iloc[keep].reset_index(drop=True)
    n = len(ts)

    prop = np.array([seg_prop[s] for s in seg])
    product_views = rng.integers(1, 14, size=n)
    basket_adds = rng.binomial(product_views, np.clip(prop * 0.5, 0.02, 0.6))
    purchases = rng.binomial(np.maximum(basket_adds, 0), np.clip(prop, 0.02, 0.7))
    abandonment = ((basket_adds > 0) & (purchases == 0)).astype(int)
    session_seconds = rng.integers(20, 1400, size=n)

    df = pd.DataFrame({
        "event_ts": ts,
        "segment_id": seg,
        "region": region,
        "channel_id": channel,
        "brand_affinity": brand_affinity,
        "viewed_sku_id": prod["sku_id"].to_numpy(),
        "product_views": product_views,
        "basket_adds": basket_adds,
        "purchases": purchases,
        "abandoned_cart": abandonment,
        "session_seconds": session_seconds,
        "device": rng.choice(["mobile", "desktop", "tablet"], size=n, p=[0.66, 0.28, 0.06]),
    })
    return df


def gen_inventory_snapshot(products: pd.DataFrame, stores: pd.DataFrame,
                           anchor: datetime, cfg: dict, sample_locs: int = 60,
                           sample_skus: int = 2500) -> pd.DataFrame:
    """Latest inventory position per (sku, location) for a sampled cross-section.

    Serving is read-heavy: we store the CURRENT snapshot (one row per sku/loc),
    which is what the command center reads for stock-aware decisions.
    """
    rng = _rng()
    locs = stores.sample(min(sample_locs, len(stores)), random_state=int(rng.integers(1e6)))
    skus = products.sample(min(sample_skus, len(products)), random_state=int(rng.integers(1e6)))

    loc_ids = locs["location_id"].to_numpy()
    loc_region = dict(zip(locs["location_id"], locs["region"]))
    sku_ids = skus["sku_id"].to_numpy()
    sku_life = dict(zip(skus["sku_id"], skus["lifecycle_status"]))

    # Cross-join sampled (kept modest to stay a snapshot, not a fact table).
    grid_sku = np.repeat(sku_ids, len(loc_ids))
    grid_loc = np.tile(loc_ids, len(sku_ids))
    m = len(grid_sku)

    on_hand = rng.poisson(18, m)
    reserved = np.minimum(on_hand, rng.poisson(3, m))
    inbound = rng.poisson(6, m)
    atp = np.maximum(on_hand - reserved, 0)
    stock_age = rng.integers(1, 220, size=m)

    life = np.array([sku_life[s] for s in grid_sku])
    region = np.array([loc_region[l] for l in grid_loc])

    # Stock risk: low ATP + high demand lifecycle, OR aged clearance.
    high_demand = np.isin(life, ["trending", "new", "core"])
    risk = np.where((atp <= 3) & high_demand, "stockout_risk",
           np.where(stock_age > 150, "aged",
           np.where(atp > 40, "overstock", "healthy")))

    df = pd.DataFrame({
        "snapshot_ts": anchor,
        "sku_id": grid_sku,
        "location_id": grid_loc,
        "region": region,
        "on_hand": on_hand,
        "reserved": reserved,
        "available_to_promise": atp,
        "inbound": inbound,
        "stock_age_days": stock_age,
        "stock_risk_flag": risk,
    })
    return df


def gen_campaign_events(products: pd.DataFrame, anchor: datetime, days: int,
                        cfg: dict, n_campaigns: int = 40) -> pd.DataFrame:
    rng = _rng()
    segs = [s["segment_id"] for s in M.SEGMENTS]
    channels = [c["channel_id"] for c in M.DIGITAL_CHANNELS]
    rows = []
    for i in range(n_campaigns):
        arche = rng.choice(M.CAMPAIGN_TYPES)
        cid = f"CMP-{i:04d}"
        audience = rng.choice(segs)
        channel = rng.choice(channels)
        brand = rng.choice([b["code"] for b in cfg["brands"]])
        launch = anchor - timedelta(days=int(rng.integers(0, days)), hours=int(rng.integers(0, 24)))
        sends = int(rng.integers(20000, 900000))
        ctr = np.clip(arche["base_ctr"] * rng.uniform(0.7, 1.3), 0.005, 0.2)
        cvr = np.clip(arche["base_cvr"] * rng.uniform(0.7, 1.3), 0.003, 0.15)
        exposures = int(sends * rng.uniform(0.82, 0.98))
        clicks = int(exposures * ctr)
        conversions = int(clicks * cvr)
        revenue = round(conversions * rng.uniform(35, 140), 2)
        rows.append({
            "campaign_id": cid,
            "campaign_type": arche["type"],
            "audience_segment": audience,
            "channel_id": channel,
            "brand": brand,
            "launch_ts": launch,
            "sends": sends,
            "exposures": exposures,
            "clicks": clicks,
            "conversions": conversions,
            "ctr": round(clicks / max(exposures, 1), 4),
            "cvr": round(conversions / max(clicks, 1), 4),
            "attributed_revenue": revenue,
        })
    return pd.DataFrame(rows)


def gen_fulfillment_signals(stores: pd.DataFrame, anchor: datetime, cfg: dict,
                            n_nodes: int = 45) -> pd.DataFrame:
    rng = _rng()
    regions = sorted(stores["region"].unique().tolist())
    rows = []
    for i in range(n_nodes):
        region = rng.choice(regions)
        ntype = rng.choice(M.FULFILLMENT_NODE_TYPES)
        backlog = int(rng.integers(0, 4000))
        labor = round(np.clip(rng.normal(0.5, 0.2), 0.05, 0.98), 3)
        ship_pressure = round(np.clip(rng.normal(0.45, 0.22), 0.05, 0.99), 3)
        delay_risk = round(np.clip(0.3 * labor + 0.4 * ship_pressure + rng.normal(0, 0.08), 0.02, 0.99), 3)
        rows.append({
            "node_id": f"FN-{i:04d}",
            "node_type": ntype,
            "region": region,
            "pick_pack_backlog": backlog,
            "labor_pressure": labor,
            "shipping_pressure": ship_pressure,
            "delay_risk": delay_risk,
            "on_time_pct": round(np.clip(1 - delay_risk + rng.normal(0, 0.03), 0.3, 0.995), 3),
            "snapshot_ts": anchor,
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Storyline: scripted dramatic moments injected into the last window
# ---------------------------------------------------------------------------
def inject_storyline(sales: pd.DataFrame, behavior: pd.DataFrame,
                     inventory: pd.DataFrame, campaigns: pd.DataFrame,
                     fulfillment: pd.DataFrame, products: pd.DataFrame,
                     stores: pd.DataFrame, anchor: datetime, cfg: dict) -> dict:
    """Mutates the frames in place and returns a manifest of the events for docs
    and the app's 'what changed' lens. Everything is anchored to `anchor` so the
    drama always lands in the last 15 min / last hour / last day."""
    rng = _rng()
    s = cfg["storyline"]
    events = []

    # 1) DEMAND SPIKE, last 15 minutes, one brand+region+category.
    spike_skus = products[(products["brand"] == s["spike_brand"]) &
                          (products["category"] == s["spike_category"])]["sku_id"]
    spike_skus = spike_skus.sample(min(25, len(spike_skus)), random_state=1).tolist() or \
        products[products["brand"] == s["spike_brand"]]["sku_id"].head(25).tolist()
    spike_locs = stores[stores["region"] == s["spike_region"]]["location_id"].tolist()
    n_spike = 900
    spike_ts = [anchor - timedelta(seconds=int(rng.integers(0, 900))) for _ in range(n_spike)]
    spike_rows = pd.DataFrame({
        "event_ts": spike_ts,
        "sku_id": rng.choice(spike_skus, n_spike),
        "location_id": rng.choice(spike_locs or stores["location_id"].tolist(), n_spike),
        "channel_type": rng.choice(["store", "digital"], n_spike, p=[0.4, 0.6]),
        "units": rng.choice([1, 2, 3], n_spike, p=[0.6, 0.3, 0.1]),
    })
    pmap = products.set_index("sku_id")
    spike_rows["unit_list_price"] = pmap.loc[spike_rows["sku_id"], "list_price"].to_numpy()
    spike_rows["discount_pct"] = 0.0
    spike_rows["revenue"] = np.round(spike_rows["unit_list_price"] * spike_rows["units"], 2)
    gm = pmap.loc[spike_rows["sku_id"], "gross_margin_pct"].to_numpy()
    spike_rows["gross_profit"] = np.round(spike_rows["revenue"] * gm, 2)
    spike_rows["returns_risk"] = 0.05
    spike_rows["promotion_flag"] = False
    spike_rows["brand"] = s["spike_brand"]
    spike_rows["category"] = s["spike_category"]
    sales = pd.concat([sales, spike_rows[sales.columns]], ignore_index=True)
    events.append({"type": "demand_spike", "window": "last_15_min",
                   "brand": s["spike_brand"], "region": s["spike_region"],
                   "category": s["spike_category"], "extra_orders": n_spike,
                   "narrative": f"{s['spike_brand']} {s['spike_category']} demand surged in "
                                f"{s['spike_region']} in the last 15 minutes."})

    # 2) LOCALIZED STOCK-OUT RISK, force ATP low for spike SKUs in stockout region.
    so_region = s["stockout_region"]
    mask = inventory["sku_id"].isin(spike_skus) & (inventory["region"] == so_region)
    if mask.sum() < 5:  # ensure some rows exist
        mask = inventory["region"] == so_region
        mask = mask & inventory.index.isin(inventory[mask].sample(min(40, mask.sum()), random_state=2).index)
    inventory.loc[mask, "available_to_promise"] = rng.integers(0, 3, mask.sum())
    inventory.loc[mask, "on_hand"] = inventory.loc[mask, "available_to_promise"] + \
        inventory.loc[mask, "reserved"]
    inventory.loc[mask, "stock_risk_flag"] = "stockout_risk"
    events.append({"type": "stockout_risk", "window": "now", "region": so_region,
                   "skus_affected": int(mask.sum()),
                   "narrative": f"High-demand items are at stock-out risk across {so_region} "
                                f"exactly as demand spikes elsewhere."})

    # 3) UNDERPERFORMING CAMPAIGN, one recent campaign tanks its CVR.
    recent = campaigns.sort_values("launch_ts").tail(8)
    victim = recent.sample(1, random_state=3).index[0]
    campaigns.loc[victim, "cvr"] = round(campaigns.loc[victim, "cvr"] * 0.28, 4)
    campaigns.loc[victim, "conversions"] = int(campaigns.loc[victim, "clicks"] *
                                               campaigns.loc[victim, "cvr"])
    campaigns.loc[victim, "attributed_revenue"] = round(
        campaigns.loc[victim, "conversions"] * 60, 2)
    events.append({"type": "campaign_underperform", "window": "last_day",
                   "campaign_id": campaigns.loc[victim, "campaign_id"],
                   "audience": campaigns.loc[victim, "audience_segment"],
                   "narrative": f"Campaign {campaigns.loc[victim, 'campaign_id']} "
                                f"({campaigns.loc[victim, 'campaign_type']}) is converting "
                                f"~72% below plan for {campaigns.loc[victim, 'audience_segment']}."})

    # 4) TOP-SELLER CANNIBALIZATION, a new PULSE item steals from an AURORA core.
    canni_new = products[(products["brand"] == "PULSE") &
                         (products["lifecycle_status"] == "new")]["sku_id"].head(1)
    events.append({"type": "cannibalization", "window": "last_week",
                   "new_sku": (canni_new.iloc[0] if len(canni_new) else "SKU-NEW"),
                   "narrative": "A newly launched Pulse trend item is cannibalizing an Aurora "
                                "core best-seller in overlapping categories."})

    # 5) REGIONAL FULFILLMENT DISRUPTION, spike delay_risk for a region's nodes.
    fd_region = s["fulfillment_disruption_region"]
    fmask = fulfillment["region"] == fd_region
    if fmask.sum() == 0:
        fmask = fulfillment.index.isin(fulfillment.sample(min(6, len(fulfillment)), random_state=4).index)
    fulfillment.loc[fmask, "delay_risk"] = np.clip(
        fulfillment.loc[fmask, "delay_risk"] + 0.4, 0, 0.99)
    fulfillment.loc[fmask, "pick_pack_backlog"] = (
        fulfillment.loc[fmask, "pick_pack_backlog"] + rng.integers(3000, 9000, fmask.sum()))
    fulfillment.loc[fmask, "shipping_pressure"] = np.clip(
        fulfillment.loc[fmask, "shipping_pressure"] + 0.35, 0, 0.99)
    fulfillment.loc[fmask, "on_time_pct"] = np.clip(
        fulfillment.loc[fmask, "on_time_pct"] - 0.3, 0.2, 0.99)
    events.append({"type": "fulfillment_disruption", "window": "now", "region": fd_region,
                   "nodes_affected": int(fmask.sum()),
                   "narrative": f"Fulfillment nodes in {fd_region} show a sharp backlog and "
                                f"delay-risk spike, shipment SLAs at risk."})

    # 6) MARGIN EROSION, push clearance/markdown discounts deeper in last day.
    md_mask = (sales["event_ts"] >= anchor - timedelta(days=1)) & \
              (sales["category"].isin(["Footwear", "Bags"]))
    sales.loc[md_mask, "discount_pct"] = np.clip(
        sales.loc[md_mask, "discount_pct"] + 0.2, 0, 0.7)
    sales.loc[md_mask, "revenue"] = np.round(
        sales.loc[md_mask, "unit_list_price"] * (1 - sales.loc[md_mask, "discount_pct"]) *
        sales.loc[md_mask, "units"], 2)
    events.append({"type": "margin_erosion", "window": "last_day",
                   "narrative": "Deeper markdowns on Footwear & Bags are eroding gross margin "
                                "faster than the revenue lift justifies."})

    # 7) LOYALTY SEGMENT CONVERSION DROP, Premium Loyalists dip in last day.
    lmask = (behavior["segment_id"] == "SEG-PREMIUM") & \
            (behavior["event_ts"] >= anchor - timedelta(days=1))
    behavior.loc[lmask, "purchases"] = (behavior.loc[lmask, "purchases"] *
                                        (rng.random(lmask.sum()) < 0.3)).astype(int)
    behavior.loc[lmask, "abandoned_cart"] = (
        (behavior.loc[lmask, "basket_adds"] > 0) &
        (behavior.loc[lmask, "purchases"] == 0)).astype(int)
    events.append({"type": "loyalty_conversion_drop", "window": "last_day",
                   "segment": "SEG-PREMIUM",
                   "narrative": "Premium Loyalists' conversion dropped sharply in the last day "
                                "despite steady traffic, a retention red flag."})

    return {"anchor_utc": anchor.isoformat(), "events": events,
            "sales": sales, "behavior": behavior, "inventory": inventory,
            "campaigns": campaigns, "fulfillment": fulfillment}


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
def _write(df: pd.DataFrame, out: Path, name: str) -> int:
    dest = out / name
    dest.mkdir(parents=True, exist_ok=True)
    # Coerce timestamps to microseconds: Databricks/Photon read_files() rejects
    # Parquet TIMESTAMP(NANOS) (pandas/pyarrow's default is nanoseconds).
    df.to_parquet(dest / "part-00000.parquet", index=False,
                  coerce_timestamps="us", allow_truncated_timestamps=True)
    return len(df)


def generate_all(scale: str, seed: int, out: Path) -> dict:
    global RNG_GLOBAL
    RNG_GLOBAL = np.random.default_rng(seed)
    cfg = load()
    sp = scale_profile(cfg, scale)
    anchor = datetime.now(timezone.utc).replace(microsecond=0)

    print(f"→ Generating scale='{scale}' seed={seed} anchor={anchor.isoformat()}")

    products = gen_product_catalog(sp["skus"], cfg)
    stores = gen_store_dimension(sp["stores"], cfg)
    digital = gen_digital_channels(cfg)
    print(f"  products={len(products):,} stores={len(stores):,} digital={len(digital)}")

    sales = gen_sales_facts(int(sp["sales_rows"] * 1.4), products, stores, digital,
                            anchor, sp["days_history"], cfg)
    behavior = gen_behavior_events(int(sp["behavior_events"] * 1.4), products, digital,
                                   stores, anchor, sp["days_history"], cfg)
    inventory = gen_inventory_snapshot(products, stores, anchor, cfg,
                                       sample_locs=min(80, len(stores)),
                                       sample_skus=min(3000, len(products)))
    campaigns = gen_campaign_events(products, anchor, sp["days_history"], cfg)
    fulfillment = gen_fulfillment_signals(stores, anchor, cfg)
    print(f"  sales={len(sales):,} behavior={len(behavior):,} inventory={len(inventory):,} "
          f"campaigns={len(campaigns)} fulfillment={len(fulfillment)}")

    story = inject_storyline(sales, behavior, inventory, campaigns, fulfillment,
                             products, stores, anchor, cfg)
    sales, behavior = story["sales"], story["behavior"]
    inventory, campaigns, fulfillment = story["inventory"], story["campaigns"], story["fulfillment"]

    # Recommendation/activation features: segment x brand affinity aggregates.
    reco = (behavior.groupby(["segment_id", "brand_affinity"])
            .agg(sessions=("segment_id", "size"),
                 views=("product_views", "sum"),
                 adds=("basket_adds", "sum"),
                 purchases=("purchases", "sum"))
            .reset_index())
    reco["conversion_rate"] = np.round(reco["purchases"] / reco["views"].clip(lower=1), 4)
    reco["add_to_cart_rate"] = np.round(reco["adds"] / reco["views"].clip(lower=1), 4)
    reco["propensity_score"] = np.round(
        (reco["conversion_rate"] * 0.6 + reco["add_to_cart_rate"] * 0.4).clip(0, 1), 4)

    out.mkdir(parents=True, exist_ok=True)
    counts = {}
    counts["product_catalog"] = _write(products, out, "product_catalog")
    counts["store_dimension"] = _write(stores, out, "store_dimension")
    counts["digital_channel_dimension"] = _write(digital, out, "digital_channel_dimension")
    counts["sales_facts"] = _write(sales, out, "sales_facts")
    counts["customer_behavior_events"] = _write(behavior, out, "customer_behavior_events")
    counts["inventory_snapshot"] = _write(inventory, out, "inventory_snapshot")
    counts["campaign_events"] = _write(campaigns, out, "campaign_events")
    counts["fulfillment_signals"] = _write(fulfillment, out, "fulfillment_signals")
    counts["recommendation_features"] = _write(reco, out, "recommendation_features")

    manifest = {
        "generated_utc": anchor.isoformat(),
        "scale": scale,
        "seed": seed,
        "row_counts": counts,
        "storyline": {"anchor_utc": story["anchor_utc"], "events": story["events"]},
    }
    with open(out / "manifest.json", "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, default=str)

    print("✓ Row counts:")
    for k, v in counts.items():
        print(f"    {k:<28} {v:>12,}")
    print(f"✓ Wrote manifest with {len(story['events'])} storyline events → {out/'manifest.json'}")
    return manifest


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate synthetic Nimbus Group-style retail data.")
    cfg = load()
    ap.add_argument("--scale", default=cfg["default_scale"], choices=list(cfg["scales"].keys()))
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "output"))
    args = ap.parse_args()
    generate_all(args.scale, args.seed, Path(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
