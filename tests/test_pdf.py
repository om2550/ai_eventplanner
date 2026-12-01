from io import BytesIO
from reportlab.pdfgen.canvas import Canvas
from utils.pdf_generator import create_event_pdf


def test_pdf_generation_returns_pdf_bytes():
    event = {"name":"Demo", "type":"Birthday", "location":"Pune", "date":"2030-01-01", "guests":10, "currency":"₹", "budget":1000}
    plan = {"overview":["A friendly gathering"], "theme":"Garden", "concept":[], "palette":[{"name":"Sage","hex":"#7A9E7E"}], "decoration":[], "venue_guidance":[], "catering":[], "entertainment":[], "schedule":[], "checklist":["Book venue"], "invitation":"Join us!", "saving_tips":[]}
    budget = {"categories":{"Venue":1000}, "estimated_total":1000, "remaining":0}
    pdf = create_event_pdf(event, plan, budget)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 500


def test_pdf_generation_with_missing_optional_fields():
    event = {"name": "Minimal Celebration"}
    plan = {"overview": ["Simple overview"]}
    budget = {"categories": {}, "estimated_total": 0.0, "remaining": 0.0}
    pdf = create_event_pdf(event, plan, budget)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 500
