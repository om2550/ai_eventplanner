"""Coordinated 5-role color palettes, WCAG contrast verification, and aesthetic harmony generator."""
import re
import math
from typing import List, Dict, Any, Optional

HEX_REGEX = re.compile(r"^#[0-9A-Fa-f]{6}$")

PALETTE_ROLES = ["Primary", "Secondary", "Accent", "Background", "Neutral"]

# Curated theme palettes with 5 coordinated roles matching Phase 10 Requirement 4
CURATED_PALETTES: Dict[str, List[Dict[str, Any]]] = {
    "royal_emerald": [
        {"role": "Primary", "name": "Deep Emerald", "hex": "#0D5C3A", "purpose": "Dominant thematic tone for main stage drapes and royal entrance velvet.", "harmony": "Grounds the atmosphere with opulence and natural grandeur."},
        {"role": "Secondary", "name": "Champagne Gold", "hex": "#D4AF37", "purpose": "Supporting accent for cutlery, chair sashes, and floral vases.", "harmony": "Warm metallic luster creates regal contrast against deep emerald."},
        {"role": "Accent", "name": "Warm Amber", "hex": "#FFBF00", "purpose": "Focal lighting wash, lantern glows, and centerpiece florals.", "harmony": "Infuses warmth and celebratory sparkle into high-traffic focal zones."},
        {"role": "Background", "name": "Soft Ivory", "hex": "#FDFBF7", "purpose": "Tablecloth linens, printed menu stock, and marquee wall fabrics.", "harmony": "Prevents visual clutter by providing a warm, breathable organic canvas."},
        {"role": "Neutral", "name": "Rich Charcoal", "hex": "#2C3539", "purpose": "Event signage text, perimeter stanchions, and staging trim.", "harmony": "Ensures crisp typographic legibility and modern architectural borders."},
    ],
    "sunset_terracotta": [
        {"role": "Primary", "name": "Warm Terracotta", "hex": "#C85A32", "purpose": "Main backdrop fabrics, welcome entrance arches, and clay pottery.", "harmony": "Earthy rustic foundation evocative of Mediterranean sunsets."},
        {"role": "Secondary", "name": "Dusty Rose", "hex": "#DCAE96", "purpose": "Draped chiffon runners, bridesmaid posies, and invitation borders.", "harmony": "Gentle tonal bridge softening the intense terracotta earth tone."},
        {"role": "Accent", "name": "Golden Ochre", "hex": "#E3A857", "purpose": "Focal lighting spots, marigold garlands, and ambient glass votives.", "harmony": "Vibrant festive highlight drawing eyes to cake and stage features."},
        {"role": "Background", "name": "Warm Alabaster", "hex": "#F9F6F0", "purpose": "Linen drapery, ambient ceiling canopy, and printed stationery.", "harmony": "Luminous clean surface reflecting golden evening light."},
        {"role": "Neutral", "name": "Espresso Brown", "hex": "#3E2723", "purpose": "Wooden trestle tables, sign typography, and structural trusses.", "harmony": "Deep organic anchor harmonizing earth tones without harsh blacks."},
    ],
    "oceanic_breeze": [
        {"role": "Primary", "name": "Deep Navy", "hex": "#1B365D", "purpose": "Stage backdrop panels, evening lighting wash, and tuxedo suits.", "harmony": "Conveys timeless elegance, sophistication, and evening depth."},
        {"role": "Secondary", "name": "Coastal Blue", "hex": "#4A90E2", "purpose": "Cocktail table linens, ribbon details, and floral accents.", "harmony": "Bright aerial transition evoking open skies and seaside breezes."},
        {"role": "Accent", "name": "Seafoam Aqua", "hex": "#50E3C2", "purpose": "Uplighting glow, signature cocktail garnish, and photo booth frames.", "harmony": "Modern energetic pop delivering fresh vibrancy to key focal points."},
        {"role": "Background", "name": "Crisp Cloud White", "hex": "#F8FAFC", "purpose": "Marquee canvas, menu card stock, and dining porcelain.", "harmony": "Maximizes natural daylight reflection and pristine nautical clarity."},
        {"role": "Neutral", "name": "Slate Gray", "hex": "#64748B", "purpose": "Directional wayfinding, metal cutlery, and technical trussing.", "harmony": "Subdued industrial neutral balancing vibrant oceanic gradients."},
    ],
    "monochrome_luxe": [
        {"role": "Primary", "name": "Midnight Noir", "hex": "#111827", "purpose": "Stage perimeter, acoustic drapes, and high-contrast signage.", "harmony": "Delivers editorial, modern corporate luxury and visual drama."},
        {"role": "Secondary", "name": "Polished Silver", "hex": "#94A3B8", "purpose": "Brushed metal podiums, table accents, and LED linear strips.", "harmony": "Sleek contemporary reflection connecting dark and light planes."},
        {"role": "Accent", "name": "Electric Indigo", "hex": "#6366F1", "purpose": "Dynamic stage moving heads, lanyard accents, and interactive screens.", "harmony": "Cutting-edge tech accent communicating innovation and energy."},
        {"role": "Background", "name": "Pure Studio White", "hex": "#FFFFFF", "purpose": "Keynote projection backdrop, registration counters, and handouts.", "harmony": "Highest contrast ratio ensuring effortless attendee readability."},
        {"role": "Neutral", "name": "Pewter Mist", "hex": "#E2E8F0", "purpose": "Flooring carpets, delegate tote bags, and divider screens.", "harmony": "Soft transitional surface that minimizes visual fatigue in long sessions."},
    ],
}


def is_valid_hex(hex_code: str) -> bool:
    """Validate standard 6-digit hex format (#RRGGBB)."""
    return bool(hex_code and HEX_REGEX.fullmatch(str(hex_code).strip()))


def hex_to_rgb(hex_code: str) -> Tuple[int, int, int]:
    """Convert hex string to (R, G, B) integer tuple."""
    hex_clean = hex_code.strip().lstrip("#")
    if len(hex_clean) != 6:
        return (0, 0, 0)
    return (int(hex_clean[0:2], 16), int(hex_clean[2:4], 16), int(hex_clean[4:6], 16))


def get_relative_luminance(hex_code: str) -> float:
    """Calculate WCAG standard relative luminance for contrast checking."""
    r, g, b = hex_to_rgb(hex_code)
    def srgb_channel(c: int) -> float:
        v = c / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r_lum = srgb_channel(r)
    g_lum = srgb_channel(g)
    b_lum = srgb_channel(b)
    return 0.2126 * r_lum + 0.7152 * g_lum + 0.0722 * b_lum


def get_contrast_ratio(hex1: str, hex2: str) -> float:
    """Calculate WCAG 2.1 contrast ratio between two hex colors (range 1.0 to 21.0)."""
    l1 = get_relative_luminance(hex1)
    l2 = get_relative_luminance(hex2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def get_readable_text_color(background_hex: str) -> str:
    """Return '#FFFFFF' or '#0F172A' depending on which satisfies higher contrast."""
    ratio_white = get_contrast_ratio(background_hex, "#FFFFFF")
    ratio_dark = get_contrast_ratio(background_hex, "#0F172A")
    return "#FFFFFF" if ratio_white >= ratio_dark else "#0F172A"


def generate_coordinated_palette(
    theme_preference: str = "",
    event_type: str = "Birthday",
    alternative_index: int = 0,
) -> List[Dict[str, Any]]:
    """Return a validated 5-role palette matching theme and event requirements."""
    clean_theme = (theme_preference or "").lower()
    clean_type = (event_type or "").lower()

    if "royal" in clean_theme or "wedding" in clean_type or "emerald" in clean_theme:
        palette_keys = ["royal_emerald", "sunset_terracotta", "oceanic_breeze"]
    elif "corporate" in clean_type or "conference" in clean_type or "tech" in clean_theme:
        palette_keys = ["monochrome_luxe", "oceanic_breeze", "royal_emerald"]
    elif "rustic" in clean_theme or "terracotta" in clean_theme or "sunset" in clean_theme:
        palette_keys = ["sunset_terracotta", "royal_emerald", "oceanic_breeze"]
    else:
        palette_keys = ["oceanic_breeze", "royal_emerald", "sunset_terracotta", "monochrome_luxe"]

    chosen_key = palette_keys[alternative_index % len(palette_keys)]
    palette = CURATED_PALETTES[chosen_key]

    # Validate and enrich each color
    enriched = []
    for item in palette:
        hex_val = item["hex"]
        if not is_valid_hex(hex_val):
            hex_val = "#334155"
        enriched.append({
            "role": item["role"],
            "name": item["name"],
            "hex": hex_val,
            "purpose": item["purpose"],
            "harmony": item["harmony"],
            "text_contrast_color": get_readable_text_color(hex_val),
            "luminance": round(get_relative_luminance(hex_val), 3),
        })

    return enriched
