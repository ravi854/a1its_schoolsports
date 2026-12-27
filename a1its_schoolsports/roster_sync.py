import urllib.parse
import frappe

def _get_student_guardian_info(student_id):
    g_name, g_email, g_mobile = "", "", ""
    if not student_id or not frappe.db.exists("DocType", "Student") or not frappe.db.exists("Student", student_id):
        return g_name, g_email, g_mobile
    st = frappe.get_doc("Student", student_id)
    g_email = (getattr(st, "student_email_id", None) or "").strip()
    g_mobile = (getattr(st, "student_mobile_number", None) or "").strip()
    for row in (getattr(st, "guardians", None) or []):
        g_id = getattr(row, "guardian", None)
        g_name = (getattr(row, "guardian_name", None) or "").strip()
        if g_id and frappe.db.exists("Guardian", g_id):
            g_doc = frappe.get_doc("Guardian", g_id)
            g_name = g_name or (getattr(g_doc, "guardian_name", None) or "").strip()
            g_email = (getattr(g_doc, "email_address", None) or g_email).strip()
            g_mobile = (getattr(g_doc, "mobile_number", None) or g_mobile).strip()
            break
    return g_name, g_email, g_mobile

@frappe.whitelist()
def generate_event_consent_slips(event_name):
    if not event_name or not frappe.db.exists("Event", event_name):
        frappe.throw("Event not found.")
    ev = frappe.get_doc("Event", event_name)
    students = []
    sg = getattr(ev, "student_group", None)
    if sg and frappe.db.exists("DocType", "Student Group") and frappe.db.exists("Student Group", sg):
        sg_doc = frappe.get_doc("Student Group", sg)
        for s in (getattr(sg_doc, "students", None) or []):
            if getattr(s, "active", 1) and getattr(s, "student", None):
                students.append((s.student, getattr(s, "student_name", None) or s.student))
    for p in (getattr(ev, "event_participants", None) or []):
        if getattr(p, "reference_doctype", None) == "Student" and getattr(p, "reference_docname", None):
            sid = p.reference_docname
            sname = frappe.db.get_value("Student", sid, "student_name") if frappe.db.exists("Student", sid) else sid
            students.append((sid, sname))
    seen, unique_students = set(), []
    for sid, sname in students:
        if sid and sid not in seen:
            seen.add(sid)
            unique_students.append((sid, sname))
    if not unique_students:
        frappe.throw("No students found. Select a Student Group or add Students to Event Participants first.")
    created, skipped = 0, 0
    existing_participants = {p.reference_docname for p in (getattr(ev, "event_participants", None) or []) if getattr(p, "reference_doctype", None) == "Student"}
    for sid, sname in unique_students:
        if sid not in existing_participants and frappe.db.exists("DocType", "Student"):
            ev.append("event_participants", {"reference_doctype": "Student", "reference_docname": sid})
            existing_participants.add(sid)
        if frappe.db.exists("Parent Consent Slip", {"event_ref": event_name, "student": sid}):
            skipped += 1
            continue
        g_name, g_email, g_mobile = _get_student_guardian_info(sid)
        frappe.get_doc({
            "doctype": "Parent Consent Slip",
            "event_ref": event_name,
            "student": sid,
            "student_name": sname,
            "guardian_name": g_name,
            "guardian_email": g_email,
            "guardian_mobile": g_mobile,
            "consent_status": "Pending",
        }).insert(ignore_permissions=True)
        created += 1
    ev.save(ignore_permissions=True)
    frappe.db.commit()
    return {"created": created, "skipped": skipped, "total": len(unique_students)}

@frappe.whitelist()
def broadcast_event_weather_alert(event_name, alert_message=""):
    if not event_name or not frappe.db.exists("Event", event_name):
        frappe.throw("Event not found.")
    ev = frappe.get_doc("Event", event_name)
    msg_note = (alert_message or getattr(ev, "schedule_alert_note", None) or "").strip() or f"Schedule / Weather update for {ev.subject} ({ev.starts_on})."
    frappe.db.set_value("Event", event_name, {"weather_schedule_alert": 1, "schedule_alert_note": msg_note})
    slips = frappe.get_all("Parent Consent Slip", filters={"event_ref": event_name}, fields=["name", "student_name", "guardian_name", "guardian_email", "guardian_mobile"])
    if not slips:
        frappe.throw("No Parent Consent Slips found for this Event.")
    sms_numbers, emails, wa_links = [], [], []
    for s in slips:
        g_name, st_name = s.get("guardian_name") or "Parent / Guardian", s.get("student_name") or "Student"
        full_text = f"URGENT SCHOOLSPORT UPDATE ({ev.subject}): {msg_note} | Athlete: {st_name} | Time: {ev.starts_on}"
        em = (s.get("guardian_email") or "").strip()
        if em and em not in emails:
            emails.append(em)
        mob = (s.get("guardian_mobile") or "").strip()
        digits = "".join(ch for ch in mob if ch.isdigit())
        if digits.startswith("0") and len(digits) == 10:
            digits = "27" + digits[1:]
        if digits:
            sms_numbers.append(digits)
            wa_links.append({"guardian": g_name, "student": st_name, "mobile": mob, "wa_url": f"https://wa.me{digits}?text={urllib.parse.quote(full_text)}"})
    if emails:
        try:
            frappe.sendmail(recipients=emails, subject=f"URGENT SCHEDULE / WEATHER ALERT: {ev.subject}", message=f"<p><b>{frappe.utils.escape_html(ev.subject)}</b></p><p>{frappe.utils.escape_html(msg_note)}</p>")
        except Exception:
            pass
    sms_sent = False
    if sms_numbers and frappe.db.get_single_value("SMS Settings", "sms_gateway_url"):
        try:
            from frappe.core.doctype.sms_settings.sms_settings import send_sms
            send_sms(sms_numbers, f"SCHOOLSPORT ALERT ({ev.subject}): {msg_note}")
            sms_sent = True
        except Exception:
            sms_sent = False
    frappe.db.commit()
    return {"email_count": len(emails), "sms_count": len(sms_numbers) if sms_sent else 0, "wa_links": wa_links, "message": msg_note}

def mark_gear_returned_on_receipt_submit(doc, method=None):
    if doc.purpose != "Material Receipt":
        return
    remarks = (doc.remarks or "").strip()
    prefix = "Return of Sports Gear from "
    if remarks.startswith(prefix):
        src_name = remarks[len(prefix):].strip().split()[0]
        if src_name and frappe.db.exists("Stock Entry", src_name):
            frappe.db.set_value("Stock Entry", src_name, "gear_return_status", "Returned Complete")

def validate_gear_status_after_submit(doc, method=None):
    if doc.docstatus != 1 or not doc.meta.has_field("gear_return_status"):
        return
    before = doc.get_doc_before_save()
    old_status = (getattr(before, "gear_return_status", None) or "Issued Out") if before else None
    new_status = doc.gear_return_status or "Issued Out"
    if not old_status or new_status == old_status:
        return
    if doc.purpose != "Material Issue":
        frappe.throw("Equipment Return Status is locked once submitted.")
    if old_status == "Partially Returned" and new_status in ("Returned Complete", "Damaged / Lost"):
        return
    frappe.throw(f"Equipment Return Status is locked once submitted (current status: '{old_status}').")

def validate_no_duplicate_gear_return(doc, method=None):
    if doc.purpose != "Material Receipt":
        return
    remarks = (doc.remarks or "").strip()
    prefix = "Return of Sports Gear from "
    if not remarks.startswith(prefix):
        return
    src_name = remarks[len(prefix):].strip().split()[0]
    if not src_name or not frappe.db.exists("Stock Entry", src_name):
        return

    src_status = frappe.db.get_value("Stock Entry", src_name, "gear_return_status")
    if src_status == "Returned Complete":
        frappe.throw(f"Sports gear for {src_name} has already been Returned Complete. Duplicate return is not allowed.")

    existing_receipt = frappe.db.exists(
        "Stock Entry",
        {
            "docstatus": 1,
            "purpose": "Material Receipt",
            "remarks": ["like", f"Return of Sports Gear from {src_name}%"],
            "name": ["!=", doc.name],
        },
    )
    if existing_receipt:
        frappe.throw(f"A return Material Receipt ({existing_receipt}) has already been submitted for {src_name}.")
