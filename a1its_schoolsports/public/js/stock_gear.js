frappe.ui.form.on("Stock Entry", {
    refresh(frm) {
        if (!frm.fields_dict.gear_return_status) return;
        if (frm.doc.docstatus === 1) {
            const st = frm.doc.gear_return_status || "Issued Out";
            if (frm.doc.purpose === "Material Issue" && st === "Partially Returned") {
                frm.set_df_property("gear_return_status", "read_only", 0);
                frm.set_df_property("gear_return_status", "options", ["Partially Returned", "Returned Complete", "Damaged / Lost"]);
            } else {
                frm.set_df_property("gear_return_status", "read_only", 1);
            }
        } else {
            frm.set_df_property("gear_return_status", "read_only", 0);
            frm.set_df_property("gear_return_status", "options", ["Issued Out", "Partially Returned", "Returned Complete", "Damaged / Lost"]);
        }
        if (frm.is_new()) return;
        if (!frm.doc.issued_to_coach && !frm.doc.sports_event_ref) return;

        const hasStoreSig = Boolean(frm.doc.store_incharge_signature);
        const hasCoachSig = Boolean(frm.doc.coach_teacher_signature);
        if (!hasStoreSig || !hasCoachSig) {
            const missingLabel = (!hasStoreSig && !hasCoachSig)
                ? __("Digital Handover & E-Sign (/gear-sign)")
                : (!hasCoachSig ? __("Get Missing Coach/Teacher Signature (/gear-sign)") : __("Get Missing Store Signature (/gear-sign)"));
            frm.add_custom_button(missingLabel, () => {
                frappe.call({
                    method: "a1its_schoolsports.www.gear_sign.get_gear_sign_link",
                    args: { stock_entry: frm.doc.name },
                    callback(r) { if (r.message && r.message.url) window.open(r.message.url, "_blank"); }
                });
            }, __("SchoolSport"));
        }

        frm.add_custom_button(__("Print Inspection & Signature Sheet"), () => {
            window.open(`/printview?doctype=Stock%20Entry&name=${encodeURIComponent(frm.doc.name)}&format=Sports%20Gear%20Issue%20%26%20Return%20Handover%20Sheet&trigger_print=1`, "_blank");
        }, __("SchoolSport"));

        const curSt = frm.doc.gear_return_status || "Issued Out";
        if (frm.doc.docstatus === 1 && frm.doc.purpose === "Material Issue" && curSt !== "Returned Complete" && curSt !== "Damaged / Lost") {
            frm.add_custom_button(__("Return Sports Gear (Material Receipt)"), () => {
                frappe.db.get_value("Stock Entry", frm.doc.name, "gear_return_status").then((r) => {
                    const liveSt = (r && r.message && r.message.gear_return_status) || "Issued Out";
                    if (liveSt === "Returned Complete" || liveSt === "Damaged / Lost") {
                        frappe.msgprint(__("This Material Issue is already marked {0} and cannot be returned again.", [liveSt]));
                        frm.reload_doc();
                        return;
                    }
                    frappe.model.with_doctype("Stock Entry", () => {
                        const ret = frappe.model.get_new_doc("Stock Entry");
                        ret.company = frm.doc.company;
                        ret.stock_entry_type = "Material Receipt";
                        ret.purpose = "Material Receipt";
                        ret.issued_to_coach = frm.doc.issued_to_coach;
                        ret.sports_event_ref = frm.doc.sports_event_ref;
                        ret.gear_return_status = "Returned Complete";
                        ret.remarks = `Return of Sports Gear from ${frm.doc.name}`;
                        (frm.doc.items || []).forEach((it) => {
                            const row = frappe.model.add_child(ret, "items");
                            row.item_code = it.item_code;
                            row.item_name = it.item_name;
                            row.description = it.description;
                            row.qty = it.qty;
                            row.uom = it.uom || it.stock_uom || "Nos";
                            row.stock_uom = it.stock_uom || it.uom || "Nos";
                            row.conversion_factor = it.conversion_factor || 1;
                            row.transfer_qty = it.transfer_qty || it.qty;
                            row.t_warehouse = it.s_warehouse;
                            row.basic_rate = it.basic_rate;
                        });
                        frappe.set_route("Form", "Stock Entry", ret.name);
                    });
                });
            }, __("SchoolSport"));
        }
    }
});
