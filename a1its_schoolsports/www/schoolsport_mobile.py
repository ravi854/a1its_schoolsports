import hashlib
import hmac
import urllib.parse
import frappe
from frappe.utils import cint, now_datetime, today

no_cache = 1

def _make_slip_token(slip_id):
    key = str(frappe.local.conf.get("encryption_key") or "sport-consent-key").encode()
    return hmac.new(key, (slip_id or "").encode(), hashlib.sha256).hexdigest()[:20]

def _is_coach_pin_required():
    if not frappe.db.exists("DocType", "SchoolSport Settings"):
        return False
    return cint(frappe.db.get_single_value("SchoolSport Settings", "require_coach_pin")) == 1

def get_context(context):
    context.no_cache = 1
    context.school_name = frappe.db.get_single_value("Global Defaults", "default_company") or "SchoolSport Hub"
    context.require_coach_pin = _is_coach_pin_required()

@frappe.whitelist(allow_guest=True)
def get_mobile_feed(search=""):
    q = (search or "").strip().lower()
    orig_user = frappe.session.user
    frappe.set_user("Administrator")
    try:
        ev_fields = ["name", "subject", "starts_on", "ends_on"]
        ev_meta = frappe.get_meta("Event")
        for f in ("sport_discipline", "sports_house", "student_group", "venue_location", "bus_departure_time", "weather_schedule_alert", "schedule_alert_note"):
            if ev_meta.has_field(f):
                ev_fields.append(f)

        events = frappe.get_all("Event", filters={"status": ["!=", "Cancelled"]}, fields=ev_fields, order_by="starts_on asc", limit_page_length=30)

        results, standings = [], []
        if frappe.db.exists("DocType", "Sports Match Result"):
            results = frappe.get_all("Sports Match Result", filters={"docstatus": 1}, fields=["name", "sport", "age_group", "match_date", "home_team", "away_team", "home_score", "away_score", "highlights"], order_by="match_date desc, creation desc", limit_page_length=30)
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
            for row in table.values():
                row["gd"] = row["gf"] - row["ga"]
                standings.append(row)
            standings.sort(key=lambda x: (-x["pts"], -x["gd"], -x["gf"], x["team"]))

        slips, manifest = [], []
        if frappe.db.exists("DocType", "Parent Consent Slip"):
            all_slips = frappe.get_all("Parent Consent Slip", fields=["name", "event_ref", "student", "student_name", "guardian_name", "guardian_mobile", "consent_status", "travel_arrangement", "consent_token"], order_by="creation desc", limit_page_length=150)
            for s in all_slips:
                s["token"] = s.get("consent_token") or _make_slip_token(s["name"])
                s["ev_title"] = frappe.db.get_value("Event", s["event_ref"], "subject") if s.get("event_ref") else ""
                manifest.append(s)
                if q and q in f"{s.get('student','')} {s.get('student_name','')} {s.get('guardian_name','')} {s.get('guardian_mobile','')} {s.get('name','')}".lower():
                    slips.append(s)

        certs = []
        if q and frappe.db.exists("DocType", "Sports Certificate"):
            for c in frappe.get_all("Sports Certificate", filters={"docstatus": 1}, fields=["name", "student", "student_name", "sports_house", "age_group", "achievement_title", "sport_discipline", "award_date"], order_by="award_date desc, creation desc", limit_page_length=150):
                if q in f"{c.get('student','')} {c.get('student_name','')} {c.get('sports_house','')}".lower():
                    c["print_url"] = f"/printview?doctype=Sports%20Certificate&name={urllib.parse.quote(c['name'])}&format=SchoolSport%20Achievement%20Certificate&trigger_print=1"
                    certs.append(c)

        gear = []
        if frappe.get_meta("Stock Entry").has_field("issued_to_coach"):
            gear = frappe.db.sql("""
                SELECT se.name, se.posting_date, LEFT(CAST(se.posting_time AS CHAR), 5) AS posting_time,
                       se.purpose, COALESCE(se.issued_to_coach, '-') AS coach,
                       CASE WHEN se.purpose = 'Material Receipt' THEN 'Returned to Store' ELSE COALESCE(NULLIF(se.gear_return_status, ''), 'Issued Out') END AS status,
                       sed.item_name, sed.qty, sed.uom
                FROM `tabStock Entry` se
                INNER JOIN `tabStock Entry Detail` sed ON sed.parent = se.name
                WHERE se.docstatus = 1 AND (COALESCE(se.issued_to_coach, '') != '' OR COALESCE(se.sports_event_ref, '') != '')
                ORDER BY se.posting_date DESC, se.posting_time DESC, se.name DESC
                LIMIT 30
            """, as_dict=True)

        return {"events": events, "results": results, "standings": standings, "slips": slips, "manifest": manifest, "certs": certs, "gear": gear}
    finally:
        frappe.set_user(orig_user)

@frappe.whitelist(allow_guest=True)
def submit_mobile_consent(slip_id, token, decision, guardian_name, travel_mode):
    if not slip_id or not frappe.db.exists("Parent Consent Slip", slip_id):
        frappe.throw("Consent slip not found.")
    doc = frappe.get_doc("Parent Consent Slip", slip_id, ignore_permissions=True)
    if not hmac.compare_digest((token or "").strip(), doc.consent_token or _make_slip_token(slip_id)):
        frappe.throw("Invalid security token.")
    if decision not in ("Attending - Approved", "Not Attending - Declined"):
        frappe.throw("Select Approve or Decline.")

    orig_user = frappe.session.user
    frappe.set_user("Administrator")
    try:
        frappe.db.set_value("Parent Consent Slip", slip_id, {
            "consent_status": decision,
            "guardian_name": (guardian_name or doc.guardian_name or "Parent").strip(),
            "travel_arrangement": travel_mode or "School Bus (Round Trip)",
            "medical_verified": 1,
            "signed_on": now_datetime(),
        })
        frappe.db.commit()
        return {"ok": 1}
    finally:
        frappe.set_user(orig_user)

@frappe.whitelist(allow_guest=True)
def submit_mobile_score(sport, home_team, away_team, home_score=0, away_score=0, age_group="", highlights="", coach_pin=""):
    if _is_coach_pin_required():
        expected_pin = (frappe.db.get_single_value("SchoolSport Settings", "coach_score_pin") or "").strip()
        if not expected_pin or not hmac.compare_digest((coach_pin or "").strip(), expected_pin):
            frappe.throw("Invalid Coach Security PIN. Please check with the Sports Director.")
    ht, at = (home_team or "").strip(), (away_team or "").strip()
    if not ht or not at:
        frappe.throw("Enter both Home Team / House and Away Team / House.")

    orig_user = frappe.session.user
    frappe.set_user("Administrator")
    try:
        doc = frappe.get_doc({
            "doctype": "Sports Match Result",
            "sport": sport or "Hockey",
            "age_group": (age_group or "").strip() or None,
            "match_date": today(),
            "home_team": ht,
            "away_team": at,
            "home_score": cint(home_score),
            "away_score": cint(away_score),
            "highlights": (highlights or "").strip(),
        })
        doc.insert(ignore_permissions=True)
        doc.submit()
        frappe.db.commit()
        return {"ok": 1, "name": doc.name}
    finally:
        frappe.set_user(orig_user)
