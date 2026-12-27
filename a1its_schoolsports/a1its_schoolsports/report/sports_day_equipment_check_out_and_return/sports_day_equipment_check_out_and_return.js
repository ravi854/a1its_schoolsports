frappe.query_reports["Sports Day Equipment Check-Out and Return"] = {
    filters: [
        { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -3), reqd: 1 },
        { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
        { fieldname: "sports_event_ref", label: __("Sports Day / Event"), fieldtype: "Link", options: "Event" },
        { fieldname: "gear_return_status", label: __("Return Status"), fieldtype: "Select", options: "\nIssued Out\nPartially Returned\nReturned Complete\nDamaged / Lost" },
    ],
    formatter(value, row, column, data, default_formatter) {
        value = default_formatter(value, row, column, data);
        if (!data) return value;
        if (column.fieldname === "purpose") {
            if (data.purpose === "Material Issue") return `<span style="background:#fef3c7;color:#92400e;border:1px solid #fcd34d;padding:2px 8px;border-radius:12px;font-weight:700;font-size:11.5px;">&#8599; Material Issue</span>`;
            if (data.purpose === "Material Receipt") return `<span style="background:#e0f2fe;color:#075985;border:1px solid #7dd3fc;padding:2px 8px;border-radius:12px;font-weight:700;font-size:11.5px;">&#8601; Material Receipt</span>`;
        }
        if (column.fieldname === "gear_return_status") {
            const st = data.gear_return_status || "";
            if (st === "Issued Out") return `<span style="background:#fee2e2;color:#991b1b;border:1px solid #fca5a5;padding:2px 8px;border-radius:12px;font-weight:700;font-size:11.5px;">Issued Out</span>`;
            if (st === "Partially Returned") return `<span style="background:#ffedd5;color:#9a3412;border:1px solid #fdba74;padding:2px 8px;border-radius:12px;font-weight:700;font-size:11.5px;">Partially Returned</span>`;
            if (st === "Returned Complete") return `<span style="background:#dcfce7;color:#166534;border:1px solid #86efac;padding:2px 8px;border-radius:12px;font-weight:700;font-size:11.5px;">&#10003; Returned Complete</span>`;
            if (st === "Returned to Store") return `<span style="background:#f0fdfa;color:#0f766e;border:1px solid #99f6e4;padding:2px 8px;border-radius:12px;font-weight:700;font-size:11.5px;">&#10003; Returned to Store</span>`;
            if (st === "Damaged / Lost") return `<span style="background:#991b1b;color:#ffffff;padding:2px 8px;border-radius:12px;font-weight:700;font-size:11.5px;">Damaged / Lost</span>`;
        }
        return value;
    },
};
