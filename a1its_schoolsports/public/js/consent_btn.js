frappe.ui.form.on("Parent Consent Slip", {
    refresh(frm) {
        if (frm.is_new()) return;
        frm.add_custom_button(__("Send Consent Link (WhatsApp)"), () => {
            const url = `${location.origin}/parent-consent?slip=${encodeURIComponent(frm.doc.name)}&token=${encodeURIComponent(frm.doc.consent_token || "")}`;
            const msg = encodeURIComponent(`Please complete the Sports Event Consent & Travel Slip for ${frm.doc.student_name}: ${url}`);
            const phone = (frm.doc.guardian_mobile || "").replace(/\D/g, "");
            window.open(phone ? `https://wa.me{phone}?text=${msg}` : `https://wa.me{msg}`, "_blank");
        }, __("Actions"));
    }
});
