# Copyright (c) 2025, Nesscale Solutions Private Limited and Contributors
# See license.txt

import frappe
from frappe.tests.utils import FrappeTestCase

from employee_self_service.mobile.v1.ess_location import distance_in_meters


class TestESSLocation(FrappeTestCase):
    def make(self, **kw):
        return frappe.get_doc(
            {"doctype": "ESS Location", "location_name": "_Test Geo", **kw}
        )

    def test_valid_location(self):
        doc = self.make(latitude=" 30.0844509 ", longitude="31.0330473", radius="100")
        doc.validate()
        self.assertEqual(doc.latitude, "30.0844509")

    def test_comma_decimal_is_refused(self):
        doc = self.make(latitude="30,0844509", longitude="31.0330473", radius="100")
        self.assertRaises(frappe.ValidationError, doc.validate)

    def test_out_of_range_is_refused(self):
        doc = self.make(latitude="300.08", longitude="31.03", radius="100")
        self.assertRaises(frappe.ValidationError, doc.validate)

    def test_distance(self):
        # The two points from the field report are about 9.46 km apart.
        d = distance_in_meters(30.0320, 31.1104, 30.0844509, 31.0330473)
        self.assertAlmostEqual(d, 9457, delta=5)
        self.assertLess(
            distance_in_meters(30.0844509, 31.0330473, 30.0845, 31.0331), 15
        )
