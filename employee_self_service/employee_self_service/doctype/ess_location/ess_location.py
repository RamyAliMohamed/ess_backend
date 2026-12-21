# Copyright (c) 2025, Nesscale Solutions Private Limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


def parse_coordinate(value, label, low, high):
    """Latitude / longitude / radius are Data fields: check what was typed.

    A comma used as the decimal mark ("30,0320") would otherwise be read as
    a thousands separator and put the location kilometres away."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        frappe.throw(
            _(
                "{0} must be a number with a dot as decimal mark, e.g. 30.0844509"
            ).format(label)
        )
    if not low <= number <= high:
        frappe.throw(_("{0} must be between {1} and {2}").format(label, low, high))
    return number


class ESSLocation(Document):
    def validate(self):
        lat = parse_coordinate(self.latitude, _("Latitude"), -90, 90)
        lng = parse_coordinate(self.longitude, _("Longitude"), -180, 180)
        if (lat is None) != (lng is None):
            frappe.throw(_("Set both Latitude and Longitude"))
        parse_coordinate(self.radius, _("Radius"), 0, 1000000)
        for field in ("latitude", "longitude", "radius"):
            if self.get(field):
                self.set(field, str(self.get(field)).strip())
