"""Comprehensive catering menu builder, dietary protocols, and entertainment experience planner (Phase 10)."""
from typing import List, Dict, Any, Optional

CATERING_PACKAGES: Dict[str, Dict[str, Any]] = {
    "Indian Festive / Wedding": {
        "starters": [
            {"name": "Paneer Malai Tikka with Mint Chutney", "dietary": "Vegetarian, Gluten-Free"},
            {"name": "Crispy Corn & Water Chestnut Baskets", "dietary": "Vegan"},
            {"name": "Amritsari Fish Bites with Tartar Drizzle", "dietary": "Non-Vegetarian, Halal"},
            {"name": "Galouti Kebab on Mini Sheermal", "dietary": "Non-Vegetarian, Halal"},
        ],
        "mains": [
            {"name": "Dal Makhani Slow-Simmered Overnight", "dietary": "Vegetarian, Gluten-Free"},
            {"name": "Paneer Lababdar in Rich Tomato Gravy", "dietary": "Vegetarian, Jain-Friendly upon request"},
            {"name": "Murgh Awadhi Korma with Cashew Gravy", "dietary": "Non-Vegetarian, Halal"},
            {"name": "Dum Biryani with Mint Burani Raita", "dietary": "Veg / Non-Veg options"},
            {"name": "Assorted Gourmet Breads (Butter Naan, Laccha Paratha, Roti)", "dietary": "Vegetarian"},
        ],
        "desserts": [
            {"name": "Warm Gulab Jamun Stuffed with Pistachio Rabri", "dietary": "Vegetarian"},
            {"name": "Kesar Pista Kulfi Falooda", "dietary": "Vegetarian, Gluten-Free"},
            {"name": "Artisanal Fresh Fruit Tartlets", "dietary": "Vegan upon request"},
        ],
        "beverages": [
            {"name": "Welcome Kokum Cooler with Chia Seeds", "dietary": "Vegan, Non-Alcoholic"},
            {"name": "Fresh Spiced Masala Chaas", "dietary": "Vegetarian, Probiotic"},
            {"name": "Filter Coffee & Masala Chai Counter", "dietary": "Vegetarian"},
        ],
        "base_cost_per_person": 1200,
    },
    "Continental / Modern Fusion": {
        "starters": [
            {"name": "Wild Mushroom & Truffle Arancini with Garlic Aioli", "dietary": "Vegetarian"},
            {"name": "Smoked Salmon Crostini with Dill Cream Cheese", "dietary": "Non-Vegetarian"},
            {"name": "Grilled Halloumi & Pomegranate Skewers", "dietary": "Vegetarian, Gluten-Free"},
            {"name": "Peri Peri Chicken Skewers with Chimichurri", "dietary": "Non-Vegetarian, Halal"},
        ],
        "mains": [
            {"name": "Handmade Spinach & Ricotta Ravioli in Sage Butter", "dietary": "Vegetarian"},
            {"name": "Herb-Crusted Grilled Basa with Lemon Caper Sauce", "dietary": "Non-Vegetarian"},
            {"name": "Slow-Roasted Herb Chicken with Sautéed Greens", "dietary": "Non-Vegetarian, Halal"},
            {"name": "Mediterranean Saffron Pilaf with Toasted Almonds", "dietary": "Vegan, Gluten-Free"},
            {"name": "Artisanal Sourdough & Garlic Focaccia Basket", "dietary": "Vegetarian"},
        ],
        "desserts": [
            {"name": "Classic Belgian Dark Chocolate Mousse with Berries", "dietary": "Vegetarian, Gluten-Free"},
            {"name": "Tiramisu Cups with Espresso Mascarpone", "dietary": "Vegetarian"},
            {"name": "Salted Caramel Cheesecake Bites", "dietary": "Vegetarian"},
        ],
        "beverages": [
            {"name": "Sparkling Berry Basil Spritzer", "dietary": "Vegan, Non-Alcoholic"},
            {"name": "Cucumber Mint Mojito Mocktail", "dietary": "Vegan, Non-Alcoholic"},
            {"name": "Artisanal Brewed Iced Tea with Peach & Lemon", "dietary": "Vegan"},
        ],
        "base_cost_per_person": 1450,
    },
    "Corporate Executive Buffet": {
        "starters": [
            {"name": "Mini Vegetable Spring Rolls with Sweet Chili Dip", "dietary": "Vegan"},
            {"name": "Chicken Tikka Sliders with Mint Mayo", "dietary": "Non-Vegetarian, Halal"},
            {"name": "Bruschetta with Heirloom Tomatoes & Basil", "dietary": "Vegetarian"},
        ],
        "mains": [
            {"name": "Paneer Butter Masala", "dietary": "Vegetarian, Gluten-Free"},
            {"name": "Yellow Dal Tadka with Cumin & Ghee", "dietary": "Vegetarian, Gluten-Free"},
            {"name": "Grilled Lemon Herb Chicken Breast", "dietary": "Non-Vegetarian, Halal"},
            {"name": "Steamed Basmati Rice & Jeera Rice", "dietary": "Vegan, Gluten-Free"},
            {"name": "Fresh Garden Green Salad & Sprout Chaat", "dietary": "Vegan, Nut-Free"},
            {"name": "Whole Wheat Tandoori Roti & Naan", "dietary": "Vegetarian"},
        ],
        "desserts": [
            {"name": "Moong Dal Halwa with Slivered Almonds", "dietary": "Vegetarian"},
            {"name": "Mini Brownie Bites with Vanilla Ice Cream", "dietary": "Vegetarian"},
        ],
        "beverages": [
            {"name": "Fresh Pressed Sweet Lime Juice", "dietary": "Vegan"},
            {"name": "Continuous Roasted Coffee & Green Tea Station", "dietary": "Vegetarian"},
        ],
        "base_cost_per_person": 850,
    },
}


def build_detailed_catering_plan(
    event_type: str = "Birthday",
    guests: int = 50,
    cuisine: str = "",
    dietary: str = "",
    budget_tier: str = "balanced",
    currency: str = "₹",
) -> Dict[str, Any]:
    """Generate structured catering portfolio with course breakdown and deterministic pricing."""
    tier = (budget_tier or "balanced").lower()
    clean_type = (event_type or "Event").lower()

    if "corporate" in clean_type or "conference" in clean_type:
        selected_pkg_name = "Corporate Executive Buffet"
    elif "continental" in (cuisine or "").lower() or "western" in (cuisine or "").lower():
        selected_pkg_name = "Continental / Modern Fusion"
    else:
        selected_pkg_name = "Indian Festive / Wedding"

    pkg = CATERING_PACKAGES[selected_pkg_name]
    base_rate = pkg["base_cost_per_person"]

    tier_multiplier = 0.85 if tier == "economical" else 1.35 if tier == "premium" else 1.0
    cost_per_guest = round(base_rate * tier_multiplier, 2)
    total_catering_cost = round(cost_per_guest * max(1, guests), 2)

    dietary_safeguards = [
        "Dedicated vegetarian and non-vegetarian food counters with distinct color-coded service tongs.",
        "Clear allergen labeling (Gluten, Dairy, Nuts, Soy) on all buffet station menu cards.",
        "Separate Jain preparation without onion/garlic/root vegetables available on prior notice.",
        "HACCP-compliant temperature-controlled hot bain-maries (above 65°C) and chilled dessert displays.",
    ]
    if dietary:
        dietary_safeguards.insert(0, f"Customer specific requirement: {dietary} will be strictly isolated and prepared in sanitized station.")

    return {
        "menu_package_name": selected_pkg_name,
        "service_style": "High-Efficiency Luxury Buffet with Live Interactive Cooking Counters",
        "estimated_cost_per_person": cost_per_guest,
        "total_estimated_catering_cost": total_catering_cost,
        "currency": currency,
        "guest_count": guests,
        "courses": {
            "starters": pkg["starters"],
            "mains": pkg["mains"],
            "desserts": pkg["desserts"],
            "beverages": pkg["beverages"],
        },
        "dietary_and_allergen_protocols": dietary_safeguards,
        "service_staffing_guideline": f"1 steward per 15 guests + 1 live counter chef per 40 guests ({max(3, int(guests/15))} floor staff total).",
        "pricing_disclaimer": "Per-plate costs are benchmark market averages for quality caterers. Final quotation depends on live counters and menu additions.",
    }


def build_detailed_entertainment_plan(
    event_type: str = "Birthday",
    guests: int = 50,
    budget_tier: str = "balanced",
    age_profile: str = "All Ages",
    currency: str = "₹",
) -> List[Dict[str, Any]]:
    """Generate tailored entertainment programming with equipment and timing details."""
    clean_type = (event_type or "Event").lower()

    if "corporate" in clean_type or "conference" in clean_type:
        return [
            {
                "category": "Keynote & Speaker Presentation",
                "title": "Opening Keynote & Executive Fireside Chat",
                "description": "Engaging industry talk followed by interactive live Q&A via digital polling.",
                "duration": "45–60 mins",
                "timing": "Morning session post-breakfast",
                "equipment_required": "Wireless lapel mic, confidence monitor, presentation clicker, line-array audio.",
                "priority": "Must-Have",
            },
            {
                "category": "Interactive Engagement",
                "title": "Gamified Team Speed Networking & Trivia",
                "description": "App-based team icebreaker quizzes with instant leaderboard projected on stage.",
                "duration": "30 mins",
                "timing": "Pre-lunch transition",
                "equipment_required": "Central LED display screen, guest smartphone WiFi access, countdown buzzer audio.",
                "priority": "Recommended",
            },
            {
                "category": "Evening Social Experience",
                "title": "Acoustic Duo / Instrumental Jazz Trio",
                "description": "Smooth live background saxophone or acoustic guitar accompaniment during dinner & networking.",
                "duration": "90 mins",
                "timing": "Evening dinner & networking hour",
                "equipment_required": "Stage monitors, direct input (DI) audio boxes, warm stage wash.",
                "priority": "Recommended",
            },
        ]
    elif "wedding" in clean_type:
        return [
            {
                "category": "Master of Ceremonies",
                "title": "Bilingual Wedding Host / Anchor (Emcee)",
                "description": "Charismatic host to orchestrate guest seating, couple entrance, family speeches, and toasts.",
                "duration": "Entire event run",
                "timing": "Continuous facilitation",
                "equipment_required": "2 handheld wireless microphones, stage monitor, cue sheet clipboard.",
                "priority": "Must-Have",
            },
            {
                "category": "Live Performance",
                "title": "Sufi-Fusion / Bollywood Symphony Ensemble",
                "description": "Live 4-piece ensemble featuring flute, violin, tabla, and vocals for an enchanting musical ambiance.",
                "duration": "2 hours",
                "timing": "Main reception dinner",
                "equipment_required": "8-channel mixer, instrument mics, low-profile stage risers.",
                "priority": "Must-Have",
            },
            {
                "category": "DJ & Dance Experience",
                "title": "Celebrity Club DJ with Live Dhol Players",
                "description": "High-octane dance floor experience with percussion dhol accompaniment for the grand celebration.",
                "duration": "2.5 hours",
                "timing": "Post-ceremony dance session",
                "equipment_required": "Pioneer DJ console, dual 18-inch subwoofers, moving head lighting fixtures.",
                "priority": "Must-Have",
            },
            {
                "category": "Guest Memories",
                "title": "360-Degree Video Spin Kiosk",
                "description": "Slow-motion revolving video platform with custom branded overlay for memorable attendee reels.",
                "duration": "3 hours",
                "timing": "Throughout reception",
                "equipment_required": "Rotary camera arm, ring light, instant QR-code sharing iPad terminal.",
                "priority": "Recommended",
            },
        ]
    else:  # Birthday / Social / Cultural
        return [
            {
                "category": "Master of Ceremonies & Party Games",
                "title": "Dynamic Party Host & Interactive Game Master",
                "description": "Energetic emcee hosting audience icebreakers, couple/family trivia, and musical chairs.",
                "duration": "90 mins",
                "timing": "Midway before dinner",
                "equipment_required": "Wireless mics, party game prop kit, sound effects controller.",
                "priority": "Must-Have",
            },
            {
                "category": "Interactive Music & DJ",
                "title": "Open-Format Party DJ",
                "description": "Curated playlist spanning retro favorites, current top hits, and guest song requests.",
                "duration": "3 hours",
                "timing": "Throughout evening with high-tempo finale",
                "equipment_required": "Full PA speaker stack, DJ controller, wireless microphones.",
                "priority": "Must-Have",
            },
            {
                "category": "Interactive Performance",
                "title": "Close-Up Magician & Mentalist / Caricaturist",
                "description": "Roving artist performing mind-reading or live personalized caricatures for guests.",
                "duration": "2 hours",
                "timing": "Welcome cocktail hour",
                "equipment_required": "Compact easel or roving table props.",
                "priority": "Recommended",
            },
            {
                "category": "Photography Experience",
                "title": "Instant Print Magnet Photo Kiosk",
                "description": "Guests receive high-gloss magnetic photo prints within 30 seconds as take-home favors.",
                "duration": "3 hours",
                "timing": "Continuous at entrance/lounge",
                "equipment_required": "Dye-sublimation thermal photo printer, digital camera, prop trunk.",
                "priority": "Recommended",
            },
        ]
