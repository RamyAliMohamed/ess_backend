import math

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

from employee_self_service.mobile.v1.api_utils import (
    check_workflow_exists,
    ess_validate,
    exception_handler,
    gen_response,
    get_attachments,
    get_employee_by_user,
    get_ess_settings,
    get_global_defaults,
)


@frappe.whitelist()
@ess_validate(methods=["GET"])
def get_location():
    try:
        emp_data = get_employee_by_user(frappe.session.user, fields=["name", "branch"])
        locations = get_employee_locations(emp_data.get("name"), emp_data.get("branch"))
        return gen_response(200, "ESS Location get successfully", locations)
    except Exception as e:
        return exception_handler(e)


# ---------------------------------------------------------------------------
# Geofencing (One System)
#
# The original mobile app checked the distance itself, the server only handed
# out the locations. The check now also runs on the server in
# create_employee_log, so a modified app or a direct API call cannot skip it.
# It applies only to check-ins made through the mobile API: biometric devices
# and manual Desk entries are not affected.
# ---------------------------------------------------------------------------


def _location_row(name, latitude, longitude, radius):
    lat, lng, rad = flt(latitude), flt(longitude), flt(radius)
    if not (lat or lng):
        return None
    return {
        "name": name,
        "location_name": name,
        "latitude": lat,
        "longitude": lng,
        "radius": rad,
    }


def get_employee_locations(employee, branch=None, date=None):
    """Allowed check-in locations for an employee, per Geofencing Based on."""
    date = getdate(date or today())
    based_on = get_ess_settings().get("geofencing_based_on")
    rows = []

    if based_on == "Branch":
        if not branch and employee:
            branch = frappe.db.get_value("Employee", employee, "branch")
        if branch:
            b = frappe.db.get_value(
                "Branch", branch, ["latitude", "longitude", "radius"], as_dict=True
            )
            if b:
                rows.append(_location_row(branch, b.latitude, b.longitude, b.radius))

    elif based_on == "ESS Location":
        for loc in frappe.get_all(
            "ESS Location Assignment",
            filters=[
                ["from_date", "<=", date],
                ["to_date", ">=", date],
                ["employee", "=", employee],
            ],
            pluck="location",
        ):
            d = frappe.db.get_value(
                "ESS Location",
                loc,
                ["location_name", "latitude", "longitude", "radius"],
                as_dict=True,
            )
            if d:
                rows.append(
                    _location_row(
                        d.location_name or loc, d.latitude, d.longitude, d.radius
                    )
                )

    elif based_on == "Shift" and frappe.db.exists("DocType", "Shift Location"):
        for loc in frappe.get_all(
            "Shift Assignment",
            filters={
                "employee": employee,
                "docstatus": 1,
                "status": "Active",
                "start_date": ["<=", date],
                "shift_location": ["is", "set"],
            },
            or_filters=[["end_date", ">=", date], ["end_date", "is", "not set"]],
            pluck="shift_location",
        ):
            d = frappe.db.get_value(
                "Shift Location",
                loc,
                ["location_name", "latitude", "longitude", "checkin_radius"],
                as_dict=True,
            )
            if d:
                rows.append(
                    _location_row(
                        d.location_name or loc,
                        d.latitude,
                        d.longitude,
                        d.checkin_radius,
                    )
                )

    return [r for r in rows if r]


def distance_in_meters(lat1, lng1, lat2, lng2):
    """Haversine distance."""
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def is_location_validation_on():
    # The setting is "Turn Off Location Validation"
    return not cint(get_ess_settings().get("location_validate"))


def validate_checkin_location(employee, latitude, longitude, is_mocked=False):
    """Throw if the employee is outside every assigned location."""
    if not is_location_validation_on():
        return
    if cint(is_mocked):
        frappe.throw(_("Fake GPS location detected. Turn off mock location apps."))
    lat, lng = flt(latitude), flt(longitude)
    if not (lat or lng):
        frappe.throw(_("Your location is required to check in. Turn on GPS."))

    locations = get_employee_locations(employee)
    if not locations:
        frappe.throw(_("No check-in location is assigned to you. Please contact HR."))

    nearest = None
    for loc in locations:
        dist = distance_in_meters(lat, lng, loc["latitude"], loc["longitude"])
        if loc["radius"] <= 0 or dist <= loc["radius"]:
            return
        if nearest is None or dist - loc["radius"] < nearest[0] - nearest[1]["radius"]:
            nearest = (dist, loc)

    dist, loc = nearest
    frappe.throw(
        _(
            "You are out of your assigned location. You are {0} m away from {1} (allowed {2} m). Your location: {3}, {4}."
        ).format(
            int(round(dist)),
            loc["name"],
            int(loc["radius"]),
            "{:.6f}".format(lat),
            "{:.6f}".format(lng),
        )
    )
