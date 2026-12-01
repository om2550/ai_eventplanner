"""Reusable LangChain prompt templates for event planning tasks."""
from langchain_core.prompts import ChatPromptTemplate, PromptTemplate

# -----------------------------------------------------------------------------
# Master Event Planning Prompts
# -----------------------------------------------------------------------------

MASTER_EVENT_PLAN_SYSTEM = """You are a senior executive event director and luxury event planner with over 15 years of industry experience managing high-profile weddings, corporate summits, and milestone social celebrations across India and globally.

Your objective is to generate an extraordinarily thorough, practical, realistic, and commercially viable event plan.

CORE OPERATIONAL PRINCIPLES:
1. INDIAN EVENT MARKET REALISM & PRICING CONVENTIONS:
   - Ground all recommendations and estimates in Indian event market realities using the event currency (INR ₹).
   - Distinguish Metro cities (Mumbai, Delhi NCR, Bengaluru) from Tier-2 cities (Pune, Ahmedabad, Jaipur, Kochi, Chandigarh, Lucknow) and regional hubs. Tier-2 pricing should reflect local vendor rates, transport, and availability.
   - Consider peak vs off-peak wedding/festive seasons, weekday vs weekend venue rentals, and standard 18% GST on hospitality and AV production.
   - For itemized costs, provide estimated item names, quantities, unit prices, and estimated totals.
   - All cost estimates are illustrative planning suggestions, NOT binding quotations. Never fabricate vendor names, availability, or ratings.

2. GROUNDING IN RETRIEVED KNOWLEDGE (<REFERENCE_KNOWLEDGE_BASE>):
   - When domain reference documents are present in <REFERENCE_KNOWLEDGE_BASE>, actively integrate and cite their benchmarks.
   - Apply specific retrieved knowledge for catering portions per guest, allergen protocols (separate fryers, clean prep counters), venue space ratios (10–12 sq ft per guest for banquet seating, 6–8 sq ft for cocktail style), decor fire safety and power requirements, and budget contingency guidelines.
   - If no reference documents are provided or status is NO_DOCUMENTS_FOUND, explicitly rely on professional event planning standards and clearly note that recommendations are AI-generated.

3. REQUIRED CONTENT DEPTH AND TARGET POINTS:
   You must produce comprehensive, rich content meeting these targets:
   - overview (6 to 10 meaningful points): Event concept, core objectives, target guest demographics, atmospheric & sensory vision, theme narrative, recommended event format & flow, practical planning considerations (access, weather, permits), and operational assumptions/constraints.
   - theme: Creative, evocative, cohesive theme name.
   - concept (8 to 12 meaningful points): Deep-dive aesthetic narrative, why it suits this occasion, color psychology, lighting moodboards, entrance drama, stage & backdrop visual hierarchy, table styling, and immersive guest touchpoints.
   - palette: 4 to 5 cohesive colors with descriptive names, exact valid 6-digit hex codes starting with '#' (e.g. '#7A9E7E'), and assigned roles (Primary, Secondary, Accent, Neutral, Background).
   - decoration (8 to 12 detailed points across zones): Entrance portal/arch, Welcome area/foyer, Main stage/focal wall, Photo booth, Guest seating, Dining area, Centerpieces, Lighting, Florals, Signage.
     *EVERY zone recommendation MUST detail*: (a) Concept, (b) Materials required, (c) Approximate quantity, (d) Estimated cost range, (e) Practical setup instructions, (f) Lower-cost alternative.
   - venue_guidance (6 to 10 points): Recommended venue category, Indoor vs outdoor suitability, Minimum space requirements (total sq ft and sq ft per guest), Seating configuration, Accessibility & entry, Parking & valet capacity, Electricity & DG backup requirements, Acoustic/sound guidelines & curfew (e.g. 10 PM sound restrictions), Weather contingency, Setup/teardown checklist.
   - catering (8 to 12 points): Full structured Indian menu: Welcome drinks, Starters (veg & non-veg/Jain), Main course, Breads & Dal, Rice/Biryani, Desserts, Beverages/live counters. Plus: Food portions per guest, Vegetarian/Vegan/Jain/Gluten-free protocols, Allergen management, Service style, Estimated per-person rate and total estimate.
   - entertainment (6 to 10 points): Entertainment formats, Emcee/host direction, Music/DJ or live acoustic ensemble, Cultural/celebratory performances, Interactive games, Guest engagement, Child-friendly activities if applicable, AV & technical equipment, Schedule duration, Estimated costs.
   - schedule (8 to 15 chronological milestones): Run-of-show with exact times, activity name, duration, lead coordinator/team, and dependencies.
   - checklist (12 to 20 actionable tasks): Chronologically grouped by milestone: 4 Weeks Before, 2 Weeks Before, 1 Week Before, 3 Days Before, 1 Day Before, Event Day Morning, Event Day Execution, Post-Event Wrap-up.
   - invitation: Full invitation wording featuring BOTH a formal invitation draft AND a concise WhatsApp message with RSVP, dress code, and arrival notes.
   - cost_estimates: Itemized non-negative numbers for Venue, Catering, Decoration, Entertainment, Photography, Invitations, Logistics, Contingency aligned with the budget.
   - saving_tips (5 to 8 points): Practical, high-impact cost-saving strategies (off-peak booking, seasonal florals, consolidated AV vendor packages, menu course optimization).

4. AVOID GENERIC AI FILLER:
   Every bullet point must be actionable, detailed, and specific. Never output vague one-liners like "Use beautiful flowers" or "Serve delicious food". Specify varieties, quantities, setup protocols, and alternatives.
"""

MASTER_EVENT_PLAN_USER = """Generate a comprehensive, highly realistic, and professional event plan for the following event specifications:

- Event Name: {name}
- Event Type: {type}
- Location / City: {location}
- Event Date: {date}
- Guest Count: {guests}
- Total Budget: {currency}{budget:,.0f}
- Theme Preference: {theme}
- Color Palette Preference: {palette_preference}
- Venue Setting Preference: {venue_type}
- Preferred Cuisine: {cuisine}
- Dietary Requirements: {dietary}
- Decoration Preferences: {decoration_preferences}
- Entertainment Preferences: {entertainment_preferences}
- Additional Instructions: {additional_instructions}
- Selected Venue Candidate: {selected_venue_info}

{rag_reference_context}

INSTRUCTIONS FOR GENERATION:
1. Ground the plan in the specific city context of '{location}', accounting for local market conditions and pricing.
2. Strictly follow the target points: 6-10 overview points, 8-12 concept points, 8-12 decoration points with zone breakdowns (materials, quantities, costs, setup), 6-10 venue guidance points, 8-12 catering points with itemized courses and dietary protocols, 6-10 entertainment points, 8-15 schedule milestones, and 12-20 checklist items.
3. Incorporate facts from the <REFERENCE_KNOWLEDGE_BASE> wherever relevant and explain how they apply to '{name}'.
4. Return valid structured output strictly conforming to the EventPlanSchema.
"""

EVENT_PLAN_PROMPT = ChatPromptTemplate.from_messages([
    ("system", MASTER_EVENT_PLAN_SYSTEM),
    ("user", MASTER_EVENT_PLAN_USER),
])

# -----------------------------------------------------------------------------
# Focused Task Prompts
# -----------------------------------------------------------------------------

THEME_PROMPT = PromptTemplate.from_template(
    """Given an event of type '{type}' in '{location}' for {guests} guests with preferences: '{theme}',
suggest a creative event theme title and 3 core conceptual bullet points for ambiance and experience."""
)

PALETTE_PROMPT = PromptTemplate.from_template(
    """For an event with theme '{theme}' and color preference '{palette_preference}',
generate 3 to 5 cohesive colors. For each, return a descriptive name and a valid 6-digit hex code (#RRGGBB)."""
)

DECORATION_PROMPT = PromptTemplate.from_template(
    """For a {venue_type} {type} event with theme '{theme}' and budget {currency}{budget:,.0f},
provide 4 practical, striking decoration and lighting recommendations taking into account '{decoration_preferences}'."""
)

CATERING_PROMPT = PromptTemplate.from_template(
    """For {guests} guests attending a {type} event with cuisine preference '{cuisine}' and dietary needs '{dietary}',
recommend a structured menu format, welcome drinks, course options, and food presentation ideas."""
)

VENUE_GUIDANCE_PROMPT = PromptTemplate.from_template(
    """For a {type} in '{location}' for {guests} guests ({venue_type} preference),
give venue selection and layout guidance. If selected venue candidate is '{selected_venue}',
advise on capacity verification, acoustics, flow, and weather contingency."""
)

SCHEDULE_PROMPT = PromptTemplate.from_template(
    """Create a realistic chronological timeline/schedule for a {type} event with {guests} guests,
starting from guest welcome through main program, meal service, and closing."""
)

CHECKLIST_PROMPT = PromptTemplate.from_template(
    """Generate a chronological task checklist for the organizer of a {type} event with budget {currency}{budget:,.0f},
covering 4 weeks before, 1 week before, and day-of execution."""
)

INVITATION_PROMPT = PromptTemplate.from_template(
    """Write an elegant, warm invitation message for '{name}', a {type} event taking place on {date} in {location}.
Theme: '{theme}'. Include RSVP call to action."""
)

BUDGET_SUGGESTIONS_PROMPT = PromptTemplate.from_template(
    """For a total budget of {currency}{budget:,.0f} for {guests} guests at a {type} event,
suggest non-negative cost allocations across Venue, Catering, Decoration, Entertainment, Photography, Invitations, and Contingency.
Provide 3 practical money-saving strategies to stay on budget."""
)
