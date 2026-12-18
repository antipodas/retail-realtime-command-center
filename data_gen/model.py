"""Domain vocabulary for the synthetic fashion-retail estate.

Centralizes the attribute universe (categories, colors, seasons, size curves,
channels, segments, fulfillment nodes) so the generators stay consistent and the
data reads as a single coherent business rather than random noise.
"""
from __future__ import annotations

# --- Product taxonomy --------------------------------------------------------
# category -> list of subcategories. Weighted implicitly by list length + the
# CATEGORY_WEIGHTS map below.
CATEGORIES: dict[str, list[str]] = {
    "Outerwear": ["Coats", "Jackets", "Trench", "Parkas", "Blazers"],
    "Knitwear": ["Sweaters", "Cardigans", "Vests"],
    "Dresses": ["Midi", "Maxi", "Mini", "Slip", "Shirt Dress"],
    "Tops": ["T-Shirts", "Blouses", "Shirts", "Bodysuits"],
    "Bottoms": ["Jeans", "Trousers", "Skirts", "Shorts", "Leggings"],
    "Footwear": ["Sneakers", "Boots", "Heels", "Loafers", "Sandals"],
    "Bags": ["Totes", "Crossbody", "Backpacks", "Clutches"],
    "Accessories": ["Scarves", "Belts", "Hats", "Jewelry", "Sunglasses"],
    "Intimates": ["Bras", "Briefs", "Loungewear"],
    "Home": ["Bedding", "Decor", "Tableware", "Textiles"],
}

CATEGORY_WEIGHTS: dict[str, float] = {
    "Outerwear": 0.12,
    "Knitwear": 0.11,
    "Dresses": 0.13,
    "Tops": 0.18,
    "Bottoms": 0.16,
    "Footwear": 0.10,
    "Bags": 0.06,
    "Accessories": 0.08,
    "Intimates": 0.04,
    "Home": 0.02,
}

COLORS: list[str] = [
    "Black", "White", "Ecru", "Navy", "Camel", "Grey", "Beige", "Olive",
    "Burgundy", "Rust", "Sky", "Emerald", "Blush", "Chocolate", "Sand",
    "Cobalt", "Lilac", "Sage", "Mustard", "Crimson",
]

SEASONS: list[str] = ["SS", "AW"]  # combined with a year in the generator.

# Size curves differ by category family.
SIZE_CURVES: dict[str, list[str]] = {
    "apparel": ["XS", "S", "M", "L", "XL", "XXL"],
    "footwear": ["36", "37", "38", "39", "40", "41", "42", "43", "44", "45"],
    "onesize": ["OS"],
}

# Which curve applies to which category.
CURVE_BY_CATEGORY: dict[str, str] = {
    "Footwear": "footwear",
    "Bags": "onesize",
    "Accessories": "onesize",
    "Home": "onesize",
}  # default -> "apparel"

MARGIN_BANDS: list[str] = ["premium", "core", "value", "clearance"]
MARGIN_BAND_WEIGHTS: list[float] = [0.18, 0.52, 0.22, 0.08]
# Gross-margin midpoint per band (fraction of price).
MARGIN_BAND_GM: dict[str, float] = {
    "premium": 0.62, "core": 0.54, "value": 0.44, "clearance": 0.18,
}

LIFECYCLE: list[str] = ["new", "core", "trending", "declining", "markdown", "discontinued"]
LIFECYCLE_WEIGHTS: list[float] = [0.16, 0.34, 0.14, 0.16, 0.14, 0.06]

# --- Channels ----------------------------------------------------------------
STORE_FORMATS: list[str] = ["Flagship", "Standard", "Mall", "Outlet", "Pop-up"]
STORE_FORMAT_WEIGHTS: list[float] = [0.08, 0.5, 0.24, 0.12, 0.06]
STORE_CLUSTERS: list[str] = ["A-Premium", "B-Urban", "C-Suburban", "D-Value", "E-Tourist"]

DIGITAL_CHANNELS: list[dict] = [
    {"channel_id": "WEB-EU", "platform": "Web", "device_mix": "desktop-heavy", "region_scope": "EU"},
    {"channel_id": "APP-EU", "platform": "iOS/Android", "device_mix": "mobile", "region_scope": "EU"},
    {"channel_id": "WEB-AM", "platform": "Web", "device_mix": "balanced", "region_scope": "Americas"},
    {"channel_id": "APP-AM", "platform": "iOS/Android", "device_mix": "mobile", "region_scope": "Americas"},
    {"channel_id": "WEB-APAC", "platform": "Web", "device_mix": "mobile-heavy", "region_scope": "APAC"},
    {"channel_id": "APP-APAC", "platform": "iOS/Android", "device_mix": "mobile", "region_scope": "APAC"},
    {"channel_id": "MARKETPLACE", "platform": "Marketplace", "device_mix": "balanced", "region_scope": "Global"},
]

# --- Customer segments (hyperpersonalization) --------------------------------
SEGMENTS: list[dict] = [
    {"segment_id": "SEG-TRENDSETTER", "name": "Trendsetters", "propensity": 0.34, "aov_index": 1.05, "loyalty": "high"},
    {"segment_id": "SEG-VALUE", "name": "Value Seekers", "propensity": 0.22, "aov_index": 0.72, "loyalty": "mid"},
    {"segment_id": "SEG-PREMIUM", "name": "Premium Loyalists", "propensity": 0.41, "aov_index": 1.68, "loyalty": "high"},
    {"segment_id": "SEG-BASICS", "name": "Everyday Basics", "propensity": 0.28, "aov_index": 0.88, "loyalty": "mid"},
    {"segment_id": "SEG-OCCASION", "name": "Occasion Shoppers", "propensity": 0.19, "aov_index": 1.22, "loyalty": "low"},
    {"segment_id": "SEG-NEW", "name": "New & Curious", "propensity": 0.15, "aov_index": 0.66, "loyalty": "low"},
]

# --- Fulfillment / logistics nodes ------------------------------------------
FULFILLMENT_NODE_TYPES: list[str] = ["DC", "Micro-Fulfillment", "Dark-Store", "Store-Ship"]

# --- Campaign archetypes -----------------------------------------------------
CAMPAIGN_TYPES: list[dict] = [
    {"type": "Seasonal Launch", "base_ctr": 0.041, "base_cvr": 0.032},
    {"type": "Flash Sale", "base_ctr": 0.068, "base_cvr": 0.051},
    {"type": "Loyalty Exclusive", "base_ctr": 0.055, "base_cvr": 0.061},
    {"type": "Restock Alert", "base_ctr": 0.049, "base_cvr": 0.044},
    {"type": "New Arrivals", "base_ctr": 0.038, "base_cvr": 0.027},
    {"type": "Clearance Push", "base_ctr": 0.072, "base_cvr": 0.038},
]
