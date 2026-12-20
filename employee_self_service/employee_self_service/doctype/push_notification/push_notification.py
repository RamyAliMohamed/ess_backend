# Copyright (c) 2022, Nesscale Solutions Private Limited and contributors
# For license information, please see license.txt

import json

import frappe
from frappe.model.document import Document

from employee_self_service.push import is_push_enabled, send_to_token


class PushNotification(Document):
    """Manual push from the Desk: one user, a list of users, or everyone.

    One System: sent through FCM HTTP v1 (see employee_self_service/push.py)
    instead of pyfcm and the shut-down legacy server key API.
    """

    def after_insert(self):
        if not is_push_enabled():
            return
        frappe.enqueue(
            "employee_self_service.employee_self_service.doctype.push_notification.push_notification.deliver",
            name=self.name,
            queue="short",
            enqueue_after_commit=True,
        )


def _tokens_for(doc):
    filters = [["token", "is", "set"]]
    if doc.send_for == "Single User":
        filters.append(["user", "=", doc.user])
    elif doc.send_for == "Multiple User":
        filters.append(["user", "in", [nu.user for nu in doc.users] or [""]])
    elif doc.send_for != "All User":
        return []
    return frappe.get_all(
        "Employee Device Info", filters=filters, fields=["user", "token"]
    )


def deliver(name):
    doc = frappe.get_doc("Push Notification", name)
    results = []
    for row in _tokens_for(doc):
        try:
            ok, response = send_to_token(
                row.token,
                doc.title,
                doc.message,
                {
                    "notification_type": doc.notification_type,
                    "push_notification": doc.name,
                },
            )
        except Exception:
            ok, response = False, frappe.get_traceback()
        results.append({"user": row.user, "ok": ok, "response": response[:500]})
    doc.db_set("response", json.dumps(results, indent=1), update_modified=False)


def create_push_notification(title, message, send_for, notification_type, user=None):
    push_notification_doc = frappe.new_doc("Push Notification")
    push_notification_doc.title = title
    push_notification_doc.message = message
    push_notification_doc.send_for = send_for
    push_notification_doc.user = user
    push_notification_doc.notification_type = notification_type
    push_notification_doc.save(ignore_permissions=True)
