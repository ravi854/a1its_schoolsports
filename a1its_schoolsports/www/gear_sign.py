import hashlib
import hmac
import urllib.parse
import frappe
from frappe.utils import now_datetime

no_cache = 1

def make_gear_token(se_name):
    key = str(frappe.local.conf.get("encryption_key") or "sport-gear-sign").encode()
    return hmac.new(key, f"gear::{se_name}".encode(), hashlib.sha256).hexdigest()[:20]

@frappe.whitelist()
def get_gear_sign_link(stock_entry):
    if not stock_entry or not frappe.db.exists("Stock Entry", stock_entry):
        frappe.throw("Stock Entry not found.")
    tok = make_gear_token(stock_entry)
    return {"url": f"{frappe.utils.get_url().rstrip('/')}/gear-sign?se={urllib.parse.quote(stock_entry)}&token={tok}"}

def get_context(context):
    context.no_cache = 1
    se_name = (frappe.form_dict.get("se") or "").strip()
    token = (frappe.form_dict.get("token") or "").strip()
    context.valid = False
    context.error_msg = ""
    if not se_name or not frappe.db.exists("Stock Entry", se_name):
        context.error_msg = "Stock Entry handover sheet not found."
        return
    if not hmac.compare_digest(token, make_gear_token(se_name)):
        context.error_msg = "Invalid digital handover token."
        return
    se = frappe.get_doc("Stock Entry", se_name, ignore_permissions=True)
    context.valid = True
    context.se = se
    context.token = token
    context.store_signed = bool(getattr(se, "store_incharge_signature", None))
    context.coach_signed = bool(getattr(se, "coach_teacher_signature", None))
    context.fully_signed = context.store_signed and context.coach_signed

@frappe.whitelist(allow_guest=True)
def submit_gear_signature(se_name, token, role_type, signer_name, condition_grade, comments, sig_data):
    if not se_name or not frappe.db.exists("Stock Entry", se_name):
        frappe.throw("Stock Entry not found.")
    if not hmac.compare_digest((token or "").strip(), make_gear_token(se_name)):
        frappe.throw("Invalid security token.")
    signer_name = (signer_name or "").strip()
    if not signer_name:
        frappe.throw("Please enter your Full Name.")
    if not sig_data or not str(sig_data).startswith("data:image/"):
        frappe.throw("Please draw your signature first.")
    se = frappe.get_doc("Stock Entry", se_name, ignore_permissions=True)
    if role_type == "store" and getattr(se, "store_incharge_signature", None):
        frappe.throw("Store In-Charge has already signed.")
    if role_type != "store" and getattr(se, "coach_teacher_signature", None):
        frappe.throw("Coach / Teacher has already signed.")
    orig = frappe.session.user
    frappe.set_user("Administrator")
    try:
        updates = {"gear_condition_grade": condition_grade or "Good / Ready for Use", "gear_inspection_notes": (comments or "").strip()}
        if role_type == "store":
            updates.update({"store_incharge_name": signer_name, "store_incharge_signature": sig_data, "store_signed_on": now_datetime()})
        else:
            updates.update({"coach_teacher_name": signer_name, "coach_teacher_signature": sig_data, "coach_signed_on": now_datetime()})
        frappe.db.set_value("Stock Entry", se_name, updates)
        frappe.db.commit()
        return {"ok": 1}
    finally:
        frappe.set_user(orig)
