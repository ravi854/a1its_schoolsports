import hashlib
import hmac
import json
import random
import time
import urllib.parse
import frappe
from frappe.utils import add_to_date, cint, get_datetime, now_datetime, today

no_cache = 1

def _google_maps_url(q_loc):
    q = (q_loc or "").strip()
    if not q:
        return ""
    return urllib.parse.urlunparse(("https", "google.com", "/maps/search/", "", urllib.parse.urlencode({"api": "1", "query": q}), ""))


def _secret_key():
    return str(frappe.local.conf.get("encryption_key") or "sport-mobile-guard").encode()

def _make_slip_token(slip_id):
    return hmac.new(_secret_key(), (slip_id or "").encode(), hashlib.sha256).hexdigest()[:20]

def _sign_challenge(ts, ans):
    return hmac.new(_secret_key(), f"ssm::{int(ts)}::{int(ans)}".encode(), hashlib.sha256).hexdigest()[:24]

def _check_rate_limit(bucket, limit=15, window=600):
    ip = getattr(frappe.local, "request_ip", None) or "unknown"
    key = f"ssm_rl:{bucket}:{ip}"
    cache = frappe.cache()
    cnt = cint(cache.get_value(key) or 0) + 1
    cache.set_value(key, cnt, expires_in_sec=window)
    if cnt > limit:
        frappe.throw("Too many requests from your network. Please wait a few minutes and try again.")

def _verify_human(hp="", ans="", ts="", sig="", min_dwell=3):
    if (hp or "").strip():
        frappe.throw("Spam check failed.")
    try:
        ts_int = int(ts or 0)
        ans_int = int(str(ans or "").strip())
    except Exception:
        frappe.throw("Please enter the numeric Security Check answer.")
    now_ts = int(time.time())
    if now_ts - ts_int < min_dwell:
        frappe.throw("Please wait a moment before submitting.")
    if now_ts - ts_int > 7200:
        frappe.throw("Security check expired. Please refresh the page and try again.")
    if not hmac.compare_digest(str(sig or ""), _sign_challenge(ts_int, ans_int)):
        frappe.throw("Incorrect Security Check answer. Please solve the math question.")

def _is_coach_pin_required():
    if not frappe.db.exists("DocType", "SchoolSport Settings"):
        return False
    return cint(frappe.db.get_single_value("SchoolSport Settings", "require_coach_pin")) == 1

def _verify_coach_pin(coach_pin):
    if _is_coach_pin_required():
        expected_pin = (frappe.db.get_single_value("SchoolSport Settings", "coach_score_pin") or "").strip()
        if not expected_pin or not hmac.compare_digest((coach_pin or "").strip(), expected_pin):
            frappe.throw("Invalid Coach Security PIN. Please check with the Sports Director.")

def get_context(context):
    context.no_cache = 1
    context.school_name = frappe.db.get_single_value("Global Defaults", "default_company") or "SchoolSport Hub"
    context.require_coach_pin = _is_coach_pin_required()
    a, b = random.randint(2, 9), random.randint(1, 8)
    ts = int(time.time())
    context.q_text = f"{a} + {b}"
    context.q_ts = ts
    context.q_sig = _sign_challenge(ts, a + b)

@frappe.whitelist(allow_guest=True)
def search_mobile_students(query="", house="", group=""):
    _check_rate_limit("st_search", limit=90, window=600)
    q = (query or "").strip()[:50]
    house = (house or "").strip()[:60]
    group = (group or "").strip()[:60]

    if len(q) < 2 and not house and not group:
        return []
    if not frappe.db.exists("DocType", "Student"):
        return []

    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        candidate_ids = None
        if group and frappe.db.exists("DocType", "Student Group") and frappe.db.exists("Student Group", group):
            sg_doc = frappe.get_doc("Student Group", group)
            candidate_ids = {s.student for s in (getattr(sg_doc, "students", None) or []) if getattr(s, "active", 1) and getattr(s, "student", None)}
            if not candidate_ids:
                return []

        if house and frappe.db.exists("DocType", "Student Batch Name"):
            st_meta = frappe.get_meta("Student")
            batch_field = next((fn for fn in ("student_batch_name", "batch", "sports_house") if st_meta.has_field(fn)), None)
            if batch_field:
                h_ids = set(frappe.get_all("Student", filters={"enabled": 1, batch_field: house}, pluck="name", limit_page_length=500))
                candidate_ids = h_ids if candidate_ids is None else (candidate_ids & h_ids)
                if not candidate_ids:
                    return []

        filters = {"enabled": 1}
        if candidate_ids is not None:
            filters["name"] = ["in", list(candidate_ids)]

        or_filters = None
        if len(q) >= 2:
            or_filters = {"student_name": ["like", f"%{q}%"], "name": ["like", f"%{q}%"]}

        return frappe.get_all(
            "Student",
            filters=filters,
            or_filters=or_filters,
            fields=["name", "student_name"],
            order_by="student_name asc",
            limit_page_length=15,
        )
    finally:
        if switched:
            frappe.set_user(orig_user)

@frappe.whitelist(allow_guest=True)
def get_mobile_feed(search=""):
    _check_rate_limit("feed", limit=60, window=600)
    q = (search or "").strip().lower()[:60]
    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        ev_fields = ["name", "subject", "starts_on", "ends_on"]
        ev_meta = frappe.get_meta("Event")
        for f in ("sport_discipline", "sports_house", "student_group", "venue_location", "venue_address", "venue_geo", "bus_departure_time", "weather_schedule_alert", "schedule_alert_note"):
            if ev_meta.has_field(f):
                ev_fields.append(f)

        events = frappe.get_all("Event", filters={"status": ["!=", "Cancelled"]}, fields=ev_fields, order_by="starts_on desc", limit_page_length=40)
        for ev in events:
            q_loc = (ev.get("venue_geo") or ev.get("venue_address") or ev.get("venue_location") or "").strip()
            ev["map_url"] = _google_maps_url(q_loc)
        houses = frappe.get_all("Student Batch Name", pluck="name", order_by="name asc", limit_page_length=100) if frappe.db.exists("DocType", "Student Batch Name") else []
        groups = frappe.get_all("Student Group", pluck="name", order_by="name asc", limit_page_length=100) if frappe.db.exists("DocType", "Student Group") else []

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

        sports = []
        if frappe.db.exists("DocType", "Sport Discipline"):
            sd_meta = frappe.get_meta("Sport Discipline")
            sd_fields = ["sport_name", "scoreboard_layout"]
            for opt in ("custom_unit_label", "custom_period_label", "custom_stat_label"):
                if sd_meta.has_field(opt):
                    sd_fields.append(opt)
            sports = frappe.get_all(
                "Sport Discipline",
                filters={"enabled": 1},
                fields=sd_fields,
                order_by="sort_order asc, sport_name asc",
                limit_page_length=100,
            )
        if not sports:
            sports = [
                {"sport_name": "Hockey", "scoreboard_layout": "Team Goals / Points"},
                {"sport_name": "Athletics", "scoreboard_layout": "Track / Lane Podium"},
                {"sport_name": "Netball", "scoreboard_layout": "Team Goals / Points"},
                {"sport_name": "Rugby", "scoreboard_layout": "Rugby (Tries / Points)"},
                {"sport_name": "Soccer", "scoreboard_layout": "Team Goals / Points"},
                {"sport_name": "Swimming", "scoreboard_layout": "Track / Lane Podium"},
                {"sport_name": "Cricket", "scoreboard_layout": "Cricket (Runs / Wickets / Overs)"},
            ]

        team_suggestions = []
        school_nm = (frappe.db.get_single_value("Global Defaults", "default_company") or "").strip()
        if school_nm:
            team_suggestions.append(school_nm)
        for h in houses:
            hn = (h.get("house_name") or h.get("name") or "").strip()
            if hn and hn not in team_suggestions:
                team_suggestions.append(hn)
        if frappe.db.exists("DocType", "Sports Match Result"):
            for r in frappe.get_all("Sports Match Result", fields=["home_team", "away_team"], order_by="creation desc", limit_page_length=150):
                for t in (r.get("home_team"), r.get("away_team")):
                    tv = (t or "").strip()
                    if tv and tv != "Track Final" and tv not in team_suggestions:
                        team_suggestions.append(tv)

        return {
            "sports": sports,
            "team_suggestions": sorted(team_suggestions),
            "events": events,
            "houses": houses,
            "groups": groups,
            "results": results,
            "standings": standings,
            "slips": slips,
            "manifest": manifest,
            "certs": certs,
            "gear": gear,
        }
    finally:
        if switched:
            frappe.set_user(orig_user)

@frappe.whitelist(allow_guest=True)
def create_mobile_event(subject, starts_on, sport="Athletics", venue="", venue_address="", venue_geo="", bus_time="", sports_house="", student_group="", student_ids_json="[]", gen_slips=1, coach_pin="", hp="", ans="", ts="", sig=""):
    _check_rate_limit("create_ev", limit=15, window=600)
    _verify_human(hp=hp, ans=ans, ts=ts, sig=sig, min_dwell=3)
    _verify_coach_pin(coach_pin)

    subj = (subject or "").strip()[:140]
    if not subj:
        frappe.throw("Please enter the Event / Fixture Title.")
    if not starts_on:
        frappe.throw("Please select the Event Start Date & Time.")

    start_dt = get_datetime(starts_on.replace("T", " "))
    end_dt = add_to_date(start_dt, hours=2)

    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        ev_dict = {
            "doctype": "Event",
            "subject": subj,
            "event_type": "Public",
            "starts_on": start_dt,
            "ends_on": end_dt,
        }
        meta = frappe.get_meta("Event")
        if meta.has_field("sport_discipline"):
            ev_dict["sport_discipline"] = (sport or "Athletics")[:40]
        if meta.has_field("venue_location") and (venue or "").strip():
            ev_dict["venue_location"] = venue.strip()[:100]
        if meta.has_field("venue_address") and (venue_address or "").strip():
            ev_dict["venue_address"] = venue_address.strip()[:240]
        if meta.has_field("venue_geo") and (venue_geo or "").strip():
            ev_dict["venue_geo"] = venue_geo.strip()[:60]
        if meta.has_field("bus_departure_time") and (bus_time or "").strip():
            ev_dict["bus_departure_time"] = bus_time.strip()
        if meta.has_field("sports_house") and (sports_house or "").strip():
            ev_dict["sports_house"] = sports_house.strip()
        if meta.has_field("student_group") and (student_group or "").strip():
            ev_dict["student_group"] = student_group.strip()

        ev = frappe.get_doc(ev_dict)

        selected_ids = json.loads(student_ids_json or "[]")
        for sid in selected_ids:
            if sid and frappe.db.exists("Student", sid):
                ev.append("event_participants", {"reference_doctype": "Student", "reference_docname": sid})

        ev.insert(ignore_permissions=True)

        slip_res = {"created": 0, "skipped": 0}
        if cint(gen_slips) and (selected_ids or (student_group or "").strip()):
            try:
                from a1its_schoolsports.roster_sync import generate_event_consent_slips
                slip_res = generate_event_consent_slips(ev.name)
            except Exception:
                pass

        frappe.db.commit()
        return {"ok": 1, "event_name": ev.name, "slips_created": slip_res.get("created", 0)}
    finally:
        if switched:
            frappe.set_user(orig_user)

@frappe.whitelist(allow_guest=True)
def add_mobile_participants(event_name, student_group="", student_ids_json="[]", gen_slips=1, coach_pin="", hp="", ans="", ts="", sig=""):
    _check_rate_limit("add_part", limit=20, window=600)
    _verify_human(hp=hp, ans=ans, ts=ts, sig=sig, min_dwell=3)
    _verify_coach_pin(coach_pin)

    if not event_name or not frappe.db.exists("Event", event_name):
        frappe.throw("Please select a valid Event.")

    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        ev = frappe.get_doc("Event", event_name)
        existing = {
            r.reference_docname
            for r in (ev.event_participants or [])
            if r.reference_doctype == "Student"
        }

        to_add = []
        sg = (student_group or "").strip()
        if sg and frappe.db.exists("DocType", "Student Group") and frappe.db.exists("Student Group", sg):
            sg_doc = frappe.get_doc("Student Group", sg)
            for s in (getattr(sg_doc, "students", None) or []):
                if getattr(s, "active", 1) and getattr(s, "student", None):
                    to_add.append(s.student)

        for sid in json.loads(student_ids_json or "[]"):
            if sid:
                to_add.append(sid)

        added = 0
        for sid in dict.fromkeys(to_add):
            if sid not in existing and frappe.db.exists("Student", sid):
                ev.append("event_participants", {"reference_doctype": "Student", "reference_docname": sid})
                existing.add(sid)
                added += 1

        if added == 0 and not sg:
            frappe.throw("No new students selected (or selected students are already registered on this event).")

        ev.save(ignore_permissions=True)

        slip_res = {"created": 0}
        if cint(gen_slips):
            try:
                from a1its_schoolsports.roster_sync import generate_event_consent_slips
                slip_res = generate_event_consent_slips(ev.name)
            except Exception:
                pass

        frappe.db.commit()
        return {"ok": 1, "added": added, "slips_created": slip_res.get("created", 0)}
    finally:
        if switched:
            frappe.set_user(orig_user)

@frappe.whitelist(allow_guest=True)
def submit_mobile_consent(slip_id, token, decision, guardian_name, travel_mode, hp="", ans="", ts="", sig=""):
    _check_rate_limit("consent", limit=12, window=600)
    _verify_human(hp=hp, ans=ans, ts=ts, sig=sig, min_dwell=3)
    if not slip_id or not frappe.db.exists("Parent Consent Slip", slip_id):
        frappe.throw("Consent slip not found.")
    doc = frappe.get_doc("Parent Consent Slip", slip_id, ignore_permissions=True)
    if not hmac.compare_digest((token or "").strip(), doc.consent_token or _make_slip_token(slip_id)):
        frappe.throw("Invalid security token.")
    if decision not in ("Attending - Approved", "Not Attending - Declined"):
        frappe.throw("Select Approve or Decline.")

    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        frappe.db.set_value("Parent Consent Slip", slip_id, {
            "consent_status": decision,
            "guardian_name": (guardian_name or doc.guardian_name or "Parent").strip()[:80],
            "travel_arrangement": (travel_mode or "School Bus (Round Trip)")[:60],
            "medical_verified": 1,
            "signed_on": now_datetime(),
        })
        frappe.db.commit()
        return {"ok": 1}
    finally:
        if switched:
            frappe.set_user(orig_user)

@frappe.whitelist(allow_guest=True)
def submit_mobile_score(sport, home_team, away_team="", home_score=0, away_score=0, age_group="", match_period="", home_wickets=0, home_overs="", away_wickets=0, away_overs="", target_runs="", lane_results_json="[]", highlights="", coach_pin="", hp="", ans="", ts="", sig=""):
    _check_rate_limit("score", limit=15, window=600)
    _verify_human(hp=hp, ans=ans, ts=ts, sig=sig, min_dwell=3)
    _verify_coach_pin(coach_pin)
    sp = (sport or "Hockey")[:40]
    ht = (home_team or "").strip()[:60]
    lay = frappe.db.get_value("Sport Discipline", sp, "scoreboard_layout") if frappe.db.exists("DocType", "Sport Discipline") else ""
    is_track_sp = ("Track" in (lay or "")) or (sp in ("Athletics", "Swimming"))
    at = (away_team or ("Track Final" if is_track_sp else "")).strip()[:60]
    if not ht or not at:
        frappe.throw("Enter the Event / Home Team and Away Team / Division.")

    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        meta = frappe.get_meta("Sports Match Result")
        payload = {
            "doctype": "Sports Match Result",
            "sport": sp,
            "age_group": (age_group or "").strip()[:40] or None,
            "match_date": today(),
            "home_team": ht,
            "away_team": at,
            "home_score": cint(home_score),
            "away_score": cint(away_score),
            "highlights": (highlights or "").strip()[:240],
        }
        if meta.has_field("match_period") and (match_period or "").strip():
            payload["match_period"] = match_period.strip()[:40]
        if meta.has_field("home_wickets"):
            payload["home_wickets"] = cint(home_wickets)
        if meta.has_field("home_overs") and (home_overs or "").strip():
            payload["home_overs"] = home_overs.strip()[:20]
        if meta.has_field("away_wickets"):
            payload["away_wickets"] = cint(away_wickets)
        if meta.has_field("away_overs") and (away_overs or "").strip():
            payload["away_overs"] = away_overs.strip()[:20]
        if meta.has_field("target_runs") and (target_runs or "").strip():
            payload["target_runs"] = target_runs.strip()[:60]
        if meta.has_field("lane_results_json") and (lane_results_json or "").strip() not in ("", "[]"):
            payload["lane_results_json"] = lane_results_json.strip()
        doc = frappe.get_doc(payload)
        doc.insert(ignore_permissions=True)
        doc.submit()
        frappe.db.commit()
        return {"ok": 1, "name": doc.name}
    finally:
        if switched:
            frappe.set_user(orig_user)
