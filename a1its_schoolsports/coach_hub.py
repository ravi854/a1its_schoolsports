import json
import frappe
from frappe.utils import cint, today

@frappe.whitelist()
def record_match_result(sport, home_team, away_team, home_score=0, away_score=0, age_group="", event_ref="", match_date="", highlights=""):
    ht, at = (home_team or "").strip(), (away_team or "").strip()
    if not ht or not at:
        frappe.throw("Please enter both Home Team / House and Away Team / Opponent.")
    doc = frappe.get_doc({
        "doctype": "Sports Match Result",
        "sport": sport or "Hockey",
        "age_group": age_group or None,
        "event_ref": event_ref or None,
        "match_date": match_date or today(),
        "home_team": ht,
        "away_team": at,
        "home_score": cint(home_score),
        "away_score": cint(away_score),
        "highlights": (highlights or "").strip(),
    })
    doc.insert(ignore_permissions=True)
    doc.submit()
    frappe.db.commit()
    return {"name": doc.name}

@frappe.whitelist()
def get_coach_hub_data(sport="", event_ref=""):
    res_filters = {"docstatus": 1}
    if sport and sport != "All":
        res_filters["sport"] = sport
    results = frappe.get_all("Sports Match Result", filters=res_filters, fields=["name", "sport", "age_group", "match_date", "home_team", "away_team", "home_score", "away_score", "highlights"], order_by="match_date desc, creation desc", limit_page_length=100)
    table = {}
    for r in results:
        ht, at = (r.get("home_team") or "").strip(), (r.get("away_team") or "").strip()
        hs, as_ = cint(r.get("home_score")), cint(r.get("away_score"))
        if not ht or not at:
            continue
        for tm in (ht, at):
            table.setdefault(tm, {"team": tm, "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "gd": 0, "pts": 0})
        table[ht]["p"] += 1; table[at]["p"] += 1
        table[ht]["gf"] += hs; table[ht]["ga"] += as_
        table[at]["gf"] += as_; table[at]["ga"] += hs
        if hs > as_:
            table[ht]["w"] += 1; table[ht]["pts"] += 3; table[at]["l"] += 1
        elif as_ > hs:
            table[at]["w"] += 1; table[at]["pts"] += 3; table[ht]["l"] += 1
        else:
            table[ht]["d"] += 1; table[at]["d"] += 1; table[ht]["pts"] += 1; table[at]["pts"] += 1
    standings = [{**row, "gd": row["gf"] - row["ga"]} for row in table.values()]
    standings.sort(key=lambda x: (-x["pts"], -x["gd"], -x["gf"], x["team"]))
    c_filters = {"event_ref": event_ref} if event_ref else {}
    slips = frappe.get_all("Parent Consent Slip", filters=c_filters, fields=["name", "event_ref", "student", "student_name", "guardian_name", "guardian_mobile", "consent_status", "travel_arrangement", "signed_on"], order_by="creation desc", limit_page_length=200)
    students = frappe.get_all("Student", fields=["name", "student_name"], order_by="student_name asc", limit_page_length=300) if frappe.db.exists("DocType", "Student") else []
    certs = frappe.get_all("Sports Certificate", filters={"docstatus": 1}, fields=["name", "student", "student_name", "sports_house", "age_group", "achievement_title", "sport_discipline", "award_date"], order_by="creation desc", limit_page_length=100)
    return {"results": results, "standings": standings, "slips": slips, "students": students, "certs": certs}

@frappe.whitelist()
def bulk_generate_certificates(student_ids_json, achievement_title, sport_discipline="Athletics", sports_house="", age_group="", event_ref="", issued_by="Sports Director"):
    ids = json.loads(student_ids_json or "[]")
    title = (achievement_title or "").strip()
    if not ids:
        frappe.throw("Please select at least one student.")
    if not title:
        frappe.throw("Please enter the Achievement / Award Title.")
    created = []
    for sid in ids:
        sname = frappe.db.get_value("Student", sid, "student_name") if (frappe.db.exists("DocType", "Student") and frappe.db.exists("Student", sid)) else sid
        cert = frappe.get_doc({
            "doctype": "Sports Certificate",
            "student": sid,
            "student_name": sname,
            "sports_house": sports_house or None,
            "age_group": age_group or None,
            "event_ref": event_ref or None,
            "achievement_title": title,
            "sport_discipline": sport_discipline or "Athletics",
            "award_date": today(),
            "issued_by": issued_by or "Sports Director",
        })
        cert.insert(ignore_permissions=True)
        cert.submit()
        created.append(cert.name)
    frappe.db.commit()
    return {"created": created, "count": len(created)}
