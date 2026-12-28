import frappe
from frappe.utils import cint

no_cache = 1

def get_context(context):
    context.no_cache = 1
    context.school_name = frappe.db.get_single_value("Global Defaults", "default_company") or "A1ITS SchoolSports"

@frappe.whitelist(allow_guest=True)
def get_scoreboard_data(sport="All"):
    sport = (sport or "All").strip()
    orig_user = frappe.session.user
    frappe.set_user("Administrator")
    try:
        filters = {"docstatus": 1}
        if sport and sport != "All":
            filters["sport"] = sport

        results = []
        standings = []
        if frappe.db.exists("DocType", "Sports Match Result"):
            results = frappe.get_all(
                "Sports Match Result",
                filters=filters,
                fields=[
                    "name",
                    "sport",
                    "age_group",
                    "match_date",
                    "home_team",
                    "away_team",
                    "home_score",
                    "away_score",
                    "highlights",
                    "modified",
                ],
                order_by="match_date desc, creation desc",
                limit_page_length=25,
            )

            all_for_table = frappe.get_all(
                "Sports Match Result",
                filters=filters,
                fields=["home_team", "away_team", "home_score", "away_score"],
                limit_page_length=300,
            )

            table = {}
            for r in all_for_table:
                ht = (r.get("home_team") or "").strip()
                at = (r.get("away_team") or "").strip()
                hs = cint(r.get("home_score"))
                as_ = cint(r.get("away_score"))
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

        upcoming = frappe.get_all(
            "Event",
            filters={"status": ["!=", "Cancelled"]},
            fields=["name", "subject", "starts_on"],
            order_by="starts_on asc",
            limit_page_length=5,
        )

        return {
            "featured": results[0] if results else None,
            "results": results,
            "standings": standings,
            "upcoming": upcoming,
        }
    finally:
        frappe.set_user(orig_user)
