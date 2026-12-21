import frappe
from frappe.tests import IntegrationTestCase


class TestAttendanceRequestShiftDefault(IntegrationTestCase):
    """A site may give Attendance Request.shift a default (Customize Form,
    user defaults...). A request sent without "shift" picks that default up
    even when it is not the employee's shift; one sent with an empty shift
    keeps it empty so HRMS fills in the employee's own shift."""

    def setUp(self):
        if not frappe.db.exists("Shift Type", "_Test Default Shift"):
            frappe.get_doc(
                {
                    "doctype": "Shift Type",
                    "__newname": "_Test Default Shift",
                    "start_time": "08:00:00",
                    "end_time": "16:00:00",
                }
            ).insert()
        frappe.make_property_setter(
            {
                "doctype": "Attendance Request",
                "fieldname": "shift",
                "property": "default",
                "value": "_Test Default Shift",
                "property_type": "Text",
            }
        )
        frappe.clear_cache(doctype="Attendance Request")
        # new_doc keeps a per-request template of each doctype's defaults
        frappe.local.new_doc_templates.pop("Attendance Request", None)

    def tearDown(self):
        frappe.db.rollback()
        frappe.clear_cache(doctype="Attendance Request")
        # new_doc keeps a per-request template of each doctype's defaults
        frappe.local.new_doc_templates.pop("Attendance Request", None)

    def new(self, **kw):
        doc = frappe.get_doc({"doctype": "Attendance Request", **kw})
        # the first steps of Document.insert()
        doc.set("__islocal", True)
        doc._set_defaults()
        return doc

    def test_missing_shift_gets_site_default(self):
        self.assertEqual(self.new().shift, "_Test Default Shift")

    def test_empty_shift_stays_empty(self):
        self.assertFalse(self.new(shift="").shift)
