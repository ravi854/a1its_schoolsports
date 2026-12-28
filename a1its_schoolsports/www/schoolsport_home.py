import urllib.parse
import frappe
from frappe.utils import cint

no_cache = 1

def _google_maps_url(q_loc):
    q = (q_loc or "").strip()
    if not q:
        return ""
    return urllib.parse.urlunparse(("https", "google.com", "/maps/search/", "", urllib.parse.urlencode({"api": "1", "query": q}), ""))


def get_context(context):
    context.no_cache = 1
    context.school_name = frappe.db.get_single_value("Global Defaults", "default_company") or "A1ITS SchoolSports"
    context.is_logged_in = frappe.session.user != "Guest"

    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        # 1. Upcoming Fixtures & Weather Alerts
        ev_fields = ["name", "subject", "starts_on", "ends_on"]
        ev_meta = frappe.get_meta("Event")
        for f in ("sport_discipline", "sports_house", "student_group", "venue_location", "venue_address", "venue_geo", "bus_departure_time", "weather_schedule_alert", "schedule_alert_note"):
            if ev_meta.has_field(f):
                ev_fields.append(f)

        events = frappe.get_all(
            "Event",
            filters={"status": ["!=", "Cancelled"]},
            fields=ev_fields,
            order_by="starts_on asc",
            limit_page_length=8,
        )
        for ev in events:
            q_loc = (ev.get("venue_geo") or ev.get("venue_address") or ev.get("venue_location") or "").strip()
            ev["map_url"] = _google_maps_url(q_loc)

        # 2. Recent Match Results & Live House Standings
        results, standings = [], []
        if frappe.db.exists("DocType", "Sports Match Result"):
            results = frappe.get_all(
                "Sports Match Result",
                filters={"docstatus": 1},
                fields=["name", "sport", "age_group", "match_date", "home_team", "away_team", "home_score", "away_score", "highlights"],
                order_by="match_date desc, creation desc",
                limit_page_length=6,
            )

            all_res = frappe.get_all(
                "Sports Match Result",
                filters={"docstatus": 1},
                fields=["home_team", "away_team", "home_score", "away_score"],
                limit_page_length=200,
            )
            table = {}
            for r in all_res:
                ht, at = (r.get("home_team") or "").strip(), (r.get("away_team") or "").strip()
                hs, as_ = cint(r.get("home_score")), cint(r.get("away_score"))
                if not ht or not at:
                    continue
                for tm in (ht, at):
                    table.setdefault(tm, {"team": tm, "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "gd": 0, "pts": 0})
                table[ht]["p"] += 1
                table[at]["p"] += 1
                table[ht]["gf"] += hs
                table[ht]["ga"] += as_
                table[at]["gf"] += as_
                table[at]["ga"] += hs
                if hs > as_:
                    table[ht]["w"] += 1
                    table[ht]["pts"] += 3
                    table[at]["l"] += 1
                elif as_ > hs:
                    table[at]["w"] += 1
                    table[at]["pts"] += 3
                    table[ht]["l"] += 1
                else:
                    table[ht]["d"] += 1
                    table[at]["d"] += 1
                    table[ht]["pts"] += 1
                    table[at]["pts"] += 1

            for row in table.values():
                row["gd"] = row["gf"] - row["ga"]
                standings.append(row)
            standings.sort(key=lambda x: (-x["pts"], -x["gd"], -x["gf"], x["team"]))

        # 3. Live Summary Counters
        context.events = events
        context.results = results
        context.standings = standings[:8]
        context.total_events = frappe.db.count("Event", {"status": ["!=", "Cancelled"]})
        context.total_matches = frappe.db.count("Sports Match Result", {"docstatus": 1}) if frappe.db.exists("DocType", "Sports Match Result") else 0
        context.total_certs = frappe.db.count("Sports Certificate", {"docstatus": 1}) if frappe.db.exists("DocType", "Sports Certificate") else 0
        context.total_approved = frappe.db.count("Parent Consent Slip", {"consent_status": "Attending - Approved"}) if frappe.db.exists("DocType", "Parent Consent Slip") else 0
    finally:
        if switched:
            frappe.set_user(orig_user)
