frappe.ui.form.on("Parent Consent Slip", {
    student(frm) {
        if (!frm.doc.student) return;
        frappe.call({
            method: "a1its_schoolsports.www.parent_consent.fetch_student_guardian_details",
            args: { student_id: frm.doc.student },
            callback(r) {
                const info = r.message || {};
                if (info.guardian_name) frm.set_value("guardian_name", info.guardian_name);
                if (info.guardian_mobile) frm.set_value("guardian_mobile", info.guardian_mobile);
                if (info.guardian_email) frm.set_value("guardian_email", info.guardian_email);
            }
        });
    },

    refresh(frm) {
        if (frm.is_new()) return;

        frm.add_custom_button(__("Open Consent Link"), () => {
            const url = location.origin + "/parent-consent?slip=" + encodeURIComponent(frm.doc.name) + "&token=" + encodeURIComponent(frm.doc.consent_token || "");
            window.open(url, "_blank");
        }, __("Actions"));

        frm.add_custom_button(__("Send Consent Link (WhatsApp)"), () => {
            const url = location.origin + "/parent-consent?slip=" + encodeURIComponent(frm.doc.name) + "&token=" + encodeURIComponent(frm.doc.consent_token || "");
            const msg = encodeURIComponent("Please complete the Sports Event Consent & Travel Slip for " + (frm.doc.student_name || "") + ": " + url);
            let phone = (frm.doc.guardian_mobile || "").replace(/\D/g, "");
            if (phone.startsWith("0") && phone.length === 10) {
                phone = "27" + phone.slice(1);
            }
            const waUrl = phone ? ("https://wa.me" + phone + "?text=" + msg) : ("https://wa.me" + msg);
            window.open(waUrl, "_blank");
        }, __("Actions"));
    }
});
