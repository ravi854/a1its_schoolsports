app_name = "a1its_schoolsports"
app_title = "A1ITS SchoolSports"
app_publisher = "A1ITS"
app_description = "School Sports, Athletics Days, Parent Consent, Gear Handover, Certificates & Tuckshop POS for ERPNext v16"
app_email = "info@a1its.net"
app_license = "mit"

fixtures = [
    {"dt": "Custom Field", "filters": [["module", "=", "A1its Schoolsports"]]},
    {"dt": "Print Format", "filters": [["module", "=", "A1its Schoolsports"]]},
    {"dt": "Workspace", "filters": [["module", "=", "A1its Schoolsports"]]},
    {"dt": "Desktop Icon", "filters": [["app", "=", "a1its_schoolsports"]]},
]

website_route_rules = [
    {"from_route": "/parent-consent", "to_route": "parent_consent"},
    {"from_route": "/schoolsport-mobile", "to_route": "schoolsport_mobile"},
    {"from_route": "/scoreboard", "to_route": "scoreboard"},
    {"from_route": "/gear-sign", "to_route": "gear_sign"},
]

doc_events = {
    "Parent Consent Slip": {
        "before_insert": "a1its_schoolsports.www.parent_consent.assign_slip_token", "after_insert": "a1its_schoolsports.www.parent_consent.assign_slip_token"
    },
    "Stock Entry": {
        "on_submit": "a1its_schoolsports.roster_sync.mark_gear_returned_on_receipt_submit",
        "on_update_after_submit": "a1its_schoolsports.roster_sync.validate_gear_status_after_submit",
    },
}

doctype_js = {
    "Parent Consent Slip": "public/js/consent_btn.js",
    "Event": "public/js/event_consent.js",
    "Stock Entry": "public/js/stock_gear.js",
}

website_route_rules = [
    {"from_route": "/schoolsport-home", "to_route": "schoolsport_home"},
    {"from_route": "/schoolsport", "to_route": "schoolsport_home"},
    {"from_route": "/parent-consent", "to_route": "parent_consent"},
    {"from_route": "/schoolsport-mobile", "to_route": "schoolsport_mobile"},
    {"from_route": "/scoreboard", "to_route": "scoreboard"},
    {"from_route": "/gear-sign", "to_route": "gear_sign"},
]

add_to_apps_screen = [
    {
        "name": "a1its_schoolsports",
        "logo": "/assets/a1its_schoolsports/images/schoolsport_192.png",
        "title": "SchoolSport Hub",
        "route": "/desk/schoolsport-hub",
        "has_permission": "a1its_schoolsports.setup.has_app_permission",
    }
]

doc_events = {
    "Fixture Participant": {
        "before_validate": "a1its_schoolsports.education_bridge.sync_participant_with_education",
    }
}
