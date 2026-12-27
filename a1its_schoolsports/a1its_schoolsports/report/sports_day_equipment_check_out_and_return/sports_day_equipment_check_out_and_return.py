import frappe
from frappe.utils import flt

def execute(filters=None):
    filters = filters or {}
    from_date, to_date = filters.get("from_date"), filters.get("to_date")
    event_ref, ret_status = filters.get("sports_event_ref"), filters.get("gear_return_status")
    columns = [
        {"label": "Stock Entry", "fieldname": "stock_entry", "fieldtype": "Link", "options": "Stock Entry", "width": 150},
        {"label": "Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 105},
        {"label": "Transaction Type", "fieldname": "purpose", "fieldtype": "Data", "width": 140},
        {"label": "Coach / Teacher", "fieldname": "issued_to_coach", "fieldtype": "Data", "width": 175},
        {"label": "Sports Day / Event", "fieldname": "sports_event_ref", "fieldtype": "Link", "options": "Event", "width": 150},
        {"label": "Item Code", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 130},
        {"label": "Equipment / Gear", "fieldname": "item_name", "fieldtype": "Data", "width": 175},
        {"label": "Qty", "fieldname": "qty", "fieldtype": "Float", "precision": 1, "width": 80},
        {"label": "UOM", "fieldname": "uom", "fieldtype": "Data", "width": 70},
        {"label": "Custody / Return Status", "fieldname": "gear_return_status", "fieldtype": "Data", "width": 165},
    ]
    if not frappe.get_meta("Stock Entry").has_field("issued_to_coach"):
        return columns, []
    conditions = ["se.docstatus = 1", "(COALESCE(se.issued_to_coach, '') != '' OR COALESCE(se.sports_event_ref, '') != '')"]
    params = []
    if from_date: conditions.append("se.posting_date >= %s"); params.append(from_date)
    if to_date: conditions.append("se.posting_date <= %s"); params.append(to_date)
    if event_ref: conditions.append("se.sports_event_ref = %s"); params.append(event_ref)
    if ret_status: conditions.append("COALESCE(se.gear_return_status, 'Issued Out') = %s"); params.append(ret_status)
    rows = frappe.db.sql(f"""
        SELECT se.name AS stock_entry, se.posting_date, se.purpose, COALESCE(se.issued_to_coach, '-') AS issued_to_coach,
               se.sports_event_ref, sed.item_code, sed.item_name, sed.qty, sed.uom,
               CASE WHEN se.purpose = 'Material Receipt' THEN 'Returned to Store' ELSE COALESCE(NULLIF(se.gear_return_status, ''), 'Issued Out') END AS gear_return_status
        FROM `tabStock Entry` se INNER JOIN `tabStock Entry Detail` sed ON sed.parent = se.name
        WHERE {" AND ".join(conditions)} ORDER BY se.posting_date DESC, se.name DESC, sed.idx ASC
    """, tuple(params), as_dict=True)
    issued_qty = sum(flt(r.qty) for r in rows if r.purpose == "Material Issue" and r.gear_return_status == "Issued Out")
    returned_qty = sum(flt(r.qty) for r in rows if r.purpose == "Material Issue" and r.gear_return_status == "Returned Complete")
    damaged_qty = sum(flt(r.qty) for r in rows if r.gear_return_status == "Damaged / Lost")
    summary = [
        {"value": len(rows), "label": "Total Gear Movements", "datatype": "Int", "indicator": "Blue"},
        {"value": issued_qty, "label": "Units Still Out With Coaches", "datatype": "Float", "indicator": "Red" if issued_qty > 0 else "Green"},
        {"value": returned_qty, "label": "Issued Units Returned Complete", "datatype": "Float", "indicator": "Green"},
        {"value": damaged_qty, "label": "Damaged / Lost Units", "datatype": "Float", "indicator": "Red" if damaged_qty > 0 else "Green"},
    ]
    return columns, rows, None, None, summary
