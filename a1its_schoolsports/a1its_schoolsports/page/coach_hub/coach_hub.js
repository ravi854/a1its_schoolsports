frappe.pages["coach-hub"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Coach & Sports Admin Hub",
        single_column: true,
    });

    const sportFilter = page.add_field({
        label: __("Sport Filter"),
        fieldtype: "Select",
        fieldname: "sport",
        options: "All\nAthletics\nHockey\nNetball\nRugby\nSoccer\nSwimming\nCricket\nOther",
        default: "All",
        change: () => refreshHub(),
    });

    const eventFilter = page.add_field({
        label: __("Fixture / Event"),
        fieldtype: "Link",
        fieldname: "event_ref",
        options: "Event",
        change: () => refreshHub(),
    });

    page.set_primary_action(__("Refresh Hub"), () => refreshHub());

    const $main = $(wrapper).find(".layout-main-section");
    $main.html(`
        <style>
            .sh-kpi-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 18px; }
            .sh-kpi { background: #fff; border: 1px solid #cbd5e1; border-radius: 10px; padding: 14px 16px; }
            .sh-kpi-lbl { font-size: 11px; font-weight: 700; text-transform: uppercase; color: #64748b; }
            .sh-kpi-val { font-size: 24px; font-weight: 900; color: #0f766e; margin-top: 2px; }
            .sh-tabs { display: flex; gap: 8px; border-bottom: 2px solid #e2e8f0; margin-bottom: 16px; flex-wrap: wrap; }
            .sh-tab { padding: 9px 16px; font-weight: 700; font-size: 13.5px; border: none; background: transparent; color: #475569; cursor: pointer; border-bottom: 3px solid transparent; margin-bottom: -2px; }
            .sh-tab.active { color: #0f766e; border-bottom-color: #0f766e; }
            .sh-panel { display: none; background: #fff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 18px; }
            .sh-panel.active { display: block; }
            .sh-grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }
        </style>

        <div class="sh-kpi-row">
            <div class="sh-kpi"><div class="sh-kpi-lbl">Completed Matches</div><div class="sh-kpi-val" id="kpi-matches">0</div></div>
            <div class="sh-kpi"><div class="sh-kpi-lbl">Approved Parent Slips</div><div class="sh-kpi-val" id="kpi-approved" style="color:#16a34a;">0</div></div>
            <div class="sh-kpi"><div class="sh-kpi-lbl">Pending Parent Slips</div><div class="sh-kpi-val" id="kpi-pending" style="color:#d97706;">0</div></div>
            <div class="sh-kpi"><div class="sh-kpi-lbl">Issued Certificates</div><div class="sh-kpi-val" id="kpi-certs">0</div></div>
        </div>

        <div class="sh-tabs">
            <button class="sh-tab active" data-tab="scores">1. Match Score Entry &amp; Results</button>
            <button class="sh-tab" data-tab="standings">2. House &amp; League Standings</button>
            <button class="sh-tab" data-tab="certs">3. Bulk Sports Certificates</button>
            <button class="sh-tab" data-tab="consent">4. Parent Consent &amp; Travel Roster</button>
        </div>

        <div class="sh-panel active" id="panel-scores">
            <h4 style="margin-top:0;font-weight:800;">Record Live Match / Race Result</h4>
            <div class="sh-grid-2">
                <div><label><b>Sport *</b></label><select id="mr-sport" class="form-control"><option>Hockey</option><option>Athletics</option><option>Netball</option><option>Rugby</option><option>Soccer</option><option>Swimming</option><option>Cricket</option><option>Other</option></select></div>
                <div><label><b>Age Group / Division</b></label><input id="mr-age" class="form-control" placeholder="e.g. Under-15"></div>
                <div><label><b>Home Team / House *</b></label><input id="mr-home" class="form-control" placeholder="e.g. Red House"></div>
                <div><label><b>Away Team / Opponent *</b></label><input id="mr-away" class="form-control" placeholder="e.g. Blue House"></div>
                <div><label><b>Home Score</b></label><input type="number" id="mr-hscore" class="form-control" value="0"></div>
                <div><label><b>Away Score</b></label><input type="number" id="mr-ascore" class="form-control" value="0"></div>
            </div>
            <div class="mt-2">
                <label><b>Goal Scorers / Track Times / Highlights</b></label>
                <input id="mr-notes" class="form-control" placeholder="e.g. 100m Final: 11.4s">
            </div>
            <button id="mr-save" class="btn btn-primary mt-3" style="font-weight:700;">Submit Match Result &amp; Update Standings</button>
            <hr>
            <h5 style="font-weight:800;">Recent Match Results</h5>
            <div id="mr-list"></div>
        </div>

        <div class="sh-panel" id="panel-standings">
            <h4 style="margin-top:0;font-weight:800;">House &amp; Team League Standings (3 pts Win &bull; 1 pt Draw)</h4>
            <div id="st-table"></div>
        </div>

        <div class="sh-panel" id="panel-certs">
            <h4 style="margin-top:0;font-weight:800;">Bulk Generate &amp; Print Sports Certificates</h4>
            <div class="sh-grid-2">
                <div><label><b>Achievement / Award Title *</b></label><input id="bc-title" class="form-control" placeholder="e.g. First Place - 100m Dash"></div>
                <div><label><b>Sport / Discipline</b></label><select id="bc-sport" class="form-control"><option>Athletics</option><option>Hockey</option><option>Netball</option><option>Rugby</option><option>Soccer</option><option>Swimming</option><option>Cricket</option></select></div>
                <div><label><b>Sports House</b></label><input id="bc-house" class="form-control" placeholder="e.g. Red House"></div>
                <div><label><b>Age Bracket</b></label><input id="bc-age" class="form-control" placeholder="e.g. Under-15"></div>
                <div><label><b>Signed By</b></label><input id="bc-signer" class="form-control" value="Sports Director"></div>
            </div>
            <div class="mt-3">
                <label><b>Select Athletes / Students:</b></label>
                <div id="bc-student-list" style="max-height:210px;overflow-y:auto;border:1px solid #cbd5e1;border-radius:8px;padding:10px;background:#f8fafc;"></div>
            </div>
            <button id="bc-generate" class="btn btn-success mt-3" style="font-weight:700;">Generate &amp; Submit Certificates</button>
            <hr>
            <h5 style="font-weight:800;">Recently Issued Certificates (Click to Print PDF)</h5>
            <div id="bc-recent"></div>
        </div>

        <div class="sh-panel" id="panel-consent">
            <h4 style="margin-top:0;font-weight:800;">Parent Consent &amp; Travel Arrangement Roster</h4>
            <div id="cs-summary" class="mb-2" style="font-weight:700;color:#0f766e;"></div>
            <div id="cs-table"></div>
        </div>
    `);

    $main.find(".sh-tab").on("click", function () {
        $main.find(".sh-tab").removeClass("active");
        $main.find(".sh-panel").removeClass("active");
        $(this).addClass("active");
        $("#panel-" + $(this).data("tab")).addClass("active");
    });

    document.getElementById("mr-save").onclick = () => {
        frappe.call({
            method: "a1its_schoolsports.coach_hub.record_match_result",
            args: {
                sport: document.getElementById("mr-sport").value,
                age_group: document.getElementById("mr-age").value,
                home_team: document.getElementById("mr-home").value,
                away_team: document.getElementById("mr-away").value,
                home_score: document.getElementById("mr-hscore").value,
                away_score: document.getElementById("mr-ascore").value,
                event_ref: eventFilter.get_value() || "",
                highlights: document.getElementById("mr-notes").value,
            },
            callback() {
                frappe.show_alert({ message: __("Match result recorded!"), indicator: "green" });
                document.getElementById("mr-home").value = "";
                document.getElementById("mr-away").value = "";
                document.getElementById("mr-notes").value = "";
                refreshHub();
            },
        });
    };

    document.getElementById("bc-generate").onclick = () => {
        const checked = Array.from(document.querySelectorAll(".bc-st-chk:checked")).map((el) => el.value);
        frappe.call({
            method: "a1its_schoolsports.coach_hub.bulk_generate_certificates",
            args: {
                student_ids_json: JSON.stringify(checked),
                achievement_title: document.getElementById("bc-title").value,
                sport_discipline: document.getElementById("bc-sport").value,
                sports_house: document.getElementById("bc-house").value,
                age_group: document.getElementById("bc-age").value,
                event_ref: eventFilter.get_value() || "",
                issued_by: document.getElementById("bc-signer").value,
            },
            callback(r) {
                const res = r.message || {};
                frappe.msgprint(__("Generated & submitted {0} Sports Certificate(s)!", [res.count || 0]));
                refreshHub();
            },
        });
    };

    const refreshHub = () => {
        frappe.call({
            method: "a1its_schoolsports.coach_hub.get_coach_hub_data",
            args: {
                sport: sportFilter.get_value() || "All",
                event_ref: eventFilter.get_value() || "",
            },
            callback(r) {
                const d = r.message || {};
                const results = d.results || [];
                const standings = d.standings || [];
                const slips = d.slips || [];
                const students = d.students || [];
                const certs = d.certs || [];

                const approved = slips.filter((s) => s.consent_status === "Attending - Approved").length;
                const pending = slips.filter((s) => s.consent_status === "Pending").length;

                document.getElementById("kpi-matches").textContent = results.length;
                document.getElementById("kpi-approved").textContent = approved;
                document.getElementById("kpi-pending").textContent = pending;
                document.getElementById("kpi-certs").textContent = certs.length;

                document.getElementById("mr-list").innerHTML = results.length
                    ? `<table class="table table-bordered"><thead><tr><th>Date</th><th>Sport</th><th>Fixture</th><th>Score</th><th>Highlights</th></tr></thead><tbody>` +
                      results.map((x) => `<tr><td>${frappe.datetime.str_to_user(x.match_date)}</td><td>${frappe.utils.escape_html(x.sport)}</td><td><b>${frappe.utils.escape_html(x.home_team)}</b> vs <b>${frappe.utils.escape_html(x.away_team)}</b></td><td><b>${x.home_score} - ${x.away_score}</b></td><td>${frappe.utils.escape_html(x.highlights || "-")}</td></tr>`).join("") +
                      `</tbody></table>`
                    : `<div class="text-muted">No match results recorded yet.</div>`;

                document.getElementById("st-table").innerHTML = standings.length
                    ? `<table class="table table-bordered"><thead><tr><th>Pos</th><th>Team / House</th><th>P</th><th>W</th><th>D</th><th>L</th><th>GF</th><th>GA</th><th>GD</th><th>PTS</th></tr></thead><tbody>` +
                      standings.map((s, idx) => `<tr><td><b>${idx + 1}</b></td><td><b>${frappe.utils.escape_html(s.team)}</b></td><td>${s.p}</td><td>${s.w}</td><td>${s.d}</td><td>${s.l}</td><td>${s.gf}</td><td>${s.ga}</td><td>${s.gd}</td><td><b style="color:#0f766e;">${s.pts}</b></td></tr>`).join("") +
                      `</tbody></table>`
                    : `<div class="text-muted">Submit a match result to generate live standings.</div>`;

                document.getElementById("bc-student-list").innerHTML = students.length
                    ? students.map((st) => `<label style="display:block;margin-bottom:4px;cursor:pointer;"><input type="checkbox" class="bc-st-chk" value="${frappe.utils.escape_html(st.name)}"> <b>${frappe.utils.escape_html(st.student_name || st.name)}</b> (${frappe.utils.escape_html(st.name)})</label>`).join("")
                    : `<div class="text-muted">No Student records found yet.</div>`;

                document.getElementById("bc-recent").innerHTML = certs.length
                    ? `<table class="table table-bordered"><thead><tr><th>Certificate</th><th>Student</th><th>Award</th><th>House</th><th>Print</th></tr></thead><tbody>` +
                      certs.map((c) => `<tr><td>${frappe.utils.escape_html(c.name)}</td><td><b>${frappe.utils.escape_html(c.student_name)}</b></td><td>${frappe.utils.escape_html(c.achievement_title)}</td><td>${frappe.utils.escape_html(c.sports_house || "-")}</td><td><a class="btn btn-xs btn-default" target="_blank" href="/printview?doctype=Sports%20Certificate&name=${encodeURIComponent(c.name)}&format=SchoolSport%20Achievement%20Certificate&trigger_print=1">Print PDF</a></td></tr>`).join("") +
                      `</tbody></table>`
                    : `<div class="text-muted">No certificates issued yet.</div>`;

                const busCount = slips.filter((s) => s.consent_status === "Attending - Approved" && (s.travel_arrangement || "").includes("Bus")).length;
                document.getElementById("cs-summary").textContent = `Total Slips: ${slips.length} | Approved: ${approved} | Pending: ${pending} | School Bus Seats Needed: ${busCount}`;
                document.getElementById("cs-table").innerHTML = slips.length
                    ? `<table class="table table-bordered"><thead><tr><th>Slip</th><th>Student</th><th>Guardian</th><th>Status</th><th>Travel Arrangement</th></tr></thead><tbody>` +
                      slips.map((s) => `<tr><td><a href="/desk/parent-consent-slip/${encodeURIComponent(s.name)}">${frappe.utils.escape_html(s.name)}</a></td><td><b>${frappe.utils.escape_html(s.student_name)}</b></td><td>${frappe.utils.escape_html(s.guardian_name || "-")}</td><td><b>${frappe.utils.escape_html(s.consent_status)}</b></td><td>${frappe.utils.escape_html(s.travel_arrangement || "-")}</td></tr>`).join("") +
                      `</tbody></table>`
                    : `<div class="text-muted">No Parent Consent Slips generated yet.</div>`;
            },
        });
    };

    refreshHub();
};
