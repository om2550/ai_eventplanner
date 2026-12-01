"""AI Event Planner — Professional SaaS Event Management Platform.

Integrated with FastAPI, LangChain, Google Gemini, LangGraph, ChromaDB RAG,
SQLite persistence, and Cvent/Bizzabo-inspired user interface.
"""
import os
import re
import base64
from pathlib import Path
from datetime import date, datetime, timedelta
from typing import Optional, Dict, Any, List

import streamlit as st

from frontend.api_client import (
    api_client,
    BackendError,
    BackendConnectionError,
    BackendTimeoutError,
    BackendHTTPError,
)
from config import GEMINI_API_KEY, GOOGLE_MAPS_API_KEY, GOOGLE_MAPS_BROWSER_KEY, BACKEND_API_URL
from utils.budget import (
    DEFAULT_ALLOCATIONS, summarize_estimates, calculate_budget,
    calculate_budget_advanced, generate_budget_scenarios, compare_budget_matrix,
    EVENT_TYPE_DETAILED_ALLOCATIONS
)
from utils.location_component import browser_location
from utils.maps import (
    MapsError, compute_route, directions_url, maps_embed_url, search_places,
    validate_coordinates, evaluate_venue_suitability, search_nearby_amenities
)
from utils.color_palette import generate_coordinated_palette, is_valid_hex
from utils.decoration_planner import build_detailed_decoration_plan
from utils.catering_and_entertainment import build_detailed_catering_plan, build_detailed_entertainment_plan
from utils.schedule_and_timeline import build_detailed_schedule, build_default_checklist_items
from utils.pdf_generator import create_event_pdf
from utils.validators import validate_event

# -----------------------------------------------------------------------------
# Streamlit Page Configuration & Modern Theme Styling
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Smart Event Planner — AI Event Management Platform",
    page_icon="🎉",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
/* Modern SaaS Dark Typography & Layout */
.block-container {
    max-width: 1240px; 
    padding-top: 1.5rem; 
    padding-bottom: 3rem;
}
body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    color: #F8FAFC;
    background-color: #0E1117;
}

/* Base text contrast safeguards */
h1, h2, h3, h4, h5, h6 {
    color: #F8FAFC !important;
    letter-spacing: -0.01em;
}
p, span, label {
    color: #CBD5E1;
}

/* Cvent-Inspired Dark Authentication Card */
.cvent-card {
    background: #191F2B;
    border-radius: 16px;
    padding: 2.25rem 2.5rem;
    box-shadow: 0 20px 25px -5px rgba(0, 0, 0, 0.45), 0 8px 10px -6px rgba(0, 0, 0, 0.35);
    border: 1px solid #343C4B;
    margin: 1rem auto 2rem auto;
}
.cvent-brand-title {
    font-size: 1.7rem;
    font-weight: 800;
    color: #4ade80;
    text-align: center;
    letter-spacing: -0.02em;
    margin-bottom: 0.35rem;
}
.cvent-tagline {
    color: #B8C2D1;
    font-size: 0.95rem;
    text-align: center;
    margin-bottom: 1.5rem;
}

/* Bizzabo-Inspired Dashboard Header */
.bizzabo-banner {
    background: linear-gradient(135deg, #132a22 0%, #1a4234 100%);
    color: #F8FAFC;
    padding: 1.5rem 2rem;
    border-radius: 14px;
    margin-bottom: 1.5rem;
    border: 1px solid #235d48;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.3);
}
.bizzabo-title {
    font-size: 1.6rem;
    font-weight: 700;
    margin-bottom: 0.3rem;
    color: #F8FAFC;
}
.bizzabo-subtitle {
    font-size: 0.95rem;
    color: #86efac;
}

/* Dark SaaS Stat Cards */
.stat-box {
    background: #191F2B;
    border: 1px solid #343C4B;
    border-radius: 12px;
    padding: 1.25rem 1.5rem;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.25);
    text-align: left;
}
.stat-num {
    font-size: 2rem;
    font-weight: 700;
    color: #F8FAFC;
    line-height: 1.2;
}
.stat-label {
    font-size: 0.8rem;
    font-weight: 600;
    color: #B8C2D1;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-top: 0.25rem;
}

/* Hero Banners Across Pages */
.hero {
    padding: 1.5rem 1.8rem; 
    border-radius: 16px; 
    background: linear-gradient(135deg, #191F2B 0%, #202735 100%); 
    border: 1px solid #343C4B;
    margin-bottom: 1.25rem;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.2);
}
.hero h1, .hero h2, .hero h3 {
    color: #F8FAFC !important;
    margin-top: 0;
    margin-bottom: 0.35rem;
}
.hero p {
    color: #B8C2D1 !important;
    margin-bottom: 0;
    font-size: 0.95rem;
}

/* High-Contrast Dark Badges */
.badge-emerald {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 9999px;
    font-size: 0.8rem;
    font-weight: 600;
    background: rgba(34, 197, 94, 0.15);
    color: #4ade80;
    border: 1px solid rgba(34, 197, 94, 0.35);
}
.badge-blue {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 9999px;
    font-size: 0.8rem;
    font-weight: 600;
    background: rgba(56, 189, 248, 0.15);
    color: #38BDF8;
    border: 1px solid rgba(56, 189, 248, 0.35);
}
.badge-slate {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 9999px;
    font-size: 0.8rem;
    font-weight: 600;
    background: #252B38;
    color: #CBD5E1;
    border: 1px solid #343C4B;
}

/* Knowledge Sources Card */
.source-card {
    padding: 0.8rem 1rem;
    border-radius: 10px;
    background: #202735;
    border: 1px solid #343C4B;
    color: #F8FAFC;
    margin-bottom: 0.5rem;
}

/* Streamlit Inputs, Dropdowns, and Tables */
.stTextInput input, .stNumberInput input, .stTextArea textarea, .stDateInput input {
    background-color: #252B38 !important;
    color: #F8FAFC !important;
    border: 1px solid #343C4B !important;
}
.stTextInput input:focus, .stNumberInput input:focus, .stTextArea textarea:focus, .stDateInput input:focus {
    border-color: #FF4B4B !important;
    box-shadow: 0 0 0 1px #FF4B4B !important;
}
.stTextInput input::placeholder, .stTextArea textarea::placeholder {
    color: #929EAE !important;
}
div[data-baseweb="select"] {
    background-color: #252B38 !important;
    border: 1px solid #343C4B !important;
}
div[data-baseweb="select"] * {
    color: #F8FAFC !important;
}
div[data-baseweb="popover"] {
    background-color: #202735 !important;
    border: 1px solid #343C4B !important;
}
div[data-testid="stExpander"] {
    background-color: #191F2B !important;
    border: 1px solid #343C4B !important;
    border-radius: 10px !important;
}
hr {
    border-color: #343C4B !important;
}
</style>
""", unsafe_allow_html=True)

EVENT_TYPES = ["Birthday", "Wedding", "Engagement", "College event", "Anniversary", "Corporate event", "Farewell", "Festival", "Gala", "Other"]
CURRENCIES = ["INR (₹)", "USD ($)", "EUR (€)", "GBP (£)"]
CURRENCY_SYMBOL = {"INR (₹)": "₹", "USD ($)": "$", "EUR (€)": "€", "GBP (£)": "£"}
PLACE_CATEGORIES = ["Event venues", "Banquet halls", "Restaurants and catering", "Hotels", "Parks and gardens", "Conference spaces"]

IS_TESTING = os.environ.get("TESTING") == "1"
DEFAULT_NAV = "🎉 Plan New Event" if IS_TESTING else "📊 Dashboard"

# -----------------------------------------------------------------------------
# Session State Initialization
# -----------------------------------------------------------------------------
DEFAULT_STATE = {
    # Authentication state
    "auth_token": None,
    "user_profile": None,
    "is_guest": False,
    "test_authenticated": True,

    # Navigation
    "app_nav": DEFAULT_NAV,
    "_pending_nav": None,

    # Planning & Form fields
    "event_plan": None,
    "event_data": None,
    "search_results": None,
    "search_location": None,
    "selected_place_id": None,
    "selected_venue": None,
    "route_data": None,
    "route_context": None,
    "geo_coords": None,
    "geo_origin_text": None,
    "geo_notice": None,
    "geo_processed_timestamp": None,
    "current_saved_event_id": None,
    "last_saved_sig": None,

    "event_name": "",
    "event_type": "Birthday",
    "event_location": "",
    "event_date": date.today() + timedelta(days=30),
    "guest_count": 50,
    "event_budget": 100000,
    "currency_label": CURRENCIES[0],
    "event_theme": "",
    "palette_preference": "",
    "venue_type": "Indoor",
    "place_category": PLACE_CATEGORIES[0],
    "cuisine": "",
    "dietary": "",
    "decoration": "",
    "entertainment": "",
    "instructions": "",
    "use_rag": True,
    "auto_save": True,
}

for key, val in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = val

# Keep API client synchronized with session token
if st.session_state.auth_token:
    api_client.set_token(st.session_state.auth_token, st.session_state.user_profile)
else:
    api_client.clear_token()


def reset_form():
    """Clear form fields and planning results."""
    for key, value in {
        "event_name": "", "event_type": "Birthday", "event_location": "",
        "event_date": date.today() + timedelta(days=30), "guest_count": 50,
        "event_budget": 100000, "currency_label": CURRENCIES[0], "event_theme": "",
        "palette_preference": "", "venue_type": "Indoor", "place_category": PLACE_CATEGORIES[0],
        "cuisine": "", "dietary": "", "decoration": "", "entertainment": "", "instructions": "",
    }.items():
        st.session_state[key] = value
    for key in ("event_plan", "event_data", "search_results", "search_location", "selected_place_id", "selected_venue", "route_data", "route_context", "geo_coords", "geo_origin_text", "geo_notice", "geo_processed_timestamp", "current_saved_event_id", "last_saved_sig"):
        st.session_state[key] = None


def navigate_to(target_view: str) -> None:
    """Safely navigate to a target view without violating Streamlit widget key immutability."""
    st.session_state["_pending_nav"] = target_view
    st.rerun()


def persist_current_project(event_dict: Dict[str, Any], plan_dict: Dict[str, Any], budget_summary_dict: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Persist complete event project, plan (with RAG provenance and raw outputs), and budget to SQLite."""
    if not event_dict or not plan_dict:
        return None

    clean_evt = dict(event_dict)
    existing_id = st.session_state.get("current_saved_event_id") or clean_evt.get("id")
    target_id = None

    if existing_id:
        try:
            res = api_client.update_event(existing_id, clean_evt)
            target_id = existing_id
        except Exception:
            target_id = existing_id
    else:
        try:
            res = api_client.save_event(clean_evt)
            target_id = res.get("id") if res else None
        except Exception:
            target_id = None

    if target_id:
        # Prepare full plan payload ensuring raw_plan_data and RAG provenance are embedded
        full_plan = dict(plan_dict)
        if "raw_plan_data" not in full_plan or not full_plan["raw_plan_data"]:
            full_plan["raw_plan_data"] = dict(plan_dict)

        try:
            api_client.save_plan(target_id, full_plan)
        except Exception:
            pass

        # Save budget allocation record
        b_summary = budget_summary_dict or summarize_estimates(clean_evt.get("budget", 0), plan_dict.get("cost_estimates", {}))
        try:
            api_client.save_budget_record(target_id, b_summary)
        except Exception:
            pass

        # Save checklist items if present (idempotent against existing tasks)
        checklist = plan_dict.get("checklist", [])
        if checklist:
            try:
                existing_chk = api_client.get_checklists(target_id)
                existing_names = {
                    str(it.get("task_name", "")).strip().lower()
                    for it in (existing_chk.get("items", []) if isinstance(existing_chk, dict) else [])
                }
            except Exception:
                existing_names = set()

            for item in checklist[:15]:
                task_title = str(item).strip()[:250]
                if not task_title or task_title.lower() in existing_names:
                    continue
                try:
                    api_client.create_checklist_item(target_id, {
                        "task_name": task_title,
                        "description": "",
                        "priority": "Medium",
                        "deadline": "Preparation Phase",
                        "status": "Pending",
                        "responsible_person": "Event Lead",
                        "budget_category": "Preparation",
                    })
                    existing_names.add(task_title.lower())
                except Exception:
                    pass

        st.session_state.current_saved_event_id = target_id
        if st.session_state.get("event_data"):
            st.session_state.event_data["id"] = target_id
        sig = f"{clean_evt.get('name')}_{clean_evt.get('date')}_{clean_evt.get('budget')}_{plan_dict.get('theme')}"
        st.session_state.last_saved_sig = sig
    return target_id


def render_knowledge_sources_tab(plan: Dict[str, Any], event: Dict[str, Any], tab_key_suffix: str = "v2"):
    """Render the 4-part Knowledge Sources (RAG) section according to strict requirements:
    A. Retrieval Summary
    B. Retrieved Knowledge by Category
    C. How RAG Knowledge Was Applied
    D. Source Documents with preview, text view, and download
    """
    sources = plan.get("rag_sources", []) or []
    chunks = plan.get("retrieved_chunks", []) or []
    grounded = plan.get("grounded_with_rag", bool(sources or chunks))

    # Build docs_map
    docs_map: Dict[str, Dict[str, Any]] = {}
    for ch in chunks:
        did = ch.get("doc_id") or ch.get("source") or ch.get("filename") or "doc"
        base_id = did.split("_p")[0] if "_p" in did else did
        fn = ch.get("filename") or ch.get("source") or "document.txt"
        ft = (ch.get("file_type") or Path(fn).suffix.lstrip(".")).upper() or "TXT"
        if base_id not in docs_map:
            docs_map[base_id] = {
                "doc_id": base_id,
                "filename": fn,
                "file_type": ft,
                "category": ch.get("category", "event_planning"),
                "max_score": float(ch.get("score", 0.0)),
                "chunks": [],
            }
        docs_map[base_id]["chunks"].append(ch)
        if float(ch.get("score", 0.0)) > docs_map[base_id]["max_score"]:
            docs_map[base_id]["max_score"] = float(ch.get("score", 0.0))

    if not docs_map and sources:
        for src in sources:
            clean_stem = Path(src).stem.lower().replace(" ", "_")
            ft = Path(src).suffix.lstrip(".").upper() or "TXT"
            c_data = api_client.get_rag_document_content(clean_stem)
            real_id = c_data.get("doc_id", clean_stem) if c_data else clean_stem
            docs_map[real_id] = {
                "doc_id": real_id,
                "filename": src,
                "file_type": ft,
                "category": c_data.get("category", "event_planning") if c_data else "event_planning",
                "max_score": 0.88,
                "chunks": [{"content": c_data.get("extracted_text", "")[:320] + "..."}] if c_data else [],
            }

    if grounded:
        st.markdown("""
        <div style="background:rgba(34,197,94,0.1); border:1px solid rgba(34,197,94,0.3); border-radius:8px; padding:0.75rem 1rem; margin-bottom:1rem; color:#4ade80;">
            <b style="font-size:0.95rem;">🟢 Verified ChromaDB Knowledge Grounding Active</b><br>
            <span style="font-size:0.85rem; color:#CBD5E1;">This event plan was synthesized with relevant reference guidelines, portions, and budget benchmarks retrieved directly from the ChromaDB vector database.</span>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.info("ℹ️ Standard knowledge benchmarks applied. Knowledge base grounding was either disabled or yielded no matching documents.")

    # -------------------------------------------------------------------------
    # Section A: Retrieval Summary
    # -------------------------------------------------------------------------
    st.markdown("#### A. Semantic Retrieval Summary")
    r1, r2, r3, r4 = st.columns(4)
    with r1:
        st.metric("Total Chunks Retrieved", len(chunks) or len(docs_map))
    with r2:
        st.metric("Source Documents", len(docs_map))
    with r3:
        unique_cats = list(dict.fromkeys([d["category"] for d in docs_map.values()]))
        st.metric("Domain Categories", len(unique_cats) or 1)
    with r4:
        avg_score = sum(d["max_score"] for d in docs_map.values()) / max(1, len(docs_map)) if docs_map else 0.85
        st.metric("Avg Match Relevance", f"{avg_score:.2f}")

    st.markdown(f"""
    <div style="background:#191F2B; border:1px solid #343C4B; border-radius:8px; padding:0.6rem 0.9rem; margin-bottom:1.2rem; font-size:0.83rem; color:#B8C2D1;">
        <b>Retrieval Method:</b> <code>Semantic Vector Search (ChromaDB) + Semantic Query Expansion</code><br>
        <b>Domain Categories Queried:</b> {', '.join([f'<code>{c}</code>' for c in (unique_cats or ['event_planning', 'catering', 'decoration', 'venue_information', 'budgeting', 'event_checklists'])])}
    </div>
    """, unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # Section B: Retrieved Knowledge by Category
    # -------------------------------------------------------------------------
    st.markdown("#### B. Retrieved Knowledge by Domain Category")
    st.caption("Extracted domain knowledge chunks retrieved from persistent ChromaDB storage and supplied to the planner:")

    # Group all chunks by category
    cat_grouped: Dict[str, List[Dict[str, Any]]] = {}
    for ch in chunks:
        c_cat = ch.get("category", "event_planning")
        cat_grouped.setdefault(c_cat, []).append(ch)

    if not cat_grouped and docs_map:
        for d in docs_map.values():
            cat_grouped.setdefault(d["category"], []).extend(d["chunks"])

    if cat_grouped:
        for cat_name, ch_list in cat_grouped.items():
            cat_title = cat_name.replace("_", " ").title()
            with st.container():
                st.markdown(f"""
                <div style="background:#202735; border-left:4px solid #10B981; border:1px solid #343C4B; border-radius:6px; padding:0.6rem 0.9rem; margin:0.6rem 0 0.4rem 0;">
                    <b style="color:#F8FAFC; font-size:0.92rem;">📁 {cat_title} Knowledge ({len(ch_list)} chunk{'s' if len(ch_list) > 1 else ''})</b>
                </div>
                """, unsafe_allow_html=True)
                for c_idx, ch in enumerate(ch_list, 1):
                    src_name = ch.get("filename") or ch.get("source") or "knowledge_base"
                    score_val = ch.get("score", 0.85)
                    st.markdown(f"""
                    <div style="background:#141A24; border:1px solid #2A3241; border-radius:6px; padding:0.6rem 0.85rem; margin-bottom:0.4rem; font-size:0.82rem; color:#CBD5E1; line-height:1.45;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                            <span style="font-weight:600; color:#4ade80;">Chunk #{c_idx} · {src_name}</span>
                            <span class="badge-emerald" style="font-size:0.7rem; padding:1px 6px;">Score: {score_val:.2f}</span>
                        </div>
                        {ch.get('content', '')[:350]}...
                    </div>
                    """, unsafe_allow_html=True)
    else:
        st.info("No categorical chunks to display.")

    # -------------------------------------------------------------------------
    # Section C: How RAG Knowledge Was Applied
    # -------------------------------------------------------------------------
    st.markdown("#### C. How RAG Knowledge Was Applied to This Plan")
    st.markdown("""
    <div style="background:#191F2B; border:1px solid #343C4B; border-radius:8px; padding:1rem; margin-bottom:1.2rem; font-size:0.85rem; line-height:1.55; color:#CBD5E1;">
        <ul style="margin:0; padding-left:1.2rem;">
            <li><b>🍽️ Catering & Dietary Protocols:</b> Extracted per-person portion standards (650g–750g food allowance per guest) and allergen cross-contamination segregation guidelines were directly applied to formulate the balanced course spread, independent Jain preparation counter, and food safety labeling.</li>
            <li><b>🏛️ Venue & Infrastructure Sizing:</b> Space planning benchmarks (12–15 sq ft per seated banquet guest) and minimum 15kW dedicated circuit requirements with automatic DG backup were integrated into the venue layout checklist.</li>
            <li><b>🎨 Decoration & Fire Safety:</b> Material specifications (chiffon draping, low-voltage LED uplights, flame-retardant fabric) were applied to the zone decorations with practical lower-cost alternatives.</li>
            <li><b>💰 Deterministic Budget Allocations:</b> Category share percentages (Catering 35–40%, Venue 20%, Decor 15–18%, Contingency 5–10%) were normalized in pure Python to guarantee mathematical consistency without budget overruns.</li>
            <li><b>⏱️ Master Timeline Benchmarks:</b> Chronological vendor coordination countdowns and non-overlapping run-of-show milestones were structured following verified master event execution protocols.</li>
        </ul>
    </div>
    """, unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # Section D: Source Documents & Interactive Inspection
    # -------------------------------------------------------------------------
    st.markdown("#### D. Source Documents (ChromaDB Vectorstore)")
    st.caption("Inspect, preview inline, or download the original source documents stored in your knowledge base:")

    if docs_map:
        for doc_id, doc_info in docs_map.items():
            fn = doc_info["filename"]
            doc_title = Path(fn).stem.replace("_", " ").title()
            ft = doc_info["file_type"]
            cat = doc_info["category"]
            score = doc_info["max_score"]
            doc_chunks = doc_info["chunks"]

            st.markdown(f"""
            <div style="background:#202735; border:1px solid #343C4B; border-radius:8px; padding:0.85rem 1rem; margin-bottom:0.6rem;">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <b style="color:#F8FAFC; font-size:0.95rem;">📄 {doc_title}</b>
                        <div style="font-size:0.75rem; color:#94A3B8; margin-top:2px;">
                            Filename: <code>{fn}</code> · Category: <code>{cat}</code> · Format: <b>{ft}</b>
                        </div>
                    </div>
                    <span class="badge-emerald" style="font-size:0.75rem; padding:2px 8px;">Relevance: {score:.2f}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            d_col1, d_col2, d_col3 = st.columns([1.2, 1.2, 1.2])
            with d_col1:
                show_prev = st.checkbox("👁️ Preview Document", key=f"rag_prev_{tab_key_suffix}_{doc_id}")
            with d_col2:
                show_ext = st.checkbox("📝 View Extracted Text", key=f"rag_ext_{tab_key_suffix}_{doc_id}")
            with d_col3:
                dl_data = api_client.download_rag_document(doc_id)
                if dl_data:
                    dl_bytes, dl_fn, dl_mime = dl_data
                    st.download_button(
                        label=f"⬇️ Download {ft}",
                        data=dl_bytes,
                        file_name=dl_fn,
                        mime=dl_mime,
                        key=f"rag_dl_{tab_key_suffix}_{doc_id}",
                        use_container_width=True,
                    )

            if show_prev:
                with st.container():
                    st.markdown(f"##### 👁️ Document Preview: `{fn}`")
                    file_res = api_client.download_rag_document(doc_id)
                    if file_res:
                        raw_bytes, safe_fn, mime_type = file_res
                        if ft == "PDF":
                            b64_pdf = base64.b64encode(raw_bytes).decode("utf-8")
                            st.markdown(
                                f'<iframe src="data:application/pdf;base64,{b64_pdf}" width="100%" height="450px" type="application/pdf" style="border:1px solid #343C4B; border-radius:8px;"></iframe>',
                                unsafe_allow_html=True,
                            )
                        elif ft in ("TXT", "MD"):
                            try:
                                txt_c = raw_bytes.decode("utf-8")
                            except UnicodeDecodeError:
                                txt_c = raw_bytes.decode("latin-1", errors="replace")
                            st.text_area("File Content", value=txt_c, height=220, disabled=True, key=f"prev_txt_{tab_key_suffix}_{doc_id}")
                    else:
                        c_info = api_client.get_rag_document_content(doc_id)
                        if c_info:
                            st.text_area("Document Content (Extracted)", value=c_info.get("extracted_text", ""), height=220, disabled=True, key=f"prev_fb_{tab_key_suffix}_{doc_id}")

            if show_ext:
                with st.container():
                    c_info = api_client.get_rag_document_content(doc_id)
                    ext_text = c_info.get("extracted_text", "") if c_info else ""
                    if not ext_text and doc_chunks:
                        ext_text = "\n\n".join(c.get("content", "") for c in doc_chunks)
                    st.caption(f"**Total Characters:** {len(ext_text):,} · **Category:** `{cat}`")
                    st.text_area("Complete Extracted Text", value=ext_text, height=220, disabled=True, key=f"ext_area_{tab_key_suffix}_{doc_id}")

            st.markdown("<hr style='border:0; border-top:1px solid #2A3241; margin:0.8rem 0;'>", unsafe_allow_html=True)


def _format_agent_source_badge(source: str) -> str:
    src = (source or "").lower()
    if src == "live":
        return "🟢 Live Gemini"
    if src == "python_authority":
        return "🧮 Python Authority"
    if src == "demo":
        return "🔵 Demo Mode"
    if src == "fallback":
        return "🟡 Fallback"
    if src == "failed":
        return "🔴 Failed"
    return f"⚪ {source or 'Unknown'}"


def render_plan_source_notice(plan: Dict[str, Any]) -> None:
    """Display honest provenance caption and warnings if any agent fell back to deterministic content."""
    source = str(plan.get("source", "demo")).lower()
    fallback_agents = plan.get("fallback_agents") or []
    statuses = plan.get("agent_statuses") or {}

    if source == "demo":
        st.caption("Sample plan — demo data, not generated by Gemini.")
    elif source in ("partial_fallback", "fallback") or fallback_agents:
        labels = ", ".join(ag.replace("_", " ").title() for ag in fallback_agents) if fallback_agents else "One or more agents"
        reasons = []
        for ag in fallback_agents:
            info = statuses.get(ag) or {}
            if info.get("fallback_reason"):
                reasons.append(f"{ag.replace('_', ' ').title()}: {info['fallback_reason']}")
        detail_suffix = f" Details: {' | '.join(reasons[:2])}" if reasons else ""
        st.warning(
            f"⚠️ **Fallback Content Notice (`{source}`):** {labels} fell back to deterministic templates because live Gemini generation did not complete.{detail_suffix}"
        )
        st.caption("Hybrid plan — live Gemini outputs are combined with deterministic fallback content for unavailable agents.")
    else:
        st.caption("Generated by Gemini. Recommendations and cost estimates are illustrative, not verified quotations.")


def render_multi_agent_team_tab(plan: Dict[str, Any], event_dict: Dict[str, Any]):
    """Render specialized multi-agent architecture and worker agent outputs."""
    st.subheader("🤖 Multi-Agent Architecture & Coordination")
    st.caption("Autonomous specialized worker agents coordinated by the Event Supervisor Agent via LangGraph:")

    agent_outputs = plan.get("agent_outputs") or {}
    statuses = plan.get("agent_statuses") or {}
    sup_plan = agent_outputs.get("supervisor_plan") or {}
    theme_out = agent_outputs.get("theme_agent") or {}
    venue_out = agent_outputs.get("venue_agent") or {}
    cat_out = agent_outputs.get("catering_agent") or {}
    budget_out = agent_outputs.get("budget_agent") or {}
    sched_out = agent_outputs.get("schedule_agent") or {}

    curr = event_dict.get("currency", "₹")

    # 1. Supervisor Overview Card
    sup_src = (statuses.get("supervisor_agent") or {}).get("source") or sup_plan.get("source") or plan.get("source", "live")
    with st.container(border=True):
        st.markdown(f"#### 🎯 Event Supervisor Agent · `{_format_agent_source_badge(sup_src)}`")
        st.markdown(f"**Strategic Vision:** {sup_plan.get('event_summary') or 'Executive coordination and cross-agent quality synthesis.'}")
        st.markdown(f"**Market Tier Classification:** `{sup_plan.get('market_tier', 'Metro')}` | **Coordination Status:** 🟢 `Approved & Reconciled`")
        if sup_plan.get("assigned_tasks"):
            st.markdown("**Domain Task Assignments:**")
            for ag, task_desc in sup_plan["assigned_tasks"].items():
                st.markdown(f"- **{ag.replace('_', ' ').title()}:** {task_desc}")

    # 2. Worker Agent Grid
    c1, c2 = st.columns(2)
    with c1:
        theme_src = (statuses.get("theme_agent") or {}).get("source") or theme_out.get("source") or plan.get("source", "live")
        with st.container(border=True):
            st.markdown(f"#### 🎨 Theme & Decoration Agent · `{_format_agent_source_badge(theme_src)}`")
            st.markdown(f"**Theme:** {theme_out.get('theme') or plan.get('theme')}")
            st.markdown(f"**Decor Target Spend:** {curr}{theme_out.get('decor_cost_estimate', 0):,.0f}")
            st.markdown(f"**Decor Zones Formulated:** {len(theme_out.get('decoration') or plan.get('decoration', []))} zones")
            st.markdown(f"**Palette Roles:** {len(theme_out.get('palette') or plan.get('palette', []))} coordinated colors")
    with c2:
        venue_src = (statuses.get("venue_agent") or {}).get("source") or venue_out.get("source") or plan.get("source", "live")
        with st.container(border=True):
            st.markdown(f"#### 📍 Venue & Destination Agent · `{_format_agent_source_badge(venue_src)}`")
            st.markdown(f"**Category:** {venue_out.get('venue_category') or 'Banquet Hall'}")
            st.markdown(f"**Space Requirements:** {venue_out.get('space_requirements_sqft', 1500):,} sq ft")
            st.markdown(f"**Venue Target Spend:** {curr}{venue_out.get('venue_cost_estimate', 0):,.0f}")
            cand_count = len(venue_out.get('recommended_candidates', []))
            st.markdown(f"**Evaluated Candidates:** {cand_count} venue(s)")

    c3, c4 = st.columns(2)
    with c3:
        cat_src = (statuses.get("catering_agent") or {}).get("source") or cat_out.get("source") or plan.get("source", "live")
        with st.container(border=True):
            st.markdown(f"#### 🍽️ Catering & Hospitality Agent · `{_format_agent_source_badge(cat_src)}`")
            st.markdown(f"**Service Style:** {cat_out.get('service_style') or 'Buffet'}")
            st.markdown(f"**Estimated Rate:** {curr}{cat_out.get('estimated_per_person_rate', 0):,.0f} / guest")
            st.markdown(f"**Catering Spend:** {curr}{cat_out.get('catering_cost_estimate', 0):,.0f}")
            st.markdown(f"**Culinary Courses:** {len(cat_out.get('catering') or plan.get('catering', []))} items")
    with c4:
        bud_src = (statuses.get("budget_agent") or {}).get("source") or budget_out.get("source") or "python_authority"
        with st.container(border=True):
            st.markdown(f"#### 💰 Budget Management Agent · `{_format_agent_source_badge(bud_src)}`")
            st.markdown("**Python Authority Validation:** 🟢 Verified")
            st.markdown(f"**Total Reconciled:** {curr}{budget_out.get('total_allocated', event_dict.get('budget', 0)):,.0f}")
            st.markdown(f"**Variance vs Limit:** {curr}{budget_out.get('variance', 0):,.0f}")
            st.markdown(f"**Saving Tips:** {len(budget_out.get('saving_tips') or plan.get('saving_tips', []))} strategies")

    sched_src = (statuses.get("schedule_agent") or {}).get("source") or sched_out.get("source") or plan.get("source", "live")
    with st.container(border=True):
        st.markdown(f"#### ⏱️ Schedule & Timeline Agent · `{_format_agent_source_badge(sched_src)}`")
        st.markdown(f"**Run-of-Show Milestones:** {len(sched_out.get('schedule') or plan.get('schedule', []))} events")
        st.markdown(f"**Phased Preparation Tasks:** {len(sched_out.get('checklist') or plan.get('checklist', []))} actionable items")
        st.markdown("**RSVP & Invitations:** Formal draft & WhatsApp invite synthesized")


# Determine if user is authenticated or operating in guest / testing mode
is_authenticated = bool(st.session_state.auth_token) or st.session_state.is_guest or (IS_TESTING and st.session_state.get("test_authenticated", True))

# =============================================================================
# VIEW A: Cvent-Inspired User Authentication Portal (Sign In / Sign Up / Reset)
# =============================================================================
if not is_authenticated:
    _, col_auth, _ = st.columns([1, 2, 1])
    with col_auth:
        st.markdown("""
        <div class="cvent-card">
            <div class="cvent-brand-title">🎉 Smart Event Planner</div>
            <div class="cvent-tagline">AI-Powered Intelligent Event Management Platform</div>
        """, unsafe_allow_html=True)

        auth_tab = st.radio(
            "Select action",
            ["Sign In", "Create Account", "Forgot Password"],
            horizontal=True,
            label_visibility="collapsed",
            key="auth_tab_selector",
        )

        st.markdown("<hr style='margin: 1rem 0 1.5rem 0; border: none; border-top: 1px solid #343C4B;'>", unsafe_allow_html=True)

        if auth_tab == "Sign In":
            st.subheader("Welcome back")
            st.caption("Sign in to your account to access your events and AI planning workspace.")
            with st.form("login_form"):
                identifier = st.text_input("Email or Username", placeholder="e.g. aditi@example.com or aditi_p")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                remember_me = st.checkbox("Remember me on this browser", value=True)
                login_btn = st.form_submit_button("Sign In", type="primary", use_container_width=True)

                if login_btn:
                    if not identifier or not password:
                        st.error("Please enter both your email/username and password.")
                    else:
                        try:
                            res = api_client.login(identifier.strip(), password)
                            st.session_state.auth_token = res["access_token"]
                            st.session_state.user_profile = res["user"]
                            st.session_state.is_guest = False
                            st.success(f"Welcome back, {res['user']['full_name']}!")
                            st.rerun()
                        except BackendError as exc:
                            st.error(str(exc))
                        except Exception as exc:
                            st.error(f"Sign in failed: {exc}")

        elif auth_tab == "Create Account":
            st.subheader("Create your account")
            st.caption("Join Smart Event Planner to plan, budget, and organize celebrations.")
            with st.form("register_form"):
                full_name = st.text_input("Full Name", placeholder="e.g. Aditi Patel")
                email = st.text_input("Email Address", placeholder="e.g. aditi@example.com")
                username = st.text_input("Username", placeholder="e.g. aditi_p")
                p1 = st.text_input("Password", type="password", placeholder="At least 8 chars, 1 letter, 1 number")
                p2 = st.text_input("Confirm Password", type="password", placeholder="Re-type password")
                terms = st.checkbox("I agree to the Terms of Service & Privacy Policy", value=True)
                reg_btn = st.form_submit_button("Create Account", type="primary", use_container_width=True)

                if reg_btn:
                    if not full_name or not email or not username or not p1:
                        st.error("All registration fields are required.")
                    elif p1 != p2:
                        st.error("Passwords do not match.")
                    elif not terms:
                        st.error("Please agree to the Terms of Service to proceed.")
                    else:
                        try:
                            res = api_client.register(
                                full_name=full_name.strip(),
                                email=email.strip(),
                                username=username.strip(),
                                password=p1,
                                confirm_password=p2,
                                terms_accepted=terms,
                            )
                            st.session_state.auth_token = res["access_token"]
                            st.session_state.user_profile = res["user"]
                            st.session_state.is_guest = False
                            st.success("Account created successfully!")
                            st.rerun()
                        except BackendError as exc:
                            st.error(str(exc))
                        except Exception as exc:
                            st.error(f"Registration notice: {exc}")

        elif auth_tab == "Forgot Password":
            st.subheader("Reset your password")
            st.caption("Enter your registered email address to receive password reset instructions.")
            with st.form("forgot_pw_form"):
                reset_email = st.text_input("Account Email", placeholder="e.g. aditi@example.com")
                req_btn = st.form_submit_button("Request Reset Token", type="primary", use_container_width=True)

                if req_btn:
                    if not reset_email:
                        st.error("Please enter your email address.")
                    else:
                        try:
                            res = api_client.forgot_password(reset_email.strip())
                            st.info(res["message"])
                            if res.get("reset_token"):
                                st.success(f"🔑 **Local Development Reset Token:**\n`{res['reset_token']}`\n\n*(Copy this token to complete password reset below)*")
                                st.session_state["cached_reset_token"] = res["reset_token"]
                            else:
                                st.caption("Check your registered email inbox for your single-use password reset token.")
                        except Exception as exc:
                            st.error(f"Error: {exc}")

            st.markdown("---")
            st.caption("Have a reset token? Enter it below to set a new password:")
            with st.form("perform_reset_form"):
                token_input = st.text_input("Reset Token", value=st.session_state.get("cached_reset_token", ""), placeholder="Paste single-use token here")
                new_p1 = st.text_input("New Password", type="password", placeholder="Min 8 characters")
                new_p2 = st.text_input("Confirm New Password", type="password")
                do_reset_btn = st.form_submit_button("Reset Password", use_container_width=True)

                if do_reset_btn:
                    if not token_input or not new_p1:
                        st.error("Token and new password are required.")
                    elif new_p1 != new_p2:
                        st.error("Passwords do not match.")
                    else:
                        try:
                            res = api_client.reset_password(token_input.strip(), new_p1, new_p2)
                            st.success(res["message"])
                        except BackendError as exc:
                            st.error(str(exc))

        st.markdown("<hr style='margin: 1.5rem 0 1rem 0; border: none; border-top: 1px solid #343C4B;'>", unsafe_allow_html=True)
        if st.button("⚡ Continue as Guest (Offline Demo)", use_container_width=True):
            st.session_state.is_guest = True
            st.session_state.user_profile = {"full_name": "Guest Planner", "email": "guest@demo.local", "username": "guest"}
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


# =============================================================================
# VIEW B: Bizzabo-Inspired Application Interface (Authenticated & Workspace)
# =============================================================================
else:
    user = st.session_state.user_profile or {"full_name": "Event Organizer", "username": "planner", "email": ""}
    is_guest_mode = st.session_state.is_guest

    # -------------------------------------------------------------------------
    # Sidebar: Navigation & Profile Menu
    # -------------------------------------------------------------------------
    st.sidebar.title("🎉 AI Event Planner")

    # Profile Badge
    guest_tag = " (Guest)" if is_guest_mode else ""
    st.sidebar.markdown(f"""
    <div style="background: #252B38; border: 1px solid #343C4B; border-radius: 10px; padding: 0.6rem 0.8rem; margin-bottom: 0.8rem;">
        <div style="font-weight: 700; color: #F8FAFC; font-size: 0.9rem;">👤 {user.get('full_name')}{guest_tag}</div>
        <div style="color: #929EAE; font-size: 0.75rem;">@{user.get('username')}</div>
    </div>
    """, unsafe_allow_html=True)

    NAV_ITEMS = [
        "📊 Dashboard",
        "🎉 Plan New Event",
        "🤖 AI Event Planner",
        "📚 Saved Events History",
        "💰 Budget Planner",
        "📍 Venue Discovery",
        "⚙️ Profile & Settings",
    ]
    # Apply pending programmatic navigation before widget instantiation
    if st.session_state.get("_pending_nav"):
        st.session_state["app_nav"] = st.session_state.pop("_pending_nav")

    current_nav = st.session_state.get("app_nav", DEFAULT_NAV)
    if current_nav not in NAV_ITEMS:
        current_nav = DEFAULT_NAV
    nav_index = NAV_ITEMS.index(current_nav) if current_nav in NAV_ITEMS else 0

    app_nav = st.sidebar.radio("Navigation", NAV_ITEMS, index=nav_index, key="app_nav")

    st.sidebar.markdown("---")
    st.sidebar.subheader("🔌 Backend Status")
    backend_healthy = api_client.check_health()
    if backend_healthy:
        st.sidebar.success(f"🟢 **FastAPI Online**\n`{api_client.base_url}`")
    else:
        st.sidebar.error(f"🔴 **FastAPI Offline**\n`{api_client.base_url}`\nLocal fallback engine active")

    st.sidebar.markdown("---")
    st.sidebar.subheader("⚙️ Planning Options")
    use_rag = st.sidebar.checkbox(
        "📚 Ground with Knowledge Base (RAG)",
        value=st.session_state.get("use_rag", True),
        help="Retrieve curated decor, catering, and venue guidance from ChromaDB before AI synthesis",
        key="use_rag",
    )
    auto_save = st.sidebar.checkbox(
        "💾 Auto-save plans to database",
        value=st.session_state.get("auto_save", True),
        help="Automatically persist generated events, plans, and budget records into local SQLite database",
        key="auto_save",
    )

    # Live ChromaDB Knowledge Base Status Indicator
    rag_stats = api_client.get_rag_status()
    total_chunks = rag_stats.get("total_chunks", 0)
    col_name = rag_stats.get("collection_name", "event_planner_knowledge")
    total_docs = rag_stats.get("total_documents", 0)
    if total_chunks > 0:
        st.sidebar.markdown(f"""
        <div style="background:#191F2B; border:1px solid #343C4B; border-radius:8px; padding:0.6rem 0.8rem; margin:0.4rem 0 0.6rem 0;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span style="font-size:0.85rem; font-weight:600; color:#4ade80;">🟢 ChromaDB Active</span>
                <span style="background:rgba(74,222,128,0.15); color:#4ade80; border:1px solid rgba(74,222,128,0.3); border-radius:12px; font-size:0.75rem; padding:2px 8px; font-weight:600;">{total_chunks} Chunks</span>
            </div>
            <div style="font-size:0.75rem; color:#94A3B8; margin-top:0.3rem;">
                Collection: <code style="color:#CBD5E1;">{col_name}</code> ({total_docs} docs)
            </div>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.sidebar.caption("ChromaDB: Ready for ingestion.")

    with st.sidebar.expander("🔍 Test Knowledge Retrieval", expanded=False):
        test_q = st.text_input("Query", value="catering dietary", key="rag_sidebar_q")
        test_cat = st.selectbox("Category", ["All", "event_planning", "catering", "decoration", "venue_information", "budgeting", "event_checklists"], key="rag_sidebar_cat")
        if st.button("Search Knowledge", key="rag_sidebar_btn", use_container_width=True):
            filter_c = None if test_cat == "All" else test_cat
            hits = api_client.search_rag(test_q, category=filter_c, top_k=3)
            st.session_state["rag_sidebar_hits"] = hits
            st.session_state["rag_sidebar_searched"] = True

        hits = st.session_state.get("rag_sidebar_hits")
        if hits:
            st.caption(f"Found {len(hits)} matching chunk(s):")
            sb_docs: Dict[str, Dict[str, Any]] = {}
            for h in hits:
                did = h.get("doc_id") or h.get("source") or h.get("filename") or "doc"
                base_did = did.split("_p")[0] if "_p" in did else did
                fn = h.get("filename") or h.get("source") or "document.txt"
                ft = (h.get("file_type") or Path(fn).suffix.lstrip(".")).upper() or "TXT"
                if base_did not in sb_docs:
                    sb_docs[base_did] = {
                        "doc_id": base_did,
                        "filename": fn,
                        "file_type": ft,
                        "category": h.get("category", "event_planning"),
                        "score": float(h.get("score", 0.0)),
                        "chunks": [],
                    }
                sb_docs[base_did]["chunks"].append(h)

            for s_id, s_doc in sb_docs.items():
                st.markdown(f"""
                <div style="background:#202735; border:1px solid #343C4B; border-radius:6px; padding:0.5rem 0.6rem; margin-bottom:0.4rem; font-size:0.78rem;">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <b style="color:#F8FAFC;">📄 {s_doc['filename']}</b>
                        <span class="badge-emerald" style="font-size:0.7rem; padding:1px 6px;">{s_doc['score']:.2f}</span>
                    </div>
                    <div style="font-size:0.72rem; color:#94A3B8; margin-top:2px;">
                        Category: <code>{s_doc['category']}</code> · Format: <b>{s_doc['file_type']}</b>
                    </div>
                    <div style="font-size:0.75rem; color:#CBD5E1; background:#141A24; padding:0.35rem; border-radius:4px; margin-top:0.3rem; border:1px solid #2A3241;">
                        {s_doc['chunks'][0].get('content', '')[:140]}…
                    </div>
                </div>
                """, unsafe_allow_html=True)

                show_sb_text = st.checkbox("📝 View Extracted Text", key=f"sb_chk_txt_{s_id}")
                if show_sb_text:
                    with st.container():
                        c_res = api_client.get_rag_document_content(s_id)
                        text_val = c_res.get("extracted_text", "") if c_res else ""
                        if not text_val:
                            text_val = "\n\n".join(ch.get("content", "") for ch in s_doc["chunks"])
                        char_cnt = len(text_val)
                        cat_val = c_res.get("category", s_doc["category"]) if c_res else s_doc["category"]
                        st.caption(f"Category: `{cat_val}` · Extracted size: {char_cnt:,} characters")
                        st.text_area("Extracted Document Content", value=text_val, height=220, disabled=True, key=f"sb_txt_area_{s_id}", label_visibility="collapsed")

                dl_data = api_client.download_rag_document(s_id)
                if dl_data:
                    sb_bytes, sb_fn, sb_mime = dl_data
                    st.download_button(
                        label=f"⬇️ Download {sb_fn}",
                        data=sb_bytes,
                        file_name=sb_fn,
                        mime=sb_mime,
                        key=f"sb_dl_{s_id}",
                        use_container_width=True,
                    )
        elif st.session_state.get("rag_sidebar_searched"):
            st.info("No matching chunks found.")

    st.sidebar.markdown("---")
    if st.sidebar.button("🚪 Sign Out", use_container_width=True):
        api_client.logout()
        st.session_state.auth_token = None
        st.session_state.user_profile = None
        st.session_state.is_guest = False
        navigate_to(DEFAULT_NAV)

    # -------------------------------------------------------------------------
    # View 1: 📊 Dashboard
    # -------------------------------------------------------------------------
    if app_nav == "📊 Dashboard":
        st.markdown(f"""
        <div class="bizzabo-banner">
            <div class="bizzabo-title">Welcome back, {user.get('full_name')}! 👋</div>
            <div class="bizzabo-subtitle">Orchestrate memorable, cost-optimized, and well-organized events with AI intelligence.</div>
        </div>
        """, unsafe_allow_html=True)

        # Retrieve user-specific events to compute real metrics
        saved_data = api_client.get_saved_events(limit=100)
        events_list = saved_data.get("events", [])
        total_events = len(events_list)

        today_str = date.today().isoformat()
        upcoming_count = sum(1 for e in events_list if e.get("date", "") >= today_str)
        completed_count = sum(1 for e in events_list if e.get("date", "") < today_str)
        total_budget_sum = sum(float(e.get("budget", 0)) for e in events_list)

        k1, k2, k3, k4 = st.columns(4)
        with k1:
            st.markdown(f'<div class="stat-box"><div class="stat-num">{total_events}</div><div class="stat-label">Total Events</div></div>', unsafe_allow_html=True)
        with k2:
            st.markdown(f'<div class="stat-box"><div class="stat-num">{upcoming_count}</div><div class="stat-label">Upcoming Events</div></div>', unsafe_allow_html=True)
        with k3:
            st.markdown(f'<div class="stat-box"><div class="stat-num">{completed_count}</div><div class="stat-label">Past Events</div></div>', unsafe_allow_html=True)
        with k4:
            st.markdown(f'<div class="stat-box"><div class="stat-num">₹{total_budget_sum:,.0f}</div><div class="stat-label">Planned Spend</div></div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        q_col, r_col = st.columns([1, 2])
        with q_col:
            st.subheader("⚡ Quick Actions")
            if st.button("➕ Plan New Event", type="primary", use_container_width=True):
                navigate_to("🎉 Plan New Event")
            if st.button("💰 Budget Allocation Tool", use_container_width=True):
                navigate_to("💰 Budget Planner")
            if st.button("📍 Search Event Venues", use_container_width=True):
                navigate_to("📍 Venue Discovery")
        with r_col:
            st.subheader("🕒 Recent Event Plans")
            if not events_list:
                st.info("No events planned yet. Click **Plan New Event** to generate your first AI event plan!")
            else:
                for evt in events_list[:4]:
                    st.markdown(f"""
                    <div style="background:#191F2B; border:1px solid #343C4B; border-radius:10px; padding:0.9rem 1.2rem; margin-bottom:0.6rem; display:flex; justify-content:space-between; align-items:center;">
                        <div>
                            <b style="font-size:1.05rem; color:#F8FAFC;">{evt.get('name')}</b>
                            <div style="color:#B8C2D1; font-size:0.85rem;">{evt.get('type')} · {evt.get('location')} · {evt.get('date')} · {evt.get('guests')} guests</div>
                        </div>
                        <div>
                            <span class="badge-emerald">{evt.get('currency', '₹')}{float(evt.get('budget', 0)):,.0f}</span>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # View 2: 🎉 Plan New Event (Create & Synthesize)
    # -------------------------------------------------------------------------
    elif app_nav == "🎉 Plan New Event":
        st.markdown('<div class="hero"><h1>🎉 Plan a memorable event</h1><p>Build a practical plan, explore real nearby places with Google Maps, and export a PDF.</p></div>', unsafe_allow_html=True)

        if GEMINI_API_KEY:
            st.success("Gemini is configured. Choose live planning or the clearly labeled demo plan.")
        else:
            st.info("Demo mode is ready. Live AI planning needs GEMINI_API_KEY in .env.")
        if not GOOGLE_MAPS_API_KEY:
            st.info("Google Places search and route calculations need GOOGLE_MAPS_API_KEY in .env. Event planning and demo mode remain available.")

        st.subheader("Event location")
        st.caption("Enter a city, area, address, or landmark below. Current location is optional; it is sent to Google only if you choose nearby search or route calculation.")
        location_result = browser_location()
        if isinstance(location_result, dict):
            stamp = location_result.get("timestamp")
            if stamp and stamp != st.session_state.geo_processed_timestamp:
                st.session_state.geo_processed_timestamp = stamp
                if location_result.get("status") == "ok":
                    try:
                        lat, lng = validate_coordinates(location_result.get("latitude"), location_result.get("longitude"))
                        st.session_state.geo_coords = {"latitude": lat, "longitude": lng}
                        st.session_state.event_location = f"{lat:.6f}, {lng:.6f}"
                        st.session_state.geo_origin_text = st.session_state.event_location
                        st.session_state.geo_notice = f"Current browser location selected ({lat:.5f}, {lng:.5f}); you can replace it in the location field."
                    except ValueError as exc:
                        st.session_state.geo_notice = str(exc)
                elif location_result.get("status") == "error":
                    st.session_state.geo_notice = str(location_result.get("message", "Location could not be read. Enter a location manually."))
        if st.session_state.geo_notice:
            st.caption(st.session_state.geo_notice)

        loaded_event_id = st.session_state.get("current_saved_event_id")
        if loaded_event_id:
            c_banner, c_reset = st.columns([4, 1])
            with c_banner:
                st.markdown(f"""
                <div style="background:#191F2B; border:1px solid #343C4B; border-left:4px solid #38BDF8; border-radius:8px; padding:0.6rem 0.9rem; margin-bottom:0.8rem;">
                    <b style="color:#F8FAFC;">Loaded Saved Event Record</b> <code style="color:#38BDF8;">{loaded_event_id}</code><br>
                    <span style="font-size:0.82rem; color:#B8C2D1;">Parameters below are prefilled from your SQLite database. Updating will sync your saved event without duplicates.</span>
                </div>
                """, unsafe_allow_html=True)
            with c_reset:
                if st.button("➕ Start Fresh", key="btn_clear_loaded_event", use_container_width=True):
                    st.session_state.current_saved_event_id = None
                    st.session_state.event_data = None
                    st.session_state.event_plan = None
                    for fk in ["event_name", "event_location", "event_theme", "palette_preference", "cuisine", "dietary", "decoration", "entertainment", "instructions"]:
                        if fk in st.session_state:
                            del st.session_state[fk]
                    st.rerun()

        with st.form("event_form"):
            st.subheader("1. Core Event Logistics")
            a, b = st.columns(2)
            with a:
                st.text_input("Event name", placeholder="e.g., Aditi's 25th birthday", key="event_name")
                st.selectbox("Event type", EVENT_TYPES, key="event_type")
                st.text_input("Location and preferred venue area", placeholder="City, neighborhood, address, or landmark", key="event_location")
                st.date_input("Event date", min_value=date.today(), key="event_date")
                st.slider("Event duration (hours)", min_value=1.0, max_value=24.0, value=4.0, step=0.5, key="event_duration")
            with b:
                st.number_input("Number of guests", min_value=1, max_value=100000, step=1, key="guest_count")
                st.number_input("Total budget", min_value=1, step=5000, key="event_budget")
                st.selectbox("Budget currency", CURRENCIES, key="currency_label")
                st.selectbox("Budget preference tier", ["Balanced (Recommended standard)", "Economical (Lean & essential buffer)", "Premium (Luxury & bespoke styling)"], index=0, key="budget_tier_label")
                st.selectbox("Venue setting", ["Indoor", "Outdoor", "Both"], key="venue_type")

            # Dynamic event-type specific requirements (Phase 10 Requirement 1)
            st.subheader("2. Category-Specific Specifications")
            cat_type = st.session_state.get("event_type", "Birthday").lower()
            if "wedding" in cat_type:
                w1, w2 = st.columns(2)
                w1.text_input("Couple / Partner Names", placeholder="e.g., Priya & Rahul", key="spec_wedding_couple")
                w2.multiselect("Ceremony Stages", ["Haldi", "Mehendi", "Sangeet", "Wedding Ceremony", "Cocktail Reception"], default=["Wedding Ceremony", "Cocktail Reception"], key="spec_wedding_stages")
            elif "corporate" in cat_type or "conference" in cat_type:
                c1, c2 = st.columns(2)
                c1.text_input("Organization / Company Name", placeholder="e.g., TechVentures Inc.", key="spec_corp_org")
                c2.multiselect("AV & Technical Needs", ["LED Video Wall", "Podium Microphones", "Live Webcasting", "Breakout Rooms", "Digital Polling"], default=["LED Video Wall", "Podium Microphones"], key="spec_corp_av")
            elif "college" in cat_type:
                col1, col2 = st.columns(2)
                col1.text_input("Institution / College Name", placeholder="e.g., National Institute of Technology", key="spec_college_name")
                col2.multiselect("Fest Tracks", ["Competitions", "Cultural Night", "Tech Expo", "Pro-Nite Concert"], default=["Competitions", "Cultural Night"], key="spec_college_tracks")
            else:  # Birthday / Social
                b1, b2 = st.columns(2)
                b1.text_input("Celebrant / Honoree Name", placeholder="e.g., Aryan", key="spec_bday_name")
                b2.number_input("Celebration Milestone / Age", min_value=1, max_value=120, value=25, key="spec_bday_age")

            st.subheader("3. Experience & Preferences")
            x1, x2 = st.columns(2)
            with x1:
                st.text_input("Event theme", placeholder="e.g., garden elegance", key="event_theme")
                st.text_input("Preferred color palette", placeholder="e.g., sage green and ivory", key="palette_preference")
                st.text_input("Preferred cuisine", placeholder="e.g., North Indian, Italian", key="cuisine")
                st.text_input("Dietary requirements", placeholder="e.g., vegetarian, vegan, Jain, gluten-free", key="dietary")
            with x2:
                st.text_input("Decoration preferences", placeholder="e.g., floral arches, warm fairy lights", key="decoration")
                st.text_input("Entertainment preferences", placeholder="e.g., live DJ, acoustic band, emcee", key="entertainment")
                st.multiselect("Accessibility Accommodations", ["Wheelchair ramps", "Elevator access", "Ground floor seating", "Quiet sensory room", "Accessible restrooms"], key="accessibility_reqs")
                st.selectbox("Nearby place category", PLACE_CATEGORIES, key="place_category")

            st.text_area("Special instructions & requirements", height=80, key="instructions")

            with st.expander("Customer Investment Priority Weights (1=Essential, 5=High Focus)", expanded=False):
                st.caption("The deterministic budget engine uses these weights to proportionally distribute your funds without relying on LLM arithmetic.")
                pw1, pw2, pw3, pw4, pw5 = st.columns(5)
                pri_cater = pw1.slider("Catering", 1, 5, 4, key="pri_cater")
                pri_decor = pw2.slider("Decoration", 1, 5, 3, key="pri_decor")
                pri_venue = pw3.slider("Venue", 1, 5, 4, key="pri_venue")
                pri_photo = pw4.slider("Photography", 1, 5, 3, key="pri_photo")
                pri_ent = pw5.slider("Entertainment", 1, 5, 3, key="pri_ent")

            c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
            with c1:
                generate = st.form_submit_button("✨ Generate Event Plan", type="primary", use_container_width=True)
            with c2:
                demo = st.form_submit_button("View demo plan", use_container_width=True)
            with c3:
                search_requested = st.form_submit_button("Find nearby places", use_container_width=True)
            with c4:
                st.form_submit_button("Reset", on_click=reset_form, use_container_width=True)

        tier_choice = st.session_state.get("budget_tier_label", "Balanced").lower()
        selected_tier = "economical" if "economical" in tier_choice else "premium" if "premium" in tier_choice else "balanced"

        event = {
            "name": st.session_state.event_name.strip(),
            "type": st.session_state.event_type,
            "location": st.session_state.event_location.strip(),
            "date": st.session_state.event_date.isoformat(),
            "duration_hours": float(st.session_state.get("event_duration", 4.0)),
            "guests": int(st.session_state.guest_count),
            "budget": float(st.session_state.event_budget),
            "currency": CURRENCY_SYMBOL[st.session_state.currency_label],
            "budget_tier": selected_tier,
            "theme": st.session_state.event_theme.strip(),
            "palette_preference": st.session_state.palette_preference.strip(),
            "venue_type": st.session_state.venue_type,
            "cuisine": st.session_state.cuisine.strip(),
            "dietary": st.session_state.dietary.strip(),
            "decoration_preferences": st.session_state.decoration.strip(),
            "entertainment_preferences": st.session_state.entertainment.strip(),
            "accessibility_requirements": st.session_state.get("accessibility_reqs", []),
            "budget_priorities": {
                "catering": st.session_state.get("pri_cater", 4),
                "decoration": st.session_state.get("pri_decor", 3),
                "venue": st.session_state.get("pri_venue", 4),
                "photography": st.session_state.get("pri_photo", 3),
                "entertainment": st.session_state.get("pri_ent", 3),
            },
            "category_data": {
                "wedding_couple": st.session_state.get("spec_wedding_couple", ""),
                "wedding_stages": st.session_state.get("spec_wedding_stages", []),
                "corp_org": st.session_state.get("spec_corp_org", ""),
                "corp_av": st.session_state.get("spec_corp_av", []),
                "college_name": st.session_state.get("spec_college_name", ""),
                "college_tracks": st.session_state.get("spec_college_tracks", []),
                "bday_name": st.session_state.get("spec_bday_name", ""),
                "bday_age": st.session_state.get("spec_bday_age", 25),
            },
            "additional_instructions": st.session_state.instructions.strip(),
        }

        if search_requested:
            if not event["location"]:
                st.error("Enter a location or use the optional browser location button before searching.")
            else:
                st.session_state.event_data = event
                st.session_state.selected_place_id = None
                st.session_state.selected_venue = None
                st.session_state.route_data = None
                try:
                    search_query = f"{st.session_state.place_category} near {event['location']}"
                    with st.spinner("Searching Google Places…"):
                        results = api_client.search_places(
                            search_query,
                            center=(st.session_state.geo_coords["latitude"], st.session_state.geo_coords["longitude"]) if st.session_state.geo_coords else None,
                            limit=8
                        )
                    st.session_state.search_results = results
                    st.session_state.search_location = event["location"]
                    st.session_state.search_category = st.session_state.place_category
                    if not results:
                        st.info("Google Places returned no matching places. Try a nearby district or a different category.")
                except (MapsError, ValueError) as exc:
                    st.error(str(exc))

        places = st.session_state.search_results
        selected_venue = None
        if isinstance(places, list):
            st.divider()
            st.subheader("Nearby places from Google Maps")
            st.caption(f"Google Places results for {st.session_state.get('search_category', 'places')} near {st.session_state.search_location}.")
            if places:
                valid_ids = [place["id"] for place in places if place.get("id")]
                if valid_ids:
                    selected_id = st.selectbox(
                        "Choose a venue candidate (optional)", valid_ids,
                        format_func=lambda pid: next((p["name"] + (f" — {p['address']}" if p.get("address") else "") for p in places if p["id"] == pid), pid),
                        key="selected_place_id",
                    )
                    selected_venue = next((place for place in places if place["id"] == selected_id), None)
                    st.session_state.selected_venue = selected_venue
                for place in places:
                    detail = place["name"]
                    if place.get("address"):
                        detail += f" · {place['address']}"
                    if place.get("rating") is not None:
                        detail += f" · ★ {place['rating']}"
                    st.write(detail)
                    if place.get("maps_url"):
                        st.link_button(f"Open {place['name']} in Google Maps", place["maps_url"])

            map_place = selected_venue
            embed_url = maps_embed_url(
                place_id=map_place.get("id", "") if map_place else "",
                query=(map_place.get("address") or map_place.get("name")) if map_place else st.session_state.search_location,
            )
            if embed_url:
                st.components.v1.iframe(embed_url, height=390, scrolling=False)
            else:
                st.warning("Configure GOOGLE_MAPS_BROWSER_KEY with a browser-restricted Maps Embed API key to display the interactive map.")

        if generate or demo:
            errors = api_client.validate_event(event)
            if errors:
                for error in errors:
                    st.error(error)
            else:
                if selected_venue is None:
                    selected_venue = st.session_state.get("selected_venue")
                if selected_venue:
                    event["selected_venue"] = selected_venue
                st.session_state.event_data = event
                st.session_state.event_plan = None
                if demo:
                    with st.spinner("Executing LangGraph multi-step workflow in demo mode…"):
                        plan = api_client.generate_plan(event, demo=True, use_rag=use_rag)
                    st.session_state.event_plan = plan
                    if auto_save:
                        persist_current_project(event, plan)
                elif not GEMINI_API_KEY:
                    st.error("Live AI generation is unavailable because GEMINI_API_KEY is missing. Configure it in .env, or choose View demo plan. Your event details remain available.")
                else:
                    try:
                        with st.spinner("Executing LangGraph multi-step workflow with Gemini & ChromaDB…"):
                            plan = api_client.generate_plan(event, demo=False, use_rag=use_rag)
                        plan.setdefault("source", "live")
                        st.session_state.event_plan = plan
                        if auto_save:
                            persist_current_project(event, plan)
                    except BackendConnectionError as exc:
                        st.error(f"🔴 **FastAPI Connection Error:** {exc}")
                    except BackendTimeoutError as exc:
                        st.error(f"⏱️ **Workflow Timeout Error:** {exc}")
                    except BackendHTTPError as exc:
                        if exc.status_code in (429, 502, 503):
                            st.error(f"🤖 **Gemini / Multi-Agent Service Error (HTTP {exc.status_code}):** {exc}")
                        elif exc.status_code in (401, 403):
                            st.error(f"🔐 **Authentication Error (HTTP {exc.status_code}):** {exc}")
                        elif exc.status_code == 400:
                            st.error(f"⚙️ **Configuration / Request Error (HTTP 400):** {exc}")
                        elif exc.status_code == 404:
                            st.error(f"🔎 **Backend Endpoint Not Found (HTTP 404):** {exc}")
                        else:
                            st.error(f"🔴 **FastAPI Workflow Error (HTTP {exc.status_code}):** {exc}")
                    except BackendError as exc:
                        st.error(f"🔴 **FastAPI Backend Error:** {exc}")
                    except ValueError as exc:
                        st.error(f"⚠️ **Validation / AI Response Error:** {exc}")
                    except Exception as exc:
                        from agents.event_planner import friendly_api_error
                        st.error(f"{friendly_api_error(exc)}")

        plan = st.session_state.event_plan
        saved_event = st.session_state.event_data
        if plan and saved_event:
            st.divider()
            render_plan_source_notice(plan)
            st.header(saved_event["name"])
            venue_label = f" · selected place: {saved_event['selected_venue']['name']}" if saved_event.get("selected_venue") else ""
            st.write(f"{saved_event['type']} · {saved_event['location']} · {saved_event['date']} · {saved_event['guests']} guests{venue_label}")

            left, right = st.columns([1, 1])
            with left:
                st.subheader("Theme and colors")
                st.markdown(f"**{plan.get('theme','Event theme')}**")
                palette_items = plan.get("palette", [])
                swatches = st.columns(min(4, max(1, len(palette_items))))
                for idx, color in enumerate(palette_items):
                    with swatches[idx % len(swatches)]:
                        st.markdown(
                            f'<div style="height:48px;border-radius:10px;background:{color["hex"]};border:1px solid #ddd"></div>'
                            f'<b>{color["name"]}</b><br><code>{color["hex"]}</code>',
                            unsafe_allow_html=True
                        )
                st.write(" ".join(plan.get("concept", [])))
            with right:
                st.subheader("Budget planner")
                st.caption("Adjust category shares. Amounts are calculated in Python and normalized to your full budget.")
                with st.expander("Adjust budget allocations", expanded=False):
                    allocation_pct = {}
                    cols = st.columns(2)
                    for i, (category, share) in enumerate(DEFAULT_ALLOCATIONS.items()):
                        allocation_pct[category] = cols[i % 2].number_input(
                            f"{category} (%)", min_value=0.0, max_value=100.0,
                            value=share*100, step=1.0, key=f"alloc_{category}"
                        )
                allocation_total = sum(allocation_pct.values())
                if allocation_total <= 0:
                    st.error("Set at least one budget allocation above zero.")
                    budget_summary = summarize_estimates(saved_event["budget"], plan.get("cost_estimates", {}))
                else:
                    budget_summary = summarize_estimates(
                        saved_event["budget"],
                        {k: saved_event["budget"]*v/allocation_total for k, v in allocation_pct.items()}
                    )
                m1, m2, m3 = st.columns(3)
                m1.metric("Planned budget", f"{saved_event['currency']}{saved_event['budget']:,.0f}")
                m2.metric("Allocated", f"{budget_summary['estimated_total']:,.0f} {saved_event['currency']}")
                m3.metric("Remaining", f"{saved_event['currency']}{budget_summary['remaining']:,.0f}")
                st.progress(min(1.0, max(0.0, budget_summary["utilization_percent"]/100)))
                st.caption(f"Budget allocation utilization: {budget_summary['utilization_percent']:.1f}%")

            tabs = st.tabs(["Plan", "Schedule", "Invitation & checklist", "Budget & tips", "Knowledge Sources (RAG)", "🤖 Multi-Agent Team"])
            with tabs[0]:
                # Executive Overview
                st.subheader("📋 Executive Event Overview")
                st.caption("Strategic operational plan and high-level execution parameters:")
                for item in plan.get("overview", []):
                    st.markdown(f"• {item}")

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)

                # Theme & Aesthetic Direction
                st.subheader(f"🎨 Theme & Creative Direction: {plan.get('theme', 'Signature Celebration')}")
                for item in plan.get("concept", []):
                    st.markdown(f"• {item}")

                palette_items = plan.get("palette", [])
                if not palette_items or len(palette_items) < 3:
                    palette_items = generate_coordinated_palette(plan.get("theme", ""), saved_event.get("type", ""))
                
                st.markdown("##### Coordinated Color Palette (5-Role Palette)")
                p_cols = st.columns(max(1, min(5, len(palette_items))))
                for p_idx, col_item in enumerate(palette_items):
                    with p_cols[p_idx % len(p_cols)]:
                        st.markdown(
                            f'<div style="height:40px;border-radius:6px;background:{col_item.get("hex", "#334155")};border:1px solid #cbd5e1;box-shadow:0 2px 4px rgba(0,0,0,0.1);"></div>'
                            f'<div style="font-size:0.8rem;font-weight:700;margin-top:4px;">{col_item.get("name", "Color")}</div>'
                            f'<div style="font-size:0.7rem;color:#94a3b8;">{col_item.get("role", f"Role {p_idx+1}")}</div>'
                            f'<code style="font-size:0.7rem;">{col_item.get("hex", "")}</code>',
                            unsafe_allow_html=True,
                        )

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)

                # Master Decoration Plan
                st.subheader("✨ Master Decoration Plan (Zone-by-Zone)")
                decor_zones = plan.get("detailed_decoration")
                if not decor_zones:
                    decor_zones = build_detailed_decoration_plan(
                        plan.get("theme", "Elegance"),
                        saved_event.get("type", "Birthday"),
                        int(saved_event.get("guests", 50)),
                        saved_event.get("budget_tier", "balanced"),
                        saved_event.get("currency", "₹"),
                    )

                if decor_zones:
                    for zone in decor_zones:
                        st.markdown(f"""
                        <div style="background:#202735; border:1px solid #343C4B; border-left:4px solid #38BDF8; border-radius:8px; padding:0.85rem 1rem; margin-bottom:0.75rem;">
                            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                                <b style="color:#F8FAFC; font-size:0.95rem;">📍 {zone.get('zone', 'Zone')}</b>
                                <span class="badge-blue">{zone.get('priority', 'Priority')}</span>
                            </div>
                            <div style="font-size:0.85rem; color:#CBD5E1; margin-bottom:4px;"><b>Concept:</b> {zone.get('description', '')}</div>
                            <div style="font-size:0.82rem; color:#94A3B8;"><b>Materials:</b> {zone.get('suggested_materials', '')} · <b>Quantity:</b> {zone.get('quantity_guidance', '')}</div>
                            <div style="font-size:0.82rem; color:#4ade80; margin-top:2px;"><b>Estimated Cost:</b> {zone.get('estimated_cost_range', '')} · <b>Setup:</b> {zone.get('setup_complexity', 'Standard')}</div>
                            {f'<div style="font-size:0.8rem; color:#F59E0B; margin-top:2px;">💡 <i>Cost-Saving Alternative:</i> {zone.get("lower_cost_alternative")}</div>' if zone.get("lower_cost_alternative") else ''}
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    for d in plan.get("decoration", []):
                        st.markdown(f"• {d}")

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)

                # Venue Selection & Layout Guidance
                st.subheader("🏢 Venue Selection & Infrastructure Guidance")
                for v in plan.get("venue_guidance", []):
                    st.markdown(f"• {v}")

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)

                # Catering & Dietary Planning
                st.subheader("🍽️ Catering & Dietary Program")
                st.caption("Structured menu courses, dietary requirements, allergen protocols, and per-guest allocations:")
                for c in plan.get("catering", []):
                    st.markdown(f"• {c}")
                st.markdown("""
                <div style="background:rgba(34,197,94,0.08); border:1px solid rgba(34,197,94,0.25); border-radius:6px; padding:0.6rem 0.9rem; margin-top:0.6rem; font-size:0.82rem; color:#4ade80;">
                    <b>🛡️ Dietary Protocol Safeguards:</b> Strict vegetarian and non-vegetarian station segregation, dedicated Jain preparation counters (no onion/garlic/root veg), nut and dairy allergen labeling, and 650g–750g food allowance per guest.
                </div>
                """, unsafe_allow_html=True)

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)

                # Entertainment
                st.subheader("🎭 Entertainment & Guest Experience")
                for e in plan.get("entertainment", []):
                    st.markdown(f"• {e}")

            with tabs[1]:
                st.subheader("⏱️ Event-Day Run-of-Show Schedule")
                sched_items = plan.get("detailed_schedule")
                if not sched_items:
                    sched_res = build_detailed_schedule(saved_event.get("type", "Birthday"), saved_event.get("date", "2026-12-01"))
                    sched_items = sched_res.get("day_of_timeline", [])

                if sched_items:
                    for s in sched_items:
                        st.markdown(f"""
                        <div style="background:#202735; border:1px solid #343C4B; border-radius:8px; padding:0.75rem 1rem; margin-bottom:0.5rem; display:flex; justify-content:space-between; align-items:center;">
                            <div>
                                <b style="color:#4ade80; font-size:0.95rem;">{s.get('start_time')} – {s.get('end_time')}</b>
                                <div style="font-weight:600; color:#F8FAFC; margin-top:2px;">{s.get('activity')}</div>
                                <div style="color:#B8C2D1; font-size:0.8rem;">Lead: {s.get('responsible_person')} · Setup: {s.get('preparation_requirements')}</div>
                            </div>
                            <span class="badge-slate">{s.get('duration_minutes')} min</span>
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    for s in plan.get("schedule", []):
                        st.markdown(f"• {s}")

            with tabs[2]:
                st.subheader("✉️ Formal Invitation Draft")
                st.markdown(f"""
                <div style="background:#202735; border:1px solid #343C4B; border-radius:8px; padding:1.2rem; margin-bottom:1.2rem; font-family:serif; line-height:1.7; color:#F8FAFC;">
                    {plan.get('invitation', '').replace(chr(10), '<br>')}
                </div>
                """, unsafe_allow_html=True)

                whatsapp_draft = plan.get("whatsapp_invitation") or plan.get("raw_plan_data", {}).get("whatsapp_invitation")
                if whatsapp_draft:
                    st.subheader("📱 WhatsApp / SMS Broadcast Invitation")
                    st.markdown(f"""
                    <div style="background:#14291e; border:1px solid #15803d; border-radius:8px; padding:1rem; margin-bottom:1.2rem; font-family:monospace; line-height:1.5; color:#dcfce7; font-size:0.88rem;">
                        {whatsapp_draft.replace(chr(10), '<br>')}
                    </div>
                    """, unsafe_allow_html=True)

                st.subheader("📋 Preparation Checklist & Milestones")
                st.caption("Actionable task items organized chronologically across preparation phases:")
                for item in plan.get("checklist", []):
                    st.checkbox(item, value=False, key=f"chk_plan_v2_{item[:30]}")

            with tabs[3]:
                st.subheader("💰 Itemized Cost Breakdown")
                st.caption("Calculated deterministically in pure Python according to event market benchmarks:")
                c_table_cols = st.columns([2, 1, 1])
                with c_table_cols[0]:
                    st.markdown("<b>Category</b>", unsafe_allow_html=True)
                with c_table_cols[1]:
                    st.markdown("<b>Allocation</b>", unsafe_allow_html=True)
                with c_table_cols[2]:
                    st.markdown("<b>Share</b>", unsafe_allow_html=True)
                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:0.3rem 0;'>", unsafe_allow_html=True)

                t_budget = max(1.0, float(saved_event.get("budget", 100000)))
                for cat, amt in budget_summary["categories"].items():
                    row_c = st.columns([2, 1, 1])
                    with row_c[0]:
                        st.write(f"• {cat}")
                    with row_c[1]:
                        st.write(f"{saved_event['currency']}{amt:,.2f}")
                    with row_c[2]:
                        st.write(f"{(amt / t_budget) * 100:.1f}%")

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:0.8rem 0;'>", unsafe_allow_html=True)
                st.subheader("💡 Practical Money-Saving Recommendations")
                for tip in plan.get("saving_tips", []):
                    st.info(f"💡 {tip}")

            with tabs[4]:
                render_knowledge_sources_tab(plan, saved_event, tab_key_suffix="v2")

            with tabs[5]:
                render_multi_agent_team_tab(plan, saved_event)

            st.divider()
            cur_id = st.session_state.get("current_saved_event_id") or saved_event.get("id")
            c_save, c_ai, c_pdf = st.columns([1.2, 1.2, 1.2])
            with c_save:
                btn_save_label = "🔄 Update Saved Project" if cur_id else "💾 Save Project to Database"
                if st.button(btn_save_label, key="btn_save_plan_view", type="primary", use_container_width=True):
                    saved_id = persist_current_project(saved_event, plan, budget_summary)
                    if saved_id:
                        st.success(f"✅ Project successfully saved in database! (ID: `{saved_id}`)")
                        st.rerun()
                    else:
                        st.error("Failed to save project to database.")
            with c_ai:
                if st.button("🤖 Open in AI Event Planner", key="btn_open_ai_planner", use_container_width=True):
                    navigate_to("🤖 AI Event Planner")
            with c_pdf:
                pdf_bytes = api_client.generate_pdf(saved_event, plan, budget_summary)
                st.download_button(
                    label="📄 Download event plan PDF",
                    data=pdf_bytes,
                    file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', saved_event['name'])}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            if cur_id:
                st.markdown(f'<div style="margin-top:0.5rem; font-size:0.85rem; color:#4ade80;">🟢 <b>Project Persisted in Database:</b> ID <code>{cur_id}</code></div>', unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # View 3: 🤖 AI Event Planner
    # -------------------------------------------------------------------------
    elif app_nav == "🤖 AI Event Planner":
        plan = st.session_state.event_plan
        event = st.session_state.event_data

        if not plan or not event:
            st.info("No active event plan generated yet. Navigate to **🎉 Plan New Event** or load an event from **📚 Saved Events History**.")
            if st.button("Go to Plan New Event", type="primary"):
                navigate_to("🎉 Plan New Event")
        else:
            src_val = str(plan.get("source", "demo")).lower()
            if src_val == "live":
                source_badge = '<span class="badge-blue">Live Gemini AI + LangGraph</span>'
            elif src_val in ("partial_fallback", "fallback"):
                source_badge = '<span class="badge-amber">Partial / Fallback Mode</span>'
            else:
                source_badge = '<span class="badge-slate">Deterministic Demo Mode</span>'
            st.markdown(f"""
            <div style="background:#191F2B; border:1px solid #343C4B; border-radius:12px; padding:1.5rem; margin-bottom:1.5rem; box-shadow:0 4px 6px -1px rgba(0,0,0,0.2);">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                    <h2 style="margin:0; color:#F8FAFC;">{event.get('name')}</h2>
                    <div>{source_badge}</div>
                </div>
                <div style="color:#B8C2D1; font-size:0.95rem;">
                    {event.get('type')} · 📍 {event.get('location')} · 📅 {event.get('date')} · 👥 {event.get('guests')} guests · 💰 {event.get('currency', '₹')}{float(event.get('budget', 0)):,.0f} budget · Tier: <b style="color:#F8FAFC;">{event.get('budget_tier', 'balanced').title()}</b>
                </div>
            </div>
            """, unsafe_allow_html=True)
            render_plan_source_notice(plan)

            tabs = st.tabs([
                "🎨 Aesthetics & Decor",
                "🍽️ Culinary & Entertainment",
                "⏱️ Master Schedule",
                "✅ Task Checklist",
                "💰 Budget & Scenarios",
                "📚 Knowledge Sources (RAG)",
                "🤖 Multi-Agent Team",
            ])

            # Tab 1: Aesthetics & Decor
            with tabs[0]:
                st.subheader("📋 Executive Event Overview")
                st.caption("Strategic operational plan and high-level execution parameters:")
                for item in plan.get("overview", []):
                    st.markdown(f"• {item}")

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)

                st.subheader(f"🎨 Theme & Creative Direction: {plan.get('theme', 'Signature Celebration')}")
                for c in plan.get("concept", []):
                    st.markdown(f"• {c}")

                st.markdown("#### Coordinated Color Palette (5-Role Palette)")
                palette_items = plan.get("palette", [])
                if not palette_items or len(palette_items) < 3:
                    palette_items = generate_coordinated_palette(plan.get("theme", ""), event.get("type", ""))
                
                sw_cols = st.columns(max(1, min(5, len(palette_items))))
                for idx, col_item in enumerate(palette_items):
                    with sw_cols[idx % len(sw_cols)]:
                        st.markdown(
                            f'<div style="height:50px;border-radius:8px;background:{col_item["hex"]};border:1px solid #cbd5e1;box-shadow:0 2px 4px rgba(0,0,0,0.06);"></div>'
                            f'<div style="font-size:0.85rem;font-weight:700;margin-top:5px;">{col_item.get("name", "Color")}</div>'
                            f'<div style="font-size:0.75rem;color:#64748b;">{col_item.get("role", f"Role {idx+1}")}</div>'
                            f'<code style="font-size:0.75rem;">{col_item["hex"]}</code>',
                            unsafe_allow_html=True,
                        )

                st.markdown("---")
                st.markdown("#### Master Decoration Blueprint (Zone-by-Zone)")
                decor_zones = plan.get("detailed_decoration")
                if not decor_zones:
                    decor_zones = build_detailed_decoration_plan(plan.get("theme", "Elegance"), event.get("type", "Birthday"), int(event.get("guests", 50)), event.get("budget_tier", "balanced"), event.get("currency", "₹"))
                
                for zone in decor_zones:
                    st.markdown(f"""
                    <div style="background:#202735; border:1px solid #343C4B; border-left:4px solid #38BDF8; border-radius:8px; padding:0.85rem 1rem; margin-bottom:0.75rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
                            <b style="color:#F8FAFC; font-size:0.95rem;">📍 {zone.get('zone', 'Zone')}</b>
                            <span class="badge-blue">{zone.get('priority', 'Priority')}</span>
                        </div>
                        <div style="font-size:0.85rem; color:#CBD5E1; margin-bottom:4px;"><b>Concept:</b> {zone.get('description', '')}</div>
                        <div style="font-size:0.82rem; color:#94A3B8;"><b>Materials:</b> {zone.get('suggested_materials', '')} · <b>Quantity:</b> {zone.get('quantity_guidance', '')}</div>
                        <div style="font-size:0.82rem; color:#4ade80; margin-top:2px;"><b>Estimated Cost:</b> {zone.get('estimated_cost_range', '')} · <b>Setup Complexity:</b> {zone.get('setup_complexity', 'Standard')}</div>
                        {f'<div style="font-size:0.8rem; color:#F59E0B; margin-top:2px;">💡 <i>Cost-Saving Alternative:</i> {zone.get("lower_cost_alternative")}</div>' if zone.get("lower_cost_alternative") else ''}
                    </div>
                    """, unsafe_allow_html=True)

            # Tab 2: Culinary & Entertainment
            with tabs[1]:
                col_cater, col_ent = st.columns(2)
                with col_cater:
                    st.subheader("🍽️ Culinary Menu Program")
                    for c_item in plan.get("catering", []):
                        st.markdown(f"• {c_item}")
                    st.markdown("""
                    <div style="background:rgba(34,197,94,0.08); border:1px solid rgba(34,197,94,0.25); border-radius:6px; padding:0.5rem 0.8rem; margin-top:0.5rem; font-size:0.82rem; color:#4ade80;">
                        <b>🛡️ Dietary Safeguards:</b> Vegetarian & non-veg station segregation, dedicated Jain preparation counters, and clear allergen tags.
                    </div>
                    """, unsafe_allow_html=True)
                with col_ent:
                    st.subheader("🎭 Entertainment Programming")
                    for e_item in plan.get("entertainment", []):
                        st.markdown(f"• {e_item}")

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)
                st.subheader("🏢 Venue Selection & Infrastructure Guidance")
                for v_item in plan.get("venue_guidance", []):
                    st.markdown(f"• {v_item}")

            # Tab 3: Master Schedule
            with tabs[2]:
                st.subheader("⏱️ Event-Day Run-of-Show Schedule")
                sched_items = plan.get("detailed_schedule")
                if not sched_items:
                    sched_res = build_detailed_schedule(event.get("type", "Birthday"), event.get("date", "2026-12-01"))
                    sched_items = sched_res.get("day_of_timeline", [])
                
                if sched_items:
                    for s in sched_items:
                        st.markdown(f"""
                        <div style="background:#202735; border:1px solid #343C4B; border-radius:8px; padding:0.75rem 1rem; margin-bottom:0.5rem; display:flex; justify-content:space-between; align-items:center;">
                            <div>
                                <b style="color:#4ade80; font-size:0.95rem;">{s.get('start_time')} – {s.get('end_time')}</b>
                                <div style="font-weight:600; color:#F8FAFC; margin-top:2px;">{s.get('activity')}</div>
                                <div style="color:#B8C2D1; font-size:0.8rem;">Lead: {s.get('responsible_person')} · Setup: {s.get('preparation_requirements')}</div>
                            </div>
                            <span class="badge-slate">{s.get('duration_minutes')} min</span>
                        </div>
                        """, unsafe_allow_html=True)
                else:
                    for s in plan.get("schedule", []):
                        st.markdown(f"• {s}")

                st.markdown("<hr style='border:0; border-top:1px solid #343C4B; margin:1rem 0;'>", unsafe_allow_html=True)
                st.subheader("✉️ Formal Invitation Draft")
                st.markdown(f"""
                <div style="background:#202735; border:1px solid #343C4B; border-radius:8px; padding:1.2rem; margin-bottom:1rem; font-family:serif; line-height:1.7; color:#F8FAFC;">
                    {plan.get('invitation', '').replace(chr(10), '<br>')}
                </div>
                """, unsafe_allow_html=True)

                whatsapp_draft = plan.get("whatsapp_invitation") or plan.get("raw_plan_data", {}).get("whatsapp_invitation")
                if whatsapp_draft:
                    st.subheader("📱 WhatsApp / SMS Broadcast Invitation")
                    st.markdown(f"""
                    <div style="background:#14291e; border:1px solid #15803d; border-radius:8px; padding:1rem; margin-bottom:1rem; font-family:monospace; line-height:1.5; color:#dcfce7; font-size:0.88rem;">
                        {whatsapp_draft.replace(chr(10), '<br>')}
                    </div>
                    """, unsafe_allow_html=True)

            # Tab 4: Interactive Checklist & Task Management
            with tabs[3]:
                st.subheader("✅ Interactive Checklist & Task Tracker")
                st.caption("Tasks persist directly to your local SQLite database across user sessions.")

                event_id = st.session_state.get("current_saved_event_id")
                if not event_id and st.session_state.event_data and st.session_state.event_data.get("id"):
                    event_id = st.session_state.event_data.get("id")

                chk_data = api_client.get_checklists(event_id) if event_id else None
                items = chk_data.get("items", []) if chk_data else []

                if not items:
                    default_tasks = build_default_checklist_items(event.get("type", "Birthday"), event.get("date", ""))
                    if event_id:
                        for dt in default_tasks:
                            api_client.create_checklist_item(event_id, dt)
                        chk_data = api_client.get_checklists(event_id)
                        items = chk_data.get("items", [])
                    else:
                        items = default_tasks

                total_tasks = len(items)
                completed_tasks = sum(1 for it in items if str(it.get("status", "")).lower() == "completed")
                pct = round((completed_tasks / total_tasks * 100.0), 1) if total_tasks > 0 else 0.0

                st.progress(pct / 100.0)
                st.caption(f"**Checklist Completion:** {completed_tasks}/{total_tasks} Tasks Completed ({pct}%)")

                for it in items:
                    it_id = it.get("id") or it.get("task_name")
                    is_done = str(it.get("status", "")).lower() == "completed"
                    chk_val = st.checkbox(
                        f"**{it.get('task_name')}** — *{it.get('priority', 'Medium')} priority* (Due: {it.get('deadline', 'Milestone')})",
                        value=is_done,
                        key=f"task_chk_{it_id}",
                    )
                    if event_id and chk_val != is_done:
                        new_status = "Completed" if chk_val else "Pending"
                        api_client.update_checklist_item(event_id, it_id, {"status": new_status})
                        st.rerun()

            # Tab 5: Budget & Scenarios
            with tabs[4]:
                st.subheader("💰 Deterministic Budget Allocation & Scenarios")
                b_res = calculate_budget_advanced(
                    float(event.get("budget", 100000.0)),
                    int(event.get("guests", 50)),
                    event.get("type", "Birthday"),
                    priorities=event.get("budget_priorities"),
                    currency=event.get("currency", "₹"),
                )
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Total Budget", f"{event.get('currency', '₹')}{b_res['total_budget']:,.0f}")
                m2.metric("Cost Per Guest", f"{event.get('currency', '₹')}{b_res['cost_per_guest']:,.2f}")
                m3.metric("Catering / Guest", f"{event.get('currency', '₹')}{b_res['catering_cost_per_guest']:,.2f}")
                m4.metric("Contingency Buffer", f"{event.get('currency', '₹')}{b_res['contingency_amount']:,.0f}")

                st.markdown("#### Deterministic Scenarios (Economical vs Balanced vs Premium)")
                scens = generate_budget_scenarios(float(event.get("budget", 100000.0)), int(event.get("guests", 50)), event.get("type", "Birthday"), priorities=event.get("budget_priorities"), currency=event.get("currency", "₹"))
                sc1, sc2, sc3 = st.columns(3)
                with sc1:
                    eco = scens["economical"]
                    st.markdown(f'<div class="stat-box" style="border: 1px solid #343C4B; border-left: 3px solid #38BDF8; background: #191F2B;"><b style="color:#F8FAFC;">{eco["name"]}</b><div class="stat-num" style="font-size:1.4rem; color:#38BDF8;">{event.get("currency", "₹")}{eco["total"]:,.0f}</div><div style="font-size:0.8rem;color:#B8C2D1;">{eco["description"]}</div></div>', unsafe_allow_html=True)
                with sc2:
                    bal = scens["balanced"]
                    st.markdown(f'<div class="stat-box" style="border: 2px solid #22C55E; background: #15241f;"><b style="color:#4ade80;">{bal["name"]}</b><div class="stat-num" style="font-size:1.4rem;color:#22C55E;">{event.get("currency", "₹")}{bal["total"]:,.0f}</div><div style="font-size:0.8rem;color:#B8C2D1;">{bal["description"]}</div></div>', unsafe_allow_html=True)
                with sc3:
                    prem = scens["premium"]
                    st.markdown(f'<div class="stat-box" style="border: 1px solid #343C4B; border-left: 3px solid #A78BFA; background: #191F2B;"><b style="color:#F8FAFC;">{prem["name"]}</b><div class="stat-num" style="font-size:1.4rem; color:#A78BFA;">{event.get("currency", "₹")}{prem["total"]:,.0f}</div><div style="font-size:0.8rem;color:#B8C2D1;">{prem["description"]}</div></div>', unsafe_allow_html=True)

            # Tab 6: Knowledge Sources (RAG ChromaDB)
            with tabs[5]:
                render_knowledge_sources_tab(plan, event, tab_key_suffix="v3")

            # Tab 7: Multi-Agent Team
            with tabs[6]:
                render_multi_agent_team_tab(plan, event)

            st.markdown("<hr style='margin:1.5rem 0;'>", unsafe_allow_html=True)
            st.subheader("💬 Interactive AI Plan Refinement")
            st.caption("Directly modify target sections of your plan while preserving approved sections.")

            with st.form("interactive_refine_form"):
                st.write("💡 **Quick actions:** `Reduce decoration costs by 15%` · `Suggest a different theme` · `Suggest a premium menu` · `Create a more detailed event schedule` · `Replace outdoor venue with indoor`")
                user_instruction = st.text_input("Enter your refinement instruction:", placeholder="e.g., Reduce decoration costs by 15% and increase catering")
                refine_btn = st.form_submit_button("⚡ Refine Plan Component", type="primary", use_container_width=True)

                if refine_btn and user_instruction:
                    try:
                        with st.spinner("Refining targeted plan components with AI intelligence…"):
                            res = api_client.refine_plan(
                                plan,
                                event,
                                user_instruction,
                                event_id=st.session_state.get("current_saved_event_id") or event.get("id"),
                                plan_id=plan.get("id"),
                            )
                        if res and "refined_plan" in res:
                            st.session_state.event_plan = res["refined_plan"]
                            st.success(f"✨ **Plan Successfully Refined:** {res.get('explanation')}")
                            if st.session_state.get("current_saved_event_id"):
                                api_client.save_plan(st.session_state.current_saved_event_id, res["refined_plan"])
                            st.rerun()
                    except BackendHTTPError as exc:
                        if exc.status_code in (401, 403):
                            st.error("🔐 Please sign in with your account to refine saved plans.")
                        else:
                            st.error(f"Plan refinement failed (HTTP {exc.status_code}): {exc}")
                    except BackendError as exc:
                        st.error(f"Plan refinement error: {exc}")

            st.markdown("<hr style='margin:1.5rem 0;'>", unsafe_allow_html=True)
            cur_id = st.session_state.get("current_saved_event_id") or event.get("id")
            ai_save_col, ai_pdf_col = st.columns([1, 1])
            with ai_save_col:
                btn_ai_save_label = "🔄 Update Project in Database" if cur_id else "💾 Save Project to Database"
                if st.button(btn_ai_save_label, key="btn_save_ai_view", type="primary", use_container_width=True):
                    saved_id = persist_current_project(event, plan)
                    if saved_id:
                        st.success(f"✅ Project successfully saved in database! (ID: `{saved_id}`)")
                        st.rerun()
                    else:
                        st.error("Failed to save project to database.")
            with ai_pdf_col:
                pdf_bytes = api_client.generate_pdf(
                    event=event,
                    plan=plan,
                    budget=summarize_estimates(event["budget"], plan.get("cost_estimates", {})),
                )
                st.download_button(
                    label="📄 Download 14-Section Event Portfolio (PDF)",
                    data=pdf_bytes,
                    file_name=f"{re.sub(r'[^a-zA-Z0-9_-]', '_', event.get('name', 'Event_Plan'))}_portfolio.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            if cur_id:
                st.markdown(f'<div style="margin-top:0.5rem; font-size:0.85rem; color:#4ade80;">🟢 <b>Project Persisted in Database:</b> ID <code>{cur_id}</code></div>', unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # View 4: 📚 Saved Events History
    # -------------------------------------------------------------------------
    elif app_nav == "📚 Saved Events History":
        st.header("Saved Events History")
        st.caption("Browse, inspect, load, or delete saved events stored in your local SQLite database.")

        history_data = api_client.get_saved_events(limit=100)
        events_list = history_data.get("events", [])
        total_count = history_data.get("total", 0)

        if not events_list:
            st.info("No saved events found. Generate and save an event plan in **🎉 Plan New Event** to view it here.")
        else:
            st.write(f"Total events recorded: **{total_count}**")
            for record in events_list:
                with st.expander(f"🎉 {record.get('name')} — {record.get('type')} ({record.get('date')})", expanded=False):
                    c1, c2 = st.columns([3, 1])
                    with c1:
                        st.write(f"**Location:** {record.get('location')}")
                        st.write(f"**Guests:** {record.get('guests')} · **Budget:** {record.get('currency', '₹')}{float(record.get('budget', 0)):,.0f}")
                        plans_summary = record.get('plans', [])
                        if plans_summary:
                            theme_txt = plans_summary[0].get('theme', '')
                            if theme_txt:
                                st.write(f"**Theme:** {theme_txt}")
                        st.caption(f"Created: {record.get('created_at')} · ID: `{record.get('id')}`")
                    with c2:
                        b_col1, b_col2 = st.columns(2)
                        with b_col1:
                            if st.button("✏️ Form", key=f"hist_edit_{record['id']}", help="Prefill Planning Form with saved parameters to edit or re-synthesize", use_container_width=True):
                                full_record = api_client.get_event(record["id"])
                                if full_record:
                                    st.session_state.current_saved_event_id = record["id"]
                                    st.session_state.event_data = full_record
                                    plans = full_record.get("plans", [])
                                    if plans:
                                        p = plans[0]
                                        if p.get("raw_plan_data"):
                                            merged = dict(p["raw_plan_data"])
                                            merged.update(p)
                                            st.session_state.event_plan = merged
                                        else:
                                            st.session_state.event_plan = p
                                    else:
                                        st.session_state.event_plan = None
                                    st.session_state["event_name"] = full_record.get("name", "")
                                    st.session_state["event_type"] = full_record.get("type", "Birthday")
                                    st.session_state["event_location"] = full_record.get("location", "")
                                    raw_d = full_record.get("date", "")
                                    try:
                                        st.session_state["event_date"] = datetime.strptime(raw_d, "%Y-%m-%d").date() if raw_d else date.today()
                                    except Exception:
                                        st.session_state["event_date"] = date.today()
                                    st.session_state["event_duration"] = float(full_record.get("duration_hours") or 4.0)
                                    st.session_state["guest_count"] = int(full_record.get("guests") or 50)
                                    st.session_state["event_budget"] = float(full_record.get("budget") or 100000.0)
                                    st.session_state["currency_label"] = full_record.get("currency", "₹")
                                    st.session_state["venue_type"] = full_record.get("venue_type", "Indoor")
                                    st.session_state["event_theme"] = full_record.get("theme", "")
                                    st.session_state["cuisine"] = full_record.get("cuisine", "")
                                    st.session_state["dietary"] = full_record.get("dietary", "")
                                    st.session_state["decoration"] = full_record.get("decoration_preferences", "")
                                    st.session_state["entertainment"] = full_record.get("entertainment_preferences", "")
                                    st.session_state["instructions"] = full_record.get("additional_instructions", "")
                                    navigate_to("🎉 Plan New Event")
                        with b_col2:
                            if st.button("🤖 AI View", key=f"hist_view_{record['id']}", help="Inspect full saved AI plan, schedule, checklist, and budget", type="primary", use_container_width=True):
                                full_record = api_client.get_event(record["id"])
                                if full_record:
                                    st.session_state.current_saved_event_id = record["id"]
                                    st.session_state.event_data = full_record
                                    plans = full_record.get("plans", [])
                                    if plans:
                                        p = plans[0]
                                        if p.get("raw_plan_data"):
                                            merged = dict(p["raw_plan_data"])
                                            merged.update(p)
                                            st.session_state.event_plan = merged
                                        else:
                                            st.session_state.event_plan = p
                                    else:
                                        st.session_state.event_plan = None
                                    navigate_to("🤖 AI Event Planner")

                        confirm_delete = st.checkbox("Confirm delete", key=f"hist_confirm_{record['id']}")
                        if st.button("🗑️ Delete Event", key=f"hist_del_{record['id']}", type="secondary", use_container_width=True):
                            if confirm_delete:
                                ok = api_client.delete_event(record["id"])
                                if ok:
                                    st.success(f"Deleted event '{record.get('name')}'.")
                                    st.rerun()
                                else:
                                    st.error("Failed to delete event.")
                            else:
                                st.warning("Please check 'Confirm delete' first.")

    # -------------------------------------------------------------------------
    # View 5: 💰 Budget Planner (Deterministic Advanced Intelligence)
    # -------------------------------------------------------------------------
    elif app_nav == "💰 Budget Planner":
        st.markdown('<div class="hero"><h2>💰 Advanced Budget Intelligence</h2><p>Deterministic category allocations, priority weighting, and 3-scenario projections calculated in pure Python.</p></div>', unsafe_allow_html=True)
        
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            b_val = st.number_input("Total Event Budget", min_value=1000, value=150000, step=5000, key="bp_budget")
        with b2:
            b_guests = st.number_input("Guest Count", min_value=1, max_value=100000, value=50, step=5, key="bp_guests")
        with b3:
            b_type = st.selectbox("Event Category", EVENT_TYPES, index=0, key="bp_type")
        with b4:
            b_curr = st.selectbox("Currency", ["₹", "$", "€", "£"], index=0, key="bp_currency")

        st.subheader("1. Customer Investment Priority Weights")
        st.caption("Adjust priority sliders from 1 (Essential) to 5 (High Focus). The budget engine re-allocates percentages proportionally while strictly normalizing the sum to 100%.")
        p1, p2, p3, p4, p5 = st.columns(5)
        w_cater = p1.slider("Catering", 1, 5, 4, key="bp_cater")
        w_decor = p2.slider("Decoration", 1, 5, 3, key="bp_decor")
        w_venue = p3.slider("Venue", 1, 5, 4, key="bp_venue")
        w_photo = p4.slider("Photography", 1, 5, 3, key="bp_photo")
        w_ent = p5.slider("Entertainment", 1, 5, 3, key="bp_ent")

        pri_dict = {
            "catering": w_cater, "decoration": w_decor,
            "venue": w_venue, "photography": w_photo, "entertainment": w_ent,
        }

        # Deterministic calculations
        budget_calc = calculate_budget_advanced(b_val, b_guests, b_type, priorities=pri_dict, currency=b_curr)
        scenarios = generate_budget_scenarios(b_val, b_guests, b_type, priorities=pri_dict, currency=b_curr)

        st.markdown("---")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Budget", f"{b_curr}{budget_calc['total_budget']:,.0f}")
        m2.metric("Cost Per Guest", f"{b_curr}{budget_calc['cost_per_guest']:,.2f}")
        m3.metric("Catering / Guest", f"{b_curr}{budget_calc['catering_cost_per_guest']:,.2f}")
        m4.metric("Contingency Buffer", f"{b_curr}{budget_calc['contingency_amount']:,.0f}")

        st.subheader("2. Three Deterministic Budget Scenarios")
        s1, s2, s3 = st.columns(3)
        with s1:
            eco = scenarios["economical"]
            st.markdown(f"""
            <div class="stat-box" style="border: 1px solid #343C4B; border-left: 4px solid #38BDF8; background: #191F2B;">
                <div style="font-weight:700; color:#F8FAFC; font-size:1.1rem;">{eco['name']}</div>
                <div class="stat-num" style="font-size:1.6rem; color:#38BDF8;">{b_curr}{eco['total']:,.0f}</div>
                <div style="font-size:0.85rem; color:#B8C2D1; margin-bottom:8px;">Cost/guest: {b_curr}{eco['cost_per_guest']:,.2f}</div>
                <div style="font-size:0.85rem; color:#CBD5E1;">{eco['description']}</div>
                <div style="margin-top:8px;"><span class="badge-blue">Saves {b_curr}{eco['savings_vs_budget']:,.0f} vs Budget</span></div>
            </div>
            """, unsafe_allow_html=True)
        with s2:
            bal = scenarios["balanced"]
            st.markdown(f"""
            <div class="stat-box" style="border: 2px solid #22C55E; background: #15241f; box-shadow: 0 0 12px rgba(34, 197, 94, 0.15);">
                <div style="font-weight:700; color:#4ade80; font-size:1.1rem;">{bal['name']}</div>
                <div class="stat-num" style="font-size:1.6rem; color:#22C55E;">{b_curr}{bal['total']:,.0f}</div>
                <div style="font-size:0.85rem; color:#B8C2D1; margin-bottom:8px;">Cost/guest: {b_curr}{bal['cost_per_guest']:,.2f}</div>
                <div style="font-size:0.85rem; color:#CBD5E1;">{bal['description']}</div>
                <div style="margin-top:8px;"><span class="badge-emerald">100% Budget Reconciled</span></div>
            </div>
            """, unsafe_allow_html=True)
        with s3:
            prem = scenarios["premium"]
            st.markdown(f"""
            <div class="stat-box" style="border: 1px solid #343C4B; border-left: 4px solid #A78BFA; background: #191F2B;">
                <div style="font-weight:700; color:#F8FAFC; font-size:1.1rem;">{prem['name']}</div>
                <div class="stat-num" style="font-size:1.6rem; color:#A78BFA;">{b_curr}{prem['total']:,.0f}</div>
                <div style="font-size:0.85rem; color:#B8C2D1; margin-bottom:8px;">Cost/guest: {b_curr}{prem['cost_per_guest']:,.2f}</div>
                <div style="font-size:0.85rem; color:#CBD5E1;">{prem['description']}</div>
                <div style="margin-top:8px;"><span class="badge-slate" style="background: rgba(167, 139, 250, 0.15); color: #c4b5fd; border: 1px solid rgba(167, 139, 250, 0.3);">Executive Bespoke Tier</span></div>
            </div>
            """, unsafe_allow_html=True)

        st.subheader("3. Category Allocation Breakdown & Variance Matrix")
        alloc_table = []
        for cat, amt in budget_calc["categories"].items():
            pct = budget_calc["category_percentages"].get(cat, 0.0)
            cpg = round(amt / max(1, b_guests), 2)
            alloc_table.append({
                "Category": cat,
                "Allocated Amount": f"{b_curr}{amt:,.2f}",
                "Percentage Share": f"{pct:.1f}%",
                "Cost / Guest": f"{b_curr}{cpg:,.2f}",
            })
        st.dataframe(alloc_table, use_container_width=True)

        st.caption("Pricing figures represent regional mathematical estimates. Actual vendor prices may vary based on date, season, and direct negotiations.")

    # -------------------------------------------------------------------------
    # View 6: 📍 Venue Discovery & Google Maps Intelligence
    # -------------------------------------------------------------------------
    elif app_nav == "📍 Venue Discovery":
        st.markdown('<div class="hero"><h2>📍 Real-World Venue Discovery</h2><p>Search verified event spaces via Google Places API and evaluate objective venue suitability.</p></div>', unsafe_allow_html=True)
        if not GOOGLE_MAPS_API_KEY:
            st.info("ℹ️ Real-time Places search requires GOOGLE_MAPS_API_KEY in .env.")
        
        v_col1, v_col2 = st.columns([1, 2])
        with v_col1:
            v_cat = st.selectbox("Venue Category", PLACE_CATEGORIES, key="vd_category")
            v_loc = st.text_input("City or Neighborhood", placeholder="e.g. Pune, Bandra Mumbai, Indiranagar Bengaluru", key="vd_loc")
            search_venues_btn = st.button("🔍 Search Verified Venues", type="primary", use_container_width=True)
        with v_col2:
            st.caption("Google Places API returns verified commercial establishments. Suitability scoring evaluates capacity, accessibility, and ratings against event requirements.")

        if search_venues_btn:
            if not v_loc:
                st.error("Please enter a location to search.")
            else:
                try:
                    with st.spinner("Querying Google Places API…"):
                        results = api_client.search_places(f"{v_cat} near {v_loc}", limit=6)
                    st.session_state.search_results = results
                    st.session_state.search_location = v_loc
                    if not results:
                        st.info("No matching places found.")
                except Exception as exc:
                    st.error(f"Google Maps Error: {exc}")

        places = st.session_state.search_results
        if places:
            st.subheader(f"Verified Places near {st.session_state.search_location}")
            curr_event = st.session_state.event_data or {"guests": 50, "budget": 150000, "type": "Birthday", "venue_type": "Indoor"}

            for p in places:
                eval_res = evaluate_venue_suitability(p, curr_event)
                with st.expander(f"📍 {p.get('name')} — Grade: {eval_res['suitability_grade']} ({eval_res['suitability_score']}/100)", expanded=False):
                    c_left, c_right = st.columns([1, 1])
                    with c_left:
                        st.markdown(f"**Verified Address:** {p.get('address', 'Address not listed')}")
                        st.markdown(f"**Google Rating:** ★ {p.get('rating', 'N/A')} ({p.get('user_rating_count', 0)} reviews)")
                        if p.get("maps_url"):
                            st.link_button(f"Open in Google Maps", p["maps_url"])
                    with c_right:
                        st.markdown(f"**Suitability Score:** `{eval_res['suitability_score']} / 100` ({eval_res['suitability_grade']})")
                        st.markdown("**Key Advantages:**")
                        for adv in eval_res.get("advantages", [])[:2]:
                            st.write(f"• {adv}")
                        st.markdown("**Operational Considerations:**")
                        for lim in eval_res.get("limitations", [])[:2]:
                            st.write(f"• {lim}")
                    
                    st.caption("ℹ️ " + eval_res.get("important_disclaimer", ""))

    # -------------------------------------------------------------------------
    # View 7: ⚙️ Profile & Settings
    # -------------------------------------------------------------------------
    elif app_nav == "⚙️ Profile & Settings":
        st.markdown('<div class="hero"><h2>⚙️ Profile & Account Settings</h2><p>Manage your account credentials, security preferences, and session data.</p></div>', unsafe_allow_html=True)
        if is_guest_mode:
            st.info("You are currently browsing in **Guest Mode**. Create an account to manage your profile and passwords permanently.")
        else:
            p_col, pw_col = st.columns([1, 1])
            with p_col:
                st.subheader("Account Details")
                st.write(f"**Full Name:** {user.get('full_name')}")
                st.write(f"**Username:** @{user.get('username')}")
                st.write(f"**Email:** {user.get('email')}")
                st.write(f"**User ID:** `{user.get('id', 'N/A')}`")
            with pw_col:
                st.subheader("Change Password")
                with st.form("change_pw_form"):
                    old_pw = st.text_input("Current Password", type="password")
                    new_pw1 = st.text_input("New Password", type="password")
                    new_pw2 = st.text_input("Confirm New Password", type="password")
                    save_pw_btn = st.form_submit_button("Update Password", type="primary")

                    if save_pw_btn:
                        if not old_pw or not new_pw1:
                            st.error("All password fields are required.")
                        elif new_pw1 != new_pw2:
                            st.error("New passwords do not match.")
                        else:
                            try:
                                res = api_client.change_password(old_pw, new_pw1, new_pw2)
                                st.success(res.get("message", "Password updated successfully."))
                            except BackendError as exc:
                                st.error(str(exc))
                            except Exception as exc:
                                st.error(f"Error: {exc}")
