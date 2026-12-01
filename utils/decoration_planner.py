"""Structured 10-zone decoration planner with material specifications and cost ranges (Phase 10)."""
from typing import List, Dict, Any, Optional

DECORATION_ZONES = [
    "Entrance & Welcome Arch",
    "Main Stage & Presentation Area",
    "Backdrop & Focal Wall",
    "Table Arrangements & Centerpieces",
    "Ambient & Architectural Lighting",
    "Floral Installations",
    "Guest Seating & Chair Styling",
    "Wayfinding & Informational Signage",
    "Interactive Photo Booth",
    "Special Atmospheric Elements",
]


def build_detailed_decoration_plan(
    theme_name: str,
    event_type: str = "Birthday",
    guests: int = 50,
    budget_tier: str = "balanced",
    currency: str = "₹",
) -> List[Dict[str, Any]]:
    """Generate comprehensive 10-zone decoration plan with materials, quantities, and cost ranges."""
    tier = (budget_tier or "balanced").lower()
    clean_type = (event_type or "Event").lower()

    # Scale multiplier based on guest headcount and tier
    guest_scale = max(1.0, float(guests) / 50.0)
    tier_mult = 0.75 if tier == "economical" else 1.5 if tier == "premium" else 1.0

    tables_count = max(5, int(guests / 8))

    return [
        {
            "zone": "Entrance & Welcome Arch",
            "description": f"Grand architectural welcome entryway styled in harmony with the {theme_name} theme.",
            "purpose": "Establishes immediate guest impression and immersive thematic transition upon arrival.",
            "suggested_materials": "Custom fabricated metal/wooden arch, draped raw silk/chiffon, ambient warm LED uplighting, and seasonal foliage.",
            "quantity_guidance": "1 complete double-sided entrance portal structure (10ft x 8ft).",
            "estimated_cost_range": f"{currency}{int(8000 * tier_mult):,} – {currency}{int(16000 * tier_mult):,}",
            "budget_category": "Decoration",
            "priority": "Must-Have",
            "setup_complexity": "Moderate – 2.5 hours pre-event rigging",
            "lower_cost_alternative": "Self-standing timber ladder frame with potted plants and fairy lights",
        },
        {
            "zone": "Main Stage & Presentation Area",
            "description": f"Elevated focal performance and ceremony platform incorporating {theme_name} visual identity.",
            "purpose": "Anchors key proceedings: keynotes, cake cutting, speeches, and photo moments.",
            "suggested_materials": "Modular carpeted riser (16x12ft), brushed metal fascias, low-voltage safety edge lighting, and branded podium.",
            "quantity_guidance": "1 main performance stage unit with flanking access ramps or steps.",
            "estimated_cost_range": f"{currency}{int(15000 * tier_mult):,} – {currency}{int(32000 * tier_mult):,}",
            "budget_category": "Decoration",
            "priority": "Must-Have",
            "setup_complexity": "High – 4 hours heavy modular assembly",
            "lower_cost_alternative": "Floor-level performance zone bordered with brass floor lanterns and floral garland",
        },
        {
            "zone": "Backdrop & Focal Wall",
            "description": "Multi-layered textured backdrop featuring 3D dimensional paneling and thematic monogram.",
            "purpose": "Creates a photogenic, distraction-free visual canvas behind the stage.",
            "suggested_materials": "Acoustic stretch fabric, CNC laser-cut acrylic lettering, warm halo backlighting, and geometric lattice.",
            "quantity_guidance": "1 continuous wall panel (20ft wide x 10ft high).",
            "estimated_cost_range": f"{currency}{int(12000 * tier_mult):,} – {currency}{int(25000 * tier_mult):,}",
            "budget_category": "Decoration",
            "priority": "Must-Have",
            "setup_complexity": "Moderate – 3 hours truss mounting and alignment",
            "lower_cost_alternative": "Double-draped fairy light curtain with fresh floral header cluster",
        },
        {
            "zone": "Table Arrangements & Centerpieces",
            "description": "Coordinated dining and cocktail table styling with tactile centerpieces and linen runners.",
            "purpose": "Enhances guest dining comfort and carries the aesthetic narrative to personal guest spaces.",
            "suggested_materials": "Brushed brass/ceramic vessels, organic greenery sprigs, flameless LED taper candles, and stone table numbers.",
            "quantity_guidance": f"{tables_count} dining tables + 4 high-top cocktail tables.",
            "estimated_cost_range": f"{currency}{int(500 * tables_count * tier_mult):,} – {currency}{int(1200 * tables_count * tier_mult):,}",
            "budget_category": "Decoration",
            "priority": "Recommended",
            "setup_complexity": "Low – 1.5 hours placement prior to guest entry",
            "lower_cost_alternative": "Glass cylinder trio with floating candles and loose rose petals",
        },
        {
            "zone": "Ambient & Architectural Lighting",
            "description": "Layered lighting design combining perimeter uplights, pin spots, and dimmable wash fixtures.",
            "purpose": "Controls mood progression from bright daytime arrival to celebratory evening warmth.",
            "suggested_materials": "Wireless DMX LED uplighters (RGBAW), gobo texture projectors, and warm Edison filament canopy.",
            "quantity_guidance": "12–18 wireless wash fixtures + 1 central lighting controller.",
            "estimated_cost_range": f"{currency}{int(10000 * tier_mult):,} – {currency}{int(22000 * tier_mult):,}",
            "budget_category": "Lighting and sound",
            "priority": "Must-Have",
            "setup_complexity": "Moderate – 2 hours fixture placement and programming",
            "lower_cost_alternative": "Perimeter uplighting only using 6 static par-can fixtures",
        },
        {
            "zone": "Floral Installations",
            "description": "Strategic floral points of interest using local, seasonal botanicals aligned with the palette.",
            "purpose": "Injects natural fragrance, soft organic geometry, and luxury texture into high-visibility areas.",
            "suggested_materials": "Seasonal roses, eucalyptus sprigs, baby's breath clouds, hydrangeas, and sustainable floral foam alternatives.",
            "quantity_guidance": "2 stage urn arrangements + 1 welcome console cluster + dining posies.",
            "estimated_cost_range": f"{currency}{int(14000 * tier_mult):,} – {currency}{int(30000 * tier_mult):,}",
            "budget_category": "Decoration",
            "priority": "Recommended",
            "setup_complexity": "Moderate – 2 hours fresh floral arrangement on site",
            "lower_cost_alternative": "High-grade botanical silk florals mixed with fresh local greens",
        },
        {
            "zone": "Guest Seating & Chair Styling",
            "description": "Ergonomic, aesthetic seating with customized sash ties, padded cushions, or luxury Chiavari chairs.",
            "purpose": "Ensures physical guest comfort while maintaining orderly room geometry.",
            "suggested_materials": "Chiavari or banquet chairs with high-density foam cushions, textured linen slipcovers, and organza ties.",
            "quantity_guidance": f"{guests} configured guest seats with wide central aisles.",
            "estimated_cost_range": f"{currency}{int(100 * guests * tier_mult):,} – {currency}{int(250 * guests * tier_mult):,}",
            "budget_category": "Equipment",
            "priority": "Must-Have",
            "setup_complexity": "Moderate – 2 hours alignment and spacing verification",
            "lower_cost_alternative": "Standard hotel banquet chairs with clean white stretch slipcovers",
        },
        {
            "zone": "Wayfinding & Informational Signage",
            "description": "Coordinated easel boards, table seating charts, directional arrows, and program schedules.",
            "purpose": "Eliminates guest confusion, guiding attendees seamlessly from parking to dining.",
            "suggested_materials": "Rigid foamcore mounted on natural beechwood easels with matte anti-glare finish.",
            "quantity_guidance": "1 welcome board, 1 seating chart, 3 directional signs, 2 schedule displays.",
            "estimated_cost_range": f"{currency}{int(4000 * tier_mult):,} – {currency}{int(8500 * tier_mult):,}",
            "budget_category": "Invitations and printing",
            "priority": "Recommended",
            "setup_complexity": "Low – 45 minutes positioning across venue navigation nodes",
            "lower_cost_alternative": "Framed printed cardstock on portable acrylic counter stands",
        },
        {
            "zone": "Interactive Photo Booth",
            "description": "Dedicated thematic photo station featuring a bespoke backdrop, props, and ring light setup.",
            "purpose": "Drives guest engagement and generates lasting social-media memories.",
            "suggested_materials": "Custom printed circular tension backdrop, neon sign with event hashtag, ring light kiosk, and curated prop box.",
            "quantity_guidance": "1 complete 8x8ft interactive photo booth activation zone.",
            "estimated_cost_range": f"{currency}{int(8000 * tier_mult):,} – {currency}{int(18000 * tier_mult):,}",
            "budget_category": "Entertainment",
            "priority": "Recommended",
            "setup_complexity": "Moderate – 1.5 hours stand assembly and lighting check",
            "lower_cost_alternative": "Faux-greenery hedge wall with handheld printed speech bubble props",
        },
        {
            "zone": "Special Atmospheric Elements",
            "description": "Signature atmospheric highlights tailored to the occasion (cold pyrotechnics, dry ice haze, or confetti cannons).",
            "purpose": "Creates dramatic crescendo moments during grand entrances, cake cutting, or awards.",
            "suggested_materials": "Indoor cold-spark fountain machines (smokeless/odorless) or low-lying dry ice fog generator.",
            "quantity_guidance": "2–4 spark units timed for key milestone moments.",
            "estimated_cost_range": f"{currency}{int(6000 * tier_mult):,} – {currency}{int(14000 * tier_mult):,}",
            "budget_category": "Entertainment",
            "priority": "Optional",
            "setup_complexity": "Low – 30 minutes machine positioning and technician briefing",
            "lower_cost_alternative": "Handheld party sparklers for guests or indoor bubble machine",
        },
    ]
