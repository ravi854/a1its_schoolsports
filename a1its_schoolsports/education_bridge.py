import frappe

def is_education_installed():
    return "education" in frappe.get_installed_apps()

def get_primary_guardian_for_student(student_name):
    """Resolve primary Guardian contact details from Frappe Education's Student -> Student Guardian child table."""
    if not student_name or not frappe.db.exists("DocType", "Student Guardian"):
        return {}
    g_id = frappe.db.get_value(
        "Student Guardian",
        {"parent": student_name, "parenttype": "Student"},
        "guardian",
        order_by="idx asc",
    )
    if not g_id or not frappe.db.exists("DocType", "Guardian"):
        return {}
    g = frappe.db.get_value(
        "Guardian",
        g_id,
        ["name", "guardian_name", "email_address", "mobile_number"],
        as_dict=True,
    )
    return g or {}

def sync_participant_with_education(doc, method=None):
    """Auto-populate athlete name & Guardian contact fields when a Frappe Education Student is linked."""
    student_id = getattr(doc, "student", None)
    if not student_id or not frappe.db.exists("DocType", "Student"):
        return
    st_name = frappe.db.get_value("Student", student_id, "student_name")
    if st_name and hasattr(doc, "athlete_name") and not doc.athlete_name:
        doc.athlete_name = st_name

    g_info = get_primary_guardian_for_student(student_id)
    if g_info:
        if hasattr(doc, "guardian") and not doc.guardian:
            doc.guardian = g_info.get("name")
        if hasattr(doc, "guardian_name") and not doc.guardian_name:
            doc.guardian_name = g_info.get("guardian_name")
        if hasattr(doc, "guardian_email") and not doc.guardian_email:
            doc.guardian_email = g_info.get("email_address")
        if hasattr(doc, "guardian_phone") and not doc.guardian_phone:
            doc.guardian_phone = g_info.get("mobile_number")
