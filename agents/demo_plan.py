"""Deterministic, high-depth sample event plan adhering to professional Indian event planning standards."""
import re
from typing import Dict, Any, List

from utils.decoration_planner import build_detailed_decoration_plan
from utils.schedule_and_timeline import build_detailed_schedule


def build_demo_plan(event: Dict[str, Any]) -> Dict[str, Any]:
    """Generate a realistic, comprehensive, and detail-rich demo event plan.

    Provides 6–10 overview points, 8–12 concept points, 8–12 decor recommendations with
    zone specifications, 6–10 venue criteria, 8–12 catering courses with dietary protocols,
    6–10 entertainment points, 8–15 schedule milestones, and 12–20 checklist tasks.
    """
    name = event.get("name") or "Celebration"
    event_type = str(event.get("type") or "Birthday").strip()
    location = str(event.get("location") or "Pune, Maharashtra").strip()
    guests = int(event.get("guests") or 50)
    budget = float(event.get("budget") or 100000.0)
    curr = str(event.get("currency") or "₹").strip()
    theme_pref = str(event.get("theme") or "").strip()
    cuisine_pref = str(event.get("cuisine") or "").strip()
    dietary_pref = str(event.get("dietary") or "").strip()
    venue_type = str(event.get("venue_type") or "Indoor").strip()

    venue = event.get("selected_venue")
    selected_venue_note = (
        f"Verified Candidate: {venue['name']} ({venue.get('address') or 'Location verified'}). Confirm capacity and contractual terms directly."
        if isinstance(venue, dict) and venue.get("name")
        else f"Selected Setting: Premium {venue_type} banquet or private lawn in {location}."
    )

    theme_name = theme_pref or ("Royal Emerald & Champagne Soirée" if "wedding" in event_type.lower() else "Contemporary Neon Luxe" if "birthday" in event_type.lower() else "Executive Synergy Summit")

    # Overview: 7 detailed points
    overview = [
        f"Event Concept: A bespoke {event_type} gathering curated for {name}, blending contemporary hospitality with structured operational excellence in {location}.",
        f"Core Objectives: Provide a seamless, memorable experience for {guests} guests while maintaining strict alignment with the {curr}{budget:,.0f} budget cap.",
        f"Target Audience Profile: Multi-generational family, friends, and esteemed colleagues seeking interactive social engagement, fine dining, and photographic moments.",
        f"Atmospheric & Sensory Vision: Welcoming warm amber illumination, subtle floral fragrances, curated acoustic pacing, and visually cohesive aesthetic touchpoints.",
        f"Thematic Narrative: The '{theme_name}' design direction establishes an elegant visual identity across all guest interaction portals.",
        f"Recommended Event Format: High-efficiency spatial zoning separating registration, welcome mocktail foyer, central celebration arena, and buffet dining.",
        f"Operational Assumptions & Constraints: 4 to 6-hour execution window, local sound restrictions post 10:00 PM, and dedicated dietary segregation.",
    ]

    # Concept: 9 detailed points
    concept = [
        f"Aesthetic Narrative: Cohesive implementation of {theme_name} pairing rich textural contrasts with clean modern geometry.",
        "Visual Anchor: High-impact central focal wall utilizing 3D modular paneling, back-lit monograms, and lush organic foliage framing.",
        "Color Harmony: Strategic deployment of a 5-role palette featuring deep grounding tones, luminous jewel highlights, and soft neutral backgrounds.",
        "Lighting Moodboard: Layered illumination combining warm 2700K LED uplighting, dimmable Edison pendant clusters, and focused pin-spot table lighting.",
        "Entrance Drama: A grand transitional entryway with architectural welcome arches, directional brass-finished stanchions, and ambient floor lanterns.",
        "Stage Styling: Carpeted modular risers featuring flush skirtings, integrated cable troughs, and glare-free warm wash lighting.",
        "Table Styling: Matte linen runners, micro-hammered metallic chargers, bespoke printed place cards, and low-profile floral arrangements.",
        "Photographic Installations: Interactive photo corner featuring thematic neon typography, velvet seating props, and calibrated ring-lighting.",
        "Acoustic Ambience: Distributed audio zoning ensuring intelligible background speech in dining areas and dynamic amplification on the dance floor.",
    ]

    # Palette: 5-role coordinated colors with valid HEX codes
    palette = [
        {"name": "Emerald Green", "hex": "#10B981", "role": "Dominant / Primary"},
        {"name": "Champagne Gold", "hex": "#D4AF37", "role": "Secondary / Complementary"},
        {"name": "Warm Ivory", "hex": "#F8FAFC", "role": "Neutral / Background"},
        {"name": "Slate Navy", "hex": "#1E293B", "role": "Text / Grounding"},
        {"name": "Rose Blush Accent", "hex": "#F43F5E", "role": "Accent / Spark"},
    ]

    # Decoration: 9 detailed zones with complete itemized specifications
    decoration = [
        f"Entrance Portal: Concept: Grand architectural welcome arch in {theme_name} styling. Materials: Metal trussing, ivory chiffon draping, LED uplights, and fresh seasonal blooms. Quantity: 1 double-sided portal (10x8ft). Estimated Cost: {curr}8,000–{curr}14,000. Setup: 2.5 hours prior to guest arrival. Lower-Cost Alternative: Self-standing timber ladder frame with potted greens and fairy lights ({curr}3,500).",
        f"Welcome Foyer: Concept: Curated reception lounge and personalized greeting zone. Materials: Branded easel welcome signage, brass flower vessels, and velvet runner. Quantity: 1 complete foyer setup. Estimated Cost: {curr}4,000–{curr}7,500. Setup: Positioned 15ft from entrance. Lower-Cost Alternative: Digital welcome display on a rented 55-inch LED screen ({curr}2,000).",
        f"Main Stage & Focal Wall: Concept: Multi-tiered stage backdrop featuring thematic identity. Materials: Acoustic stretch fabric, 3D laser-cut gold acrylic lettering, and LED wash bars. Quantity: 1 main stage unit (16x12ft). Estimated Cost: {curr}18,000–{curr}32,000. Setup: 4 hours prior. Lower-Cost Alternative: Cascading micro-fairy light curtain with floral header garland ({curr}9,000).",
        f"Interactive Photo Booth: Concept: Immersive memory wall with custom neon sign. Materials: Faux-boxwood greenery hedge, custom neon sign ('{name}'), and vintage velvet armchairs. Quantity: 1 setup (8x8ft). Estimated Cost: {curr}7,500–{curr}15,000. Setup: 2 hours. Lower-Cost Alternative: Tension-fabric printed themed backdrop banner with handheld speech props ({curr}3,000).",
        f"Guest Table Centerpieces: Concept: Low-profile sculptural arrangements facilitating cross-table conversation. Materials: Brass geometric terrariums, LED tea lights, and white carnation buds. Quantity: {max(5, int(guests/8))} table units. Estimated Cost: {curr}5,000–{curr}9,000. Setup: Placed 1 hour before dining. Lower-Cost Alternative: Floating pillar candles in glass cylinder trio with rose petals ({curr}2,500).",
        f"Ambient & Overhead Lighting: Concept: Atmospheric ceiling canopy and perimeter warm glow. Materials: 200m warm-white LED rice fairy string lights, 8 par-can LED fixtures, and dimmer console. Quantity: Full hall coverage. Estimated Cost: {curr}8,000–{curr}14,000. Setup: Heavy rigging 3 hours prior. Lower-Cost Alternative: Perimeter floor uplighting only using 6 LED par cans ({curr}4,000).",
        f"Dining Arena Styling: Concept: Elegant buffet presentation with thematic risers. Materials: Chafing dish skirting, chalkboard dish labels, and thematic floral corner vases. Quantity: 2 dual-sided buffet lines. Estimated Cost: {curr}3,500–{curr}6,500. Setup: Coordinated with catering staff. Lower-Cost Alternative: Standard banquet linen with printed cardstock labels ({curr}1,200).",
        f"Directional & Safety Signage: Concept: Aesthetic navigation markers for washrooms, bar, and dining. Materials: Foam-board signage on miniature black metal tripods. Quantity: 4 distinct signposts. Estimated Cost: {curr}2,000–{curr}3,500. Setup: 30 minutes. Lower-Cost Alternative: Framed A4 acrylic table stands with thematic typography ({curr}800).",
        f"Cake / Feature Table: Concept: Spotlighted pedestal table for celebratory highlights. Materials: Fluted round plinth table, cascading eucalyptus garland, and battery-operated pinpoint spotlight. Quantity: 1 spotlighted unit. Estimated Cost: {curr}3,000–{curr}6,000. Setup: 1 hour. Lower-Cost Alternative: Standard round table draped in double-layered satin with fairy lights underneath ({curr}1,500).",
    ]

    # Venue Guidance: 7 detailed points
    venue_guidance = [
        f"Venue Category & Selection Advice: {selected_venue_note} Recommended {venue_type} banquet hall or hybrid garden pavilion suitable for {guests} seated guests.",
        f"Space Requirements: Minimum 1,200–1,500 sq ft (12–15 sq ft per guest) to allow comfortable dining flow, staging, and dance space.",
        "Seating Configuration: Cluster of 6–8 round banquet tables (60-inch) with a central 12ft clearance aisle leading to the focal stage.",
        "Electrical & Power Backup: Minimum 15kW dedicated circuit capacity with an automatic diesel generator (DG) transfer switch for uninterrupted lighting and sound.",
        "Acoustics & Curfew: Sound levels calibrated below 75dB at hall boundary; all amplified music must cease or transition to low ambient volume by 10:00 PM per local municipal guidelines.",
        "Accessibility & Parking: Ground-floor or elevator accessibility for elderly guests, plus dedicated parking/valet provision for at least 15–20 vehicles.",
        "Contractual Verification: Verify in writing that venue permissions include external decorators, catering licenses, and liquor permits if applicable.",
    ]

    # Catering: 9 structured courses with Indian options and dietary protocols
    catering = [
        f"Welcome Drinks: Fresh Spiced Kokum Cooler with chia seeds and Virgin Mint Mojito served chilled upon arrival ({guests} glasses).",
        "Vegetarian Starters: Paneer Malai Tikka marinated in crushed cardamom, and Crispy Lotus Stem tossed in honey chili glaze.",
        "Non-Vegetarian / Jain Starters: Amritsari Fish Bites with tartar drizzle (or Jain Corn & Water Chestnut Kebabs prepared without onion/garlic).",
        "Main Course Specialties: Slow-simmered Paneer Lababdar in rich tomato-cashew gravy, and Dal Makhani cooked overnight with churned white butter.",
        "Non-Veg Mains / Accompaniments: Murgh Awadhi Dum Korma (or Veg Nizami Handi) served alongside fragrant Dum Biryani and Mint Burani Raita.",
        "Artisanal Breads & Salads: Assorted tandoori breads (Butter Naan, Laccha Paratha, Missi Roti), accompanied by fresh garden green salad and spiced papad basket.",
        "Dessert Station: Warm Gulab Jamun stuffed with pistachio rabri, artisanal Kesar Pista Kulfi cups, and seasonal cut-fruit platters.",
        "Dietary & Allergen Protocols: Dedicated allergen-labeled counters with complete segregation between vegetarian and non-vegetarian serving cutlery; Jain meals prepared in an independent prep section.",
        f"Portions & Financial Summary: Estimated food allowance of 650g–750g per guest; catering package benchmarked at {curr}{int(budget * 0.38 / max(1, guests)):,} per person, totaling approximately {curr}{int(budget * 0.38):,}.",
    ]

    # Entertainment: 6 detailed points
    entertainment = [
        "Master of Ceremonies (Emcee): Professional bilingual host to lead welcoming protocols, guest introductions, cake cutting ceremony, and interactive games (2.5 hours engagement).",
        "Live DJ & Sound System: Professional DJ console with 2 dual 15-inch powered tops, 2 subwoofers, dynamic moving-head lighting, and curated party playlist matching event progression.",
        "Interactive Icebreaker Games: Customized trivia game about the honoree and musical chair/couples dance challenges with small curated gift hampers for winners.",
        "Children's Entertainment Corner: Dedicated table with craft coloring sheets, balloon sculpting artist, and safe party props (1.5 hours duration).",
        "Technical Audio Requirements: 2 wireless UHF handheld microphones, Bluetooth DI box for mobile playback, and sound technician present throughout the event.",
        f"Entertainment Budget Allocation: Realistic package allocation of {curr}{int(budget * 0.12):,} covering host, DJ equipment, and small game prizes.",
    ]

    # Schedule: 9 chronological milestones with non-overlapping timings
    schedule = [
        "04:00 PM — Vendor Access & Setup: Decorators, sound engineers, and banquet teams arrive for stage assembly, lighting rigging, and table linen laying.",
        "05:30 PM — Sound Check & Technical Rehearsal: Emcee microphone testing, background playlist check, and ambient lighting scene programming.",
        "06:30 PM — Guest Arrival & Welcome Drinks: Welcoming foyer opens; guests receive signature welcome mocktails and enjoy background acoustic lounge music.",
        "07:15 PM — Grand Entry & Welcome Address: Honoree grand processional entry, brief opening welcome address by emcee, and introductory icebreaker game.",
        "08:00 PM — Celebratory Ceremony & Cake Cutting: Gathering around the central spotlighted plinth for celebratory toasts, speeches, and photograph captures.",
        "08:30 PM — Dinner Buffet Opens: Multi-course culinary buffet service opens with live accompaniment and table-side service for seniors.",
        "09:15 PM — Dance Floor Opens: High-tempo DJ set begins with party lighting; guests are invited onto the central dance floor.",
        "10:15 PM — Dessert & Farewell: Traditional desserts served, distribution of return gift favors, and final photo opportunities.",
        "10:45 PM — Load-Out & Cleanup: Event concludes, vendor teardown commences, and venue sign-off completed by organizing lead.",
    ]

    # Checklist: 14 chronological actionable tasks
    checklist = [
        "4 Weeks Prior: Finalize and sign venue contract with written confirmation of timing, sound permissions, and kitchen access.",
        "4 Weeks Prior: Lock key vendors: caterer, decorator, DJ/sound system, and professional event photographer.",
        "3 Weeks Prior: Finalize theme colors, stage backdrop design sketches, and menu tasting sessions.",
        "2 Weeks Prior: Issue formal invitations and digital WhatsApp messages; establish digital RSVP tracker.",
        "2 Weeks Prior: Confirm custom printed materials: welcome signage, place cards, and return gift packaging.",
        "1 Week Prior: Review RSVP headcount with caterer and adjust raw material procurement quantities.",
        "1 Week Prior: Create dedicated day-of vendor contact sheet with phone numbers and arrival time windows.",
        "3 Days Prior: Finalize run-of-show timeline with emcee and curate specific playlist song tracks for key moments.",
        "2 Days Prior: Prepare cash envelopes or digital payment mandates for vendor balances and crew tips.",
        "1 Day Prior: Reconfirm cake delivery timing, floral freshness schedule, and venue access gates with hall manager.",
        "Event Day Morning: Inspect stage riser assembly, sound system electrical grounding, and table layout dimensions.",
        "Event Day 05:00 PM: Complete bridal/celebrant dressing and verify that welcome drinks are iced and prepared.",
        "Event Day 08:00 PM: Coordinate with catering captain to replenish warm buffet pans ahead of dinner opening.",
        "Post-Event Day: Verify return of rented equipment, settle final balance payments, and distribute digital thank-you notes.",
    ]

    # Invitation: Formal + WhatsApp draft
    invitation = (
        f"**FORMAL INVITATION DRAFT:**\n"
        f"Together with our families, we cordially invite you to celebrate {name} on the joyous occasion of our {event_type}.\n"
        f"Date: {event.get('date', 'Upcoming Date')} | Time: 06:30 PM Onwards\n"
        f"Venue: {location} (Detailed address to follow)\n"
        f"Theme & Dress Code: {theme_name} (Festive / Semi-Formal Elegance)\n"
        f"RSVP: Kindly confirm your attendance by reply to this message. We eagerly look forward to celebrating together!\n\n"
        f"**WHATSAPP SHORT INVITE:**\n"
        f"🎉 *You're Invited!* Join us to celebrate {name}'s {event_type} on {event.get('date', 'Upcoming Date')} at {location}! "
        f"Evening begins at 6:30 PM with welcome drinks, music, and dinner. Dress code: {theme_name}. RSVP requested! 🥂"
    )

    # Cost Estimates: Itemized deterministic percentages
    cost_estimates = {
        "Venue Rental": round(budget * 0.20, 2),
        "Catering & Drinks": round(budget * 0.38, 2),
        "Decoration & Styling": round(budget * 0.18, 2),
        "Sound, DJ & Emcee": round(budget * 0.10, 2),
        "Photography & Video": round(budget * 0.07, 2),
        "Invitations & Favors": round(budget * 0.02, 2),
        "Contingency Reserve": round(budget * 0.05, 2),
    }

    # Saving Tips: 6 practical strategies
    saving_tips = [
        "Schedule on off-peak weekdays (Tuesday–Thursday) or afternoon slots to negotiate 15–20% discounts on venue and hall rental fees.",
        "Opt for locally grown in-season flowers (marigolds, tuberoses, carnations) rather than imported lilies and hydrangeas to reduce floral bills by up to 35%.",
        "Bundle audio, stage lighting, and DJ under a single production vendor to secure cohesive equipment packaging and waive duplicate transport charges.",
        "Streamline the catering menu to 2 live starters and 3 core mains with exceptional execution, rather than an sprawling 15-dish spread that increases food waste.",
        "Utilize high-resolution digital WhatsApp video invitations and RSVP links instead of heavy physical gold-embossed cardboards, saving printing and courier expenses.",
        "Maintain a strict 5% unallocated contingency reserve to cushion unexpected municipal permit surcharges, generator fuel top-ups, or extra guest plates.",
    ]

    # WhatsApp specific broadcast invitation
    whatsapp_invitation = (
        f"🎉 *You're Invited!* Join us to celebrate {name}'s {event_type} on {event.get('date', 'Upcoming Date')} at {location}! "
        f"Evening begins at 6:30 PM with welcome drinks, music, and dinner. Dress code: {theme_name}. RSVP requested! 🥂"
    )

    # Structured 10-zone decoration plan
    detailed_decoration = build_detailed_decoration_plan(
        theme_name=theme_name,
        event_type=event_type,
        guests=guests,
        budget_tier=event.get("budget_tier", "balanced"),
        currency=curr,
    )

    # Structured day-of run-of-show timeline
    sched_res = build_detailed_schedule(
        event_type=event_type,
        event_date=event.get("date", "2026-12-18"),
    )
    detailed_schedule = sched_res.get("day_of_timeline", [])

    return {
        "overview": overview,
        "theme": theme_name,
        "concept": concept,
        "palette": palette,
        "decoration": decoration,
        "detailed_decoration": detailed_decoration,
        "venue_guidance": venue_guidance,
        "catering": catering,
        "entertainment": entertainment,
        "schedule": schedule,
        "detailed_schedule": detailed_schedule,
        "checklist": checklist,
        "invitation": invitation,
        "whatsapp_invitation": whatsapp_invitation,
        "cost_estimates": cost_estimates,
        "saving_tips": saving_tips,
        "source": "demo",
    }
