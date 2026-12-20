# Copyright (c) 2024, Nesscale Solutions Private Limited and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class ESSNotificationLog(Document):
    def after_insert(self):
        # One System: the upstream app relayed every notification (site URL,
        # subject, message, document name and device token) to
        # notification.nesscale.com. That relay is removed. Notifications are
        # kept in this log and shown inside the app. Push delivery will go
        # through our own Firebase project (FCM HTTP v1), see push.py.
        from employee_self_service.push import queue_push_for_log

        queue_push_for_log(self.name)
