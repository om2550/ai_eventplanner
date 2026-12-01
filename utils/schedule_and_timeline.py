"""Master event scheduling, non-overlapping run-of-show generator, and multi-week pre-event timeline (Phase 10)."""
from datetime import datetime, timedelta, time
from typing import List, Dict, Any, Optional


def build_detailed_schedule(
    event_type: str = "Birthday",
    event_date: str = "2026-12-01",
    start_time_str: str = "18:00",
    duration_hours: float = 4.0,
) -> Dict[str, Any]:
    """Generate a non-overlapping day-of timeline and multi-week pre-event milestones."""
    clean_type = (event_type or "Event").lower()

    try:
        base_time = datetime.strptime(start_time_str, "%H:%M")
    except ValueError:
        base_time = datetime.strptime("18:00", "%H:%M")

    # Day-of non-overlapping activities tailored by event category
    if "corporate" in clean_type or "conference" in clean_type:
        slots = [
            ("Technical & AV Sound Check", 45, "AV Team Lead", "Wireless mics, presentation laptop, LED wall", "Verify HDMI feeds and audio levels"),
            ("Delegate Registration & Welcome Coffee", 45, "Front Desk Host", "Badge scanner, printed lanyards, espresso station", "Set up badge tables and signage"),
            ("Opening Remarks & Keynote Address", 50, "Lead Organizer / Keynote", "Podium mic, presentation clicker, timer display", "Brief keynote speaker on cue"),
            ("Industry Panel Discussion & Live Q&A", 60, "Panel Moderator", "4 roving mics, stage armchairs, slido digital poll", "Seat panelists and test mics"),
            ("Networking Luncheon & Exhibition Visit", 60, "Catering Supervisor", "Buffet stations, high-top tables, soft background audio", "Ensure food is hot and replenishments ready"),
            ("Afternoon Strategy Breakout Sessions", 45, "Track Facilitators", "Flipcharts, markers, breakout rooms", "Pre-position workshop materials"),
            ("Closing Synthesis & Vote of Thanks", 30, "Managing Director", "Stage wash lighting, recap slide deck", "Prepare certificates or speaker gifts"),
            ("Vendor Teardown & Load-Out", 45, "Logistics Manager", "Trolleys, packing boxes, security sign-off", "Clear stage equipment safely"),
        ]
    elif "wedding" in clean_type:
        slots = [
            ("Vendor Arrival & Setup Finalization", 60, "Decor & Sound Lead", "Drapes, floral arches, audio mixer", "Ensure stage and lighting are operational"),
            ("Welcome Refreshments & Guest Arrival", 45, "Hospitality Team", "Welcome drinks, seating escorts, guestbook", "Station hostesses at main portal"),
            ("Grand Couple / Processional Entrance", 30, "Master of Ceremonies", "Spotlights, cold pyrotechnics, entrance music", "Line up family and cue entrance track"),
            ("Main Ceremony & Rituals", 75, "Officiant & Family Lead", "Ceremony stage, ritual essentials, flower petals", "Verify seating for primary elders"),
            ("Photography & Congratulatory Stage Sessions", 45, "Lead Photographer", "Stage fill lighting, step stool, family coordinator", "Organize groups by family list"),
            ("Royal Dinner Buffet Opens", 60, "Catering Manager", "Full buffet array, live counters, beverage bar", "Signal kitchen for immediate banquet opening"),
            ("Live Musical Performance & Celebration", 45, "Ensemble Lead", "Acoustic instruments, stage monitors", "Introduce band and tune acoustics"),
            ("Dance Floor Open & High-Tempo Celebration", 60, "DJ & Emcee", "Club audio stack, moving head wash, party props", "Invite all guests onto dance floor"),
            ("Event Conclusion & Guest Departure", 30, "Hospitality Team", "Gift favor distribution, transport assistance", "Distribute packaged return favors"),
        ]
    else:  # Birthday / Social Gathering
        slots = [
            ("Venue Decor & Sound Verification", 45, "Event Organizer", "Balloon garlands, cake table, playlist", "Confirm temperature, audio, and lighting"),
            ("Guest Arrival & Welcome Cocktails", 45, "Party Hostess", "Welcome drinks, polaroid photo station", "Play upbeat background music"),
            ("Interactive Icebreakers & Party Games", 45, "Emcee / Game Host", "Wireless mic, game props, small prizes", "Gather guests near stage area"),
            ("Grand Cake Cutting & Toast", 30, "Family / Honoree", "Cake table, custom knife, candles, sparklers", "Position celebrant and prepare camera angles"),
            ("Celebratory Dinner Buffet", 60, "Catering Lead", "Full dinner spread, dessert station", "Open food counters and assist elderly guests"),
            ("Open Dance Floor & Music Party", 60, "DJ", "DJ console, party lighting, requests list", "Amplify beat and invite crowd to dance"),
            ("Farewell & Return Gifts Distribution", 20, "Host Family", "Return gift bags, thank you signage", "Hand favors to guests as they exit"),
        ]

    # Build non-overlapping timeline with real calculated times
    day_of_timeline = []
    current_dt = base_time
    for activity, duration_min, lead, resources, prep in slots:
        start_str = current_dt.strftime("%I:%M %p")
        end_dt = current_dt + timedelta(minutes=duration_min)
        end_str = end_dt.strftime("%I:%M %p")
        day_of_timeline.append({
            "start_time": start_str,
            "end_time": end_str,
            "duration_minutes": duration_min,
            "activity": activity,
            "responsible_person": lead,
            "required_resources": resources,
            "preparation_requirements": prep,
        })
        current_dt = end_dt

    # Pre-event timeline
    pre_event_milestones = [
        {"phase": "8–12 Weeks Before", "title": "Foundation & Contracts", "tasks": ["Lock venue date and sign rental contract", "Estimate total budget and reserve contingency", "Draft preliminary guest list and select caterer"]},
        {"phase": "4–6 Weeks Before", "title": "Design & Invitations", "tasks": ["Dispatch digital/printed invitations with RSVP deadline", "Finalize theme color palette and decoration blueprint", "Book primary entertainment (DJ/Emcee/Live Band) and photographer"]},
        {"phase": "2–3 Weeks Before", "title": "Logistics & Headcount", "tasks": ["Confirm dietary counts and lock menu selections with caterer", "Review detailed run-of-show schedule with venue management", "Finalize music playlists and draft seating charts"]},
        {"phase": "1 Week Before", "title": "Final Reconfirmation", "tasks": ["Confirm load-in delivery times with decor, cake, and AV vendors", "Prepare printed signage, welcome boards, and favor bags", "Distribute run-of-show to key family members or event staff"]},
        {"phase": "24–48 Hours Before", "title": "Execution Readiness", "tasks": ["Inspect venue space layout and verify technical outlets/power", "Reconfirm transport, parking, and weather contingencies", "Full night's rest for host team before event day"]},
    ]

    return {
        "event_date": event_date,
        "total_event_hours": round((current_dt - base_time).total_seconds() / 3600.0, 1),
        "day_of_timeline": day_of_timeline,
        "pre_event_milestones": pre_event_milestones,
    }


def build_default_checklist_items(event_type: str, event_date: str = "") -> List[Dict[str, Any]]:
    """Return pre-populated checklist task definitions matching Phase 10 Requirement 9."""
    clean_type = (event_type or "Event").lower()

    return [
        {
            "task_name": "Sign Venue Rental Agreement & Pay Deposit",
            "description": "Review hall rental terms, curfew, sound limits, and secure booking with initial token advance.",
            "priority": "High",
            "deadline": "4 Weeks Prior",
            "status": "Completed",
            "responsible_person": "Event Host / Lead Organizer",
            "budget_category": "Venue",
        },
        {
            "task_name": "Lock Guest Headcount & RSVP Confirmations",
            "description": "Call non-responding invitees to finalize exact headcount for food catering preparation.",
            "priority": "High",
            "deadline": "10 Days Prior",
            "status": "In Progress",
            "responsible_person": "Guest Relations Lead",
            "budget_category": "Invitations and printing",
        },
        {
            "task_name": "Finalize Catering Menu & Dietary Preferences",
            "description": "Approve final tasting menu including Jain/Vegan counters, desserts, and beverage choices.",
            "priority": "High",
            "deadline": "12 Days Prior",
            "status": "In Progress",
            "responsible_person": "Food & Beverage Coordinator",
            "budget_category": "Catering",
        },
        {
            "task_name": "Confirm Theme Decor Blueprint & Stage Measurements",
            "description": "Review 3D layout, entrance arch dimensions, stage backdrop text, and floral choices with decorator.",
            "priority": "Medium",
            "deadline": "2 Weeks Prior",
            "status": "In Progress",
            "responsible_person": "Decor Lead",
            "budget_category": "Decoration",
        },
        {
            "task_name": "Book Photography & Video Documentation Team",
            "description": "Contract photographer for drone shots, traditional family photos, and candid highlight reels.",
            "priority": "Medium",
            "deadline": "3 Weeks Prior",
            "status": "Completed",
            "responsible_person": "Media Coordinator",
            "budget_category": "Photography and videography",
        },
        {
            "task_name": "Finalize Run-of-Show Schedule & Cue Sheet",
            "description": "Draft minute-by-minute timeline for grand entrance, cake/keynote, dinner, and dance floor.",
            "priority": "High",
            "deadline": "5 Days Prior",
            "status": "Pending",
            "responsible_person": "Emcee & Stage Manager",
            "budget_category": "Entertainment",
        },
        {
            "task_name": "Assemble Return Gifts & Welcome Stationery",
            "description": "Pack personalized return favors, thank you notes, and directional welcome signage.",
            "priority": "Low",
            "deadline": "3 Days Prior",
            "status": "Pending",
            "responsible_person": "Hospitality Committee",
            "budget_category": "Miscellaneous",
        },
        {
            "task_name": "Conduct Technical AV & Power Load-In Test",
            "description": "Test stage microphones, projectors, moving head lights, and verify generator backup on site.",
            "priority": "High",
            "deadline": "Event Morning",
            "status": "Pending",
            "responsible_person": "Technical Lead",
            "budget_category": "Lighting and sound",
        },
    ]
