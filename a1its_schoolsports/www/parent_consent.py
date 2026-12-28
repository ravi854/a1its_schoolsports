import hashlib, hmac, random, time, urllib.parse
import frappe
from frappe.utils import now_datetime

no_cache = 1

def _google_maps_url(q_loc):
    q = (q_loc or "").strip()
    if not q:
        return ""
    return urllib.parse.urlunparse(("https", "google.com", "/maps/search/", "", urllib.parse.urlencode({"api": "1", "query": q}), ""))


def make_token(slip_id):
    key = str(frappe.local.conf.get("encryption_key") or "sport-consent-key").encode()
    return hmac.new(key, (slip_id or "").encode(), hashlib.sha256).hexdigest()[:20]

def sign_math(ts, ans):
    key = str(frappe.local.conf.get("encryption_key") or "sport-consent-key").encode()
    return hmac.new(key, f"{int(ts)}:{int(ans)}".encode(), hashlib.sha256).hexdigest()[:20]

@frappe.whitelist()
def fetch_student_guardian_details(student_id):
    g_name, g_email, g_mobile = "", "", ""
    if not student_id or not frappe.db.exists("DocType", "Student") or not frappe.db.exists("Student", student_id):
        return {"guardian_name": g_name, "guardian_email": g_email, "guardian_mobile": g_mobile}

    st = frappe.get_doc("Student", student_id)
    st_email = (getattr(st, "student_email_id", None) or "").strip()
    st_mobile = (getattr(st, "student_mobile_number", None) or "").strip()

    # Check child table 'guardians' (Student Guardian)
    guardian_rows = getattr(st, "guardians", None) or []
    if not guardian_rows and frappe.db.exists("DocType", "Student Guardian"):
        guardian_rows = frappe.get_all(
            "Student Guardian",
            filters={"parent": student_id, "parenttype": "Student"},
            fields=["guardian", "guardian_name"],
            order_by="idx asc",
        )

    for row in guardian_rows:
        g_id = row.get("guardian") if isinstance(row, dict) else getattr(row, "guardian", None)
        r_name = (row.get("guardian_name") if isinstance(row, dict) else getattr(row, "guardian_name", None)) or ""
        g_name = r_name.strip()
        if g_id and frappe.db.exists("Guardian", g_id):
            g_doc = frappe.get_doc("Guardian", g_id)
            g_name = g_name or (getattr(g_doc, "guardian_name", None) or "").strip()
            g_email = (getattr(g_doc, "email_address", None) or getattr(g_doc, "email_id", None) or "").strip()
            g_mobile = (getattr(g_doc, "mobile_number", None) or getattr(g_doc, "mobile_no", None) or "").strip()
            break

    # Fallback: check Guardian table directly if linked by student field
    if not g_name and frappe.db.exists("DocType", "Guardian") and frappe.db.has_column("Guardian", "student"):
        g_rec = frappe.db.get_value("Guardian", {"student": student_id}, ["guardian_name", "email_address", "mobile_number"], as_dict=True)
        if g_rec:
            g_name = (g_rec.get("guardian_name") or "").strip()
            g_email = (g_rec.get("email_address") or "").strip()
            g_mobile = (g_rec.get("mobile_number") or "").strip()

    return {
        "guardian_name": g_name,
        "guardian_email": g_email or st_email,
        "guardian_mobile": g_mobile or st_mobile,
    }

def assign_slip_token(doc, method=None):
    if doc.name and not doc.consent_token:
        tok = make_token(doc.name)
        doc.consent_token = tok
        if method == "after_insert" and frappe.db.exists("Parent Consent Slip", doc.name):
            frappe.db.set_value("Parent Consent Slip", doc.name, "consent_token", tok, update_modified=False)
    if doc.student and (not doc.guardian_name or not doc.guardian_mobile or not doc.guardian_email):
        info = fetch_student_guardian_details(doc.student)
        if not doc.guardian_name and info.get("guardian_name"):
            doc.guardian_name = info["guardian_name"]
        if not doc.guardian_mobile and info.get("guardian_mobile"):
            doc.guardian_mobile = info["guardian_mobile"]
        if not doc.guardian_email and info.get("guardian_email"):
            doc.guardian_email = info["guardian_email"]

@frappe.whitelist(allow_guest=True)
def find_slip(slip_id, student_id, hp="", ans="", ts="", sig=""):
    if (hp or "").strip():
        frappe.throw("Blocked.")
    if int(time.time()) - int(ts or 0) < 3 or not hmac.compare_digest(str(sig), sign_math(ts, ans)):
        frappe.throw("Invalid security answer.")
    sid = (slip_id or "").strip()
    if not sid or not frappe.db.exists("Parent Consent Slip", sid):
        frappe.throw("Consent slip not found.")
    doc = frappe.get_doc("Parent Consent Slip", sid, ignore_permissions=True)
    if (student_id or "").strip().lower() not in f"{doc.student} {doc.student_name}".lower():
        frappe.throw("Student details do not match this slip.")
    tok = doc.consent_token or make_token(sid)
    return {"url": f"/parent-consent?slip={urllib.parse.quote(sid)}&token={tok}"}

def get_context(context):
    context.no_cache = 1
    sid = (frappe.form_dict.get("slip") or "").strip()
    tok = (frappe.form_dict.get("token") or "").strip()
    a, b = random.randint(2, 9), random.randint(1, 8)
    ts = int(time.time())
    context.q_text, context.q_ts, context.q_sig = f"{a} + {b}", ts, sign_math(ts, a + b)
    context.valid = False
    context.show_lookup = not (sid or tok)
    if context.show_lookup:
        return
    if not sid or not frappe.db.exists("Parent Consent Slip", sid):
        context.err = "Consent slip not found."
        return
    doc = frappe.get_doc("Parent Consent Slip", sid, ignore_permissions=True)
    expected = doc.consent_token or make_token(sid)
    if not hmac.compare_digest(tok, expected):
        context.err = "Invalid security link."
        return
    ev = frappe.get_doc("Event", doc.event_ref, ignore_permissions=True) if doc.event_ref and frappe.db.exists("Event", doc.event_ref) else None
    v_name = ((getattr(ev, "venue_location", None) if ev else None) or getattr(doc, "venue_location", None) or "Campus").strip()
    v_addr = ((getattr(ev, "venue_address", None) if ev else None) or getattr(doc, "venue_address", None) or "").strip()
    v_geo = ((getattr(ev, "venue_geo", None) if ev else None) or getattr(doc, "venue_geo", None) or "").strip()
    q_loc = v_geo or v_addr or (v_name if v_name != "Campus" else "")

    context.valid = True
    context.slip = doc
    context.token = tok
    context.ev = ev
    context.venue_name = v_name
    context.venue_address = v_addr
    context.venue_geo = v_geo
    context.map_url = _google_maps_url(q_loc)

@frappe.whitelist(allow_guest=True)
def save_decision(slip_id, token, status, guardian, travel, medical=0):
    if not slip_id or not frappe.db.exists("Parent Consent Slip", slip_id):
        frappe.throw("Slip not found.")
    doc = frappe.get_doc("Parent Consent Slip", slip_id, ignore_permissions=True)
    if not hmac.compare_digest((token or "").strip(), doc.consent_token or make_token(slip_id)):
        frappe.throw("Invalid token.")
    if status not in ("Attending - Approved", "Not Attending - Declined"):
        frappe.throw("Choose Approve or Decline.")
    orig = frappe.session.user
    frappe.set_user("Administrator")
    try:
        frappe.db.set_value("Parent Consent Slip", slip_id, {
            "consent_status": status,
            "guardian_name": (guardian or doc.guardian_name or "").strip(),
            "travel_arrangement": travel,
            "medical_verified": 1 if int(medical or 0) else 0,
            "signed_on": now_datetime(),
        })
        frappe.db.commit()
        return {"ok": 1, "status": status}
    finally:
        frappe.set_user(orig)
