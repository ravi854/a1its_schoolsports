import json
import frappe
from frappe.utils import cint, flt

no_cache = 1

def get_context(context):
    context.no_cache = 1
    context.school_name = frappe.db.get_single_value("Global Defaults", "default_company") or "A1ITS SchoolSports"

def _parse_lanes(raw):
    if not raw:
        return []
    try:
        rows = json.loads(raw)
        return rows if isinstance(rows, list) else []
    except Exception:
        return []

@frappe.whitelist(allow_guest=True)
def get_scoreboard_data(sport="All"):
    sport = (sport or "All").strip()
    orig_user = frappe.session.user
    switched = orig_user == "Guest"
    if switched:
        frappe.set_user("Administrator")
    try:
        filters = {"docstatus": 1}
        if sport and sport != "All":
            filters["sport"] = sport

        results = []
        standings = []
        if frappe.db.exists("DocType", "Sports Match Result"):
            meta = frappe.get_meta("Sports Match Result")
            fields = ["name", "sport", "age_group", "match_date", "home_team", "away_team", "home_score", "away_score", "highlights", "modified"]
            for opt in ("match_period", "home_wickets", "home_overs", "away_wickets", "away_overs", "target_runs", "lane_results_json"):
                if meta.has_field(opt):
                    fields.append(opt)

            results = frappe.get_all(
                "Sports Match Result",
                filters=filters,
                fields=fields,
                order_by="match_date desc, creation desc",
                limit_page_length=25,
            )

            for r in results:
                r["lanes"] = _parse_lanes(r.get("lane_results_json"))
                # Calculate Cricket Run Rate if overs provided
                if r.get("sport") == "Cricket":
                    try:
                        ov = flt(r.get("home_overs") or 0)
                        r["home_crr"] = round(cint(r.get("home_score")) / ov, 2) if ov > 0 else 0
                    except Exception:
                        r["home_crr"] = 0
                    try:
                        ov2 = flt(r.get("away_overs") or 0)
                        r["away_crr"] = round(cint(r.get("away_score")) / ov2, 2) if ov2 > 0 else 0
                    except Exception:
                        r["away_crr"] = 0

            all_for_table = frappe.get_all(
                "Sports Match Result",
                filters=filters,
                fields=fields,
                limit_page_length=300,
            )

            table = {}
            def _ensure_team(tm):
                return table.setdefault(tm, {"team": tm, "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "gd": 0, "pts": 0})

            for r in all_for_table:
                sp = (r.get("sport") or "").strip()
                lanes = _parse_lanes(r.get("lane_results_json"))

                # Track / Swimming heats award house points directly per lane finisher
                if sp in ("Athletics", "Swimming") and lanes:
                    seen_houses = set()
                    for ln in lanes:
                        hs_name = (ln.get("house") or "").strip()
                        pts_val = cint(ln.get("points") or 0)
                        pos = cint(ln.get("pos") or 0)
                        if not hs_name:
                            continue
                        row = _ensure_team(hs_name)
                        if hs_name not in seen_houses:
                            row["p"] += 1
                            seen_houses.add(hs_name)
                        if pos == 1:
                            row["w"] += 1
                        row["pts"] += pts_val
                    continue

                ht = (r.get("home_team") or "").strip()
                at = (r.get("away_team") or "").strip()
                hs = cint(r.get("home_score"))
                as_ = cint(r.get("away_score"))
                if not ht or not at:
                    continue
                _ensure_team(ht)
                _ensure_team(at)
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

        return {
            "featured": results[0] if results else None,
            "results": results,
            "standings": standings,
        }
    finally:
        if switched:
            frappe.set_user(orig_user)
