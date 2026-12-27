frappe.ui.form.on("Event", {
    refresh(frm) {
        if (frm.is_new()) return;
        frm.add_custom_button(__("Generate Consent Slips for Squad"), () => {
            frappe.call({
                method: "a1its_schoolsports.roster_sync.generate_event_consent_slips",
                args: { event_name: frm.doc.name },
                freeze: true,
                callback(r) {
                    const res = r.message || {};
                    frappe.msgprint(__("Created <b>{0}</b> new Parent Consent Slip(s).", [res.created || 0]));
                    frm.reload_doc();
                }
            });
        }, __("SchoolSport"));
        frm.add_custom_button(__("Broadcast Weather / Schedule Alert"), () => {
            frappe.prompt([{fieldname: "alert_message", label: __("Weather Delay / Schedule Shift Message"), fieldtype: "Small Text", reqd: 1, default: frm.doc.schedule_alert_note || `Weather / Schedule Update for ${frm.doc.subject}.`}], (vals) => {
                frappe.call({
                    method: "a1its_schoolsports.roster_sync.broadcast_event_weather_alert",
                    args: { event_name: frm.doc.name, alert_message: vals.alert_message },
                    callback(r) {
                        const res = r.message || {};
                        const rows = (res.wa_links || []).map((w) => `<tr><td><b>${frappe.utils.escape_html(w.student)}</b></td><td>${frappe.utils.escape_html(w.guardian)}</td><td><a class="btn btn-xs btn-success" href="${w.wa_url}" target="_blank">Send WhatsApp</a></td></tr>`).join("");
                        frappe.msgprint({title: __("Parent Alert Dispatched"), indicator: "orange", message: `<p>Queued <b>${res.email_count || 0}</b> Email(s) &amp; <b>${res.sms_count || 0}</b> SMS.</p>${rows ? `<table class="table table-bordered"><tbody>${rows}</tbody></table>` : ""}`});
                        frm.reload_doc();
                    }
                });
            }, __("Broadcast Weather / Schedule Shift"), __("Send Alert Now"));
        }, __("SchoolSport"));
    }
});
