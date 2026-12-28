frappe.ui.form.on("Event", {
    setup(frm) {
        frm.set_query("reference_doctype", "event_participants", function () {
            return {
                filters: {
                    name: ["in", ["Student", "Contact", "Lead", "Customer", "Supplier", "Employee", "Sales Partner"]]
                }
            };
        });
    },

    default_participant_doctype(frm) {
        const def_dt = frm.doc.default_participant_doctype;
        if (!def_dt) return;
        let updated = false;
        (frm.doc.event_participants || []).forEach((row) => {
            if (!row.reference_doctype) {
                row.reference_doctype = def_dt;
                updated = true;
            }
        });
        if (updated) {
            frm.refresh_field("event_participants");
            frm.dirty();
        }
    },

    refresh(frm) {
        frm.set_query("reference_doctype", "event_participants", function () {
            return {
                filters: {
                    name: ["in", ["Student", "Contact", "Lead", "Customer", "Supplier", "Employee", "Sales Partner"]]
                }
            };
        });

        frm.add_custom_button(__("Add Students"), () => {
            new frappe.ui.form.MultiSelectDialog({
                doctype: "Student",
                target: frm,
                setters: {
                    student_name: null,
                    student_email_id: null,
                },
                add_filters_group: 1,
                get_query() {
                    return { filters: { enabled: 1 } };
                },
                action(selections) {
                    if (!selections || !selections.length) return;
                    const existing = new Set(
                        (frm.doc.event_participants || [])
                            .filter((r) => r.reference_doctype === "Student")
                            .map((r) => r.reference_docname)
                    );
                    let added = 0;
                    selections.forEach((student_id) => {
                        if (!existing.has(student_id)) {
                            const row = frm.add_child("event_participants");
                            row.reference_doctype = "Student";
                            row.reference_docname = student_id;
                            existing.add(student_id);
                            added++;
                        }
                    });
                    frm.refresh_field("event_participants");
                    if (added > 0) {
                        frm.dirty();
                        frappe.show_alert({ message: __("Added {0} Student(s) to Event Participants", [added]), indicator: "green" });
                    }
                    cur_dialog && cur_dialog.hide();
                }
            });
        }, __("Add Participants"));

        if (frm.is_new()) return;

        frm.add_custom_button(__("Capture Venue GPS Location"), () => {
            if (!navigator.geolocation) {
                frappe.msgprint(__("GPS geolocation is not supported on this browser."));
                return;
            }
            frappe.show_alert({ message: __("Reading GPS coordinates..."), indicator: "blue" });
            navigator.geolocation.getCurrentPosition(
                (pos) => {
                    const coords = `${pos.coords.latitude.toFixed(6)}, ${pos.coords.longitude.toFixed(6)}`;
                    frm.set_value("venue_geo", coords);
                    frappe.show_alert({ message: __("Captured GPS: {0}", [coords]), indicator: "green" });
                },
                () => {
                    frappe.msgprint(__("Could not read GPS location. Allow location permission in your browser or enter Lat, Lng manually."));
                },
                { enableHighAccuracy: true, timeout: 10000 }
            );
        }, __("SchoolSport"));

        const q_loc = frm.doc.venue_geo || frm.doc.venue_address || frm.doc.venue_location;
        if (q_loc) {
            frm.add_custom_button(__("Open Venue in Google Maps"), () => {
                window.open("https://google.com" + encodeURIComponent(q_loc), "_blank");
            }, __("SchoolSport"));
        }

        frm.add_custom_button(__("Generate Consent Slips for Squad"), () => {
            frappe.call({
                method: "a1its_schoolsports.roster_sync.generate_event_consent_slips",
                args: { event_name: frm.doc.name },
                freeze: true,
                freeze_message: __("Creating Parent Consent Slips & syncing Event Participants..."),
                callback(r) {
                    const res = r.message || {};
                    frappe.msgprint({
                        title: __("Squad Consent Slips Generated"),
                        indicator: "green",
                        message: __("Created <b>{0}</b> new Parent Consent Slip(s) ({1} already existed).", [res.created || 0, res.skipped || 0])
                    });
                    frm.reload_doc();
                }
            });
        }, __("SchoolSport"));

        frm.add_custom_button(__("Send Consent Slips to All Parents"), () => {
            frappe.call({
                method: "a1its_schoolsports.roster_sync.bulk_send_event_consent_slips",
                args: { event_name: frm.doc.name },
                freeze: true,
                freeze_message: __("Dispatching Email & SMS consent links to all registered parents..."),
                callback(r) {
                    const res = r.message || {};
                    const rows = (res.rows || []).map((w) => `
                        <tr>
                            <td><b>${frappe.utils.escape_html(w.student)}</b></td>
                            <td>${frappe.utils.escape_html(w.guardian)}<br><small class="text-muted">${frappe.utils.escape_html(w.email)} | ${frappe.utils.escape_html(w.mobile)}</small></td>
                            <td><b>${frappe.utils.escape_html(w.status)}</b></td>
                            <td><a class="btn btn-xs btn-success" href="${w.wa_url}" target="_blank">WhatsApp</a></td>
                        </tr>
                    `).join("");

                    frappe.msgprint({
                        title: __("Bulk Parent Consent Dispatch Complete"),
                        indicator: "green",
                        message: `
                            <p>Processed <b>${res.total || 0}</b> participating student(s): queued <b>${res.email_count || 0}</b> personalized Email(s) and <b>${res.sms_count || 0}</b> SMS alert(s).</p>
                            <div style="max-height:320px;overflow-y:auto;">
                                <table class="table table-bordered table-condensed">
                                    <thead><tr><th>Student</th><th>Parent / Guardian</th><th>Status</th><th>WhatsApp</th></tr></thead>
                                    <tbody>${rows}</tbody>
                                </table>
                            </div>
                        `
                    });
                    frm.reload_doc();
                }
            });
        }, __("SchoolSport"));

        frm.add_custom_button(__("Broadcast Weather / Schedule Alert"), () => {
            frappe.prompt(
                [
                    {
                        fieldname: "alert_message",
                        label: __("Weather Delay / Schedule Shift Message"),
                        fieldtype: "Small Text",
                        reqd: 1,
                        default: frm.doc.schedule_alert_note || `Weather / Schedule Update for ${frm.doc.subject}: Start time moved to ${frm.doc.starts_on}.`
                    }
                ],
                (vals) => {
                    frappe.call({
                        method: "a1its_schoolsports.roster_sync.broadcast_event_weather_alert",
                        args: {
                            event_name: frm.doc.name,
                            alert_message: vals.alert_message
                        },
                        freeze: true,
                        freeze_message: __("Sending Email/SMS & preparing WhatsApp parent alerts..."),
                        callback(r) {
                            const res = r.message || {};
                            const rows = (res.wa_links || []).map((w) =>
                                `<tr><td><b>${frappe.utils.escape_html(w.student)}</b></td><td>${frappe.utils.escape_html(w.guardian)} (${frappe.utils.escape_html(w.mobile)})</td><td><a class="btn btn-xs btn-success" href="${w.wa_url}" target="_blank">Send WhatsApp</a></td></tr>`
                            ).join("");

                            frappe.msgprint({
                                title: __("Parent Weather / Schedule Alert Dispatched"),
                                indicator: "orange",
                                message: `
                                    <p><b>Broadcast Summary:</b> Queued <b>${res.email_count || 0}</b> Email(s) and <b>${res.sms_count || 0}</b> SMS alert(s).</p>
                                    ${rows ? `<table class="table table-bordered"><thead><tr><th>Athlete</th><th>Guardian</th><th>1-Tap WhatsApp</th></tr></thead><tbody>${rows}</tbody></table>` : `<div class="text-muted">No guardian mobile numbers found on consent slips.</div>`}
                                `
                            });
                            frm.reload_doc();
                        }
                    });
                },
                __("Broadcast Weather / Schedule Shift to All Parents"),
                __("Send Alert Now")
            );
        }, __("SchoolSport"));
    }
});

frappe.ui.form.on("Event Participants", {
    event_participants_add(frm, cdt, cdn) {
        const def_dt = frm.doc.default_participant_doctype;
        const row = locals[cdt][cdn];
        if (def_dt && row && !row.reference_doctype) {
            frappe.model.set_value(cdt, cdn, "reference_doctype", def_dt);
        }
    }
});
