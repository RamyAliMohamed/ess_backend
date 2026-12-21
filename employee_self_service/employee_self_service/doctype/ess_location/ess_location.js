// Copyright (c) 2025, Nesscale Solutions Private Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("ESS Location", {
	refresh(frm) {
		// Fill Latitude / Longitude from where this device is now, so the
		// location is not typed (or picked on a map) by hand.
		frm.add_custom_button(__("Use My Current Location"), () => {
			if (!navigator.geolocation) {
				frappe.msgprint(__("This browser cannot read the location."));
				return;
			}
			frappe.show_alert({ message: __("Reading location..."), indicator: "blue" });
			navigator.geolocation.getCurrentPosition(
				(pos) => {
					frm.set_value("latitude", pos.coords.latitude.toFixed(7));
					frm.set_value("longitude", pos.coords.longitude.toFixed(7));
					frappe.show_alert({
						message: __("Location set (accuracy about {0} m)", [
							Math.round(pos.coords.accuracy),
						]),
						indicator: "green",
					});
				},
				(err) => frappe.msgprint(err.message || __("Could not read the location.")),
				{ enableHighAccuracy: true, timeout: 20000, maximumAge: 0 }
			);
		});
	},
});
