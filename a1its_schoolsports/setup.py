import frappe

def has_app_permission():
    return frappe.session.user and frappe.session.user != "Guest"
