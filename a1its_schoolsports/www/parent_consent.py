import hashlib, hmac, random, time, urllib.parse
import frappe
from frappe.utils import now_datetime

no_cache = 1

def make_token(slip_id):
    key = str(frappe.local.conf.get("encryption_key") or "sport-consent-key").encode()
    return hmac.new(key, (slip_id or "").encode(), hashlib.sha256).hexdigest()[:20]

def sign_math(ts, ans):
    key = str(frappe.local.conf.get("encryption_key") or "sport-consent-key").encode()
    return hmac.new(key, f"{int(ts)}:{int(ans)}".encode(), hashlib.sha256).hexdigest()[:20]

def assign_slip_token(doc, method=None):
    if doc.name and not doc.consent_token:
        doc.consent_token = make_token(doc.name)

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
    context.valid = True
    context.slip = doc
    context.token = tok
    context.ev = frappe.get_doc("Event", doc.event_ref, ignore_permissions=True) if doc.event_ref and frappe.db.exists("Event", doc.event_ref) else None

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
