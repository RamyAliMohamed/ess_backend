# Employee Self Service backend — One System edition

Frappe app (ERPNext / HRMS v16) used by the **One System Employee Self Service** mobile app.

This is a modified version of the open-source `employee_self_service` app by
Nesscale Solutions (GPL-3, branch `version-16`). The original copyright notices
and `license.txt` are kept, as GPL-3 requires.

## What One System changed
- **No traffic to Nesscale servers.** Every notification used to be relayed
  (site URL, subject, message, document name, device token) to
  `notification.nesscale.com`. That relay is removed (`ESS Notification Log`).
- Removed the "Contact us" links to `ess.nesscale.app` and the "(Premium)" /
  "Nesscale ESS" texts in settings.
- Removed the Google Maps API key that was hard-coded in the Employee Location
  Tracker page. Put your own key in `site_config.json` as `google_maps_api_key`.
- Removed `order.py` (demo data generator for a "Nesscale ESS" company).
- **Check-in with HR Settings > Allow Geolocation Tracking:** the check-in API
  now also fills the standard `latitude` / `longitude` fields, so HRMS no
  longer rejects mobile check-ins with "Latitude and longitude values are
  required for checking in".
- **Attendance Request "Permission":** the API accepts and returns
  `permission_type` and `permission_duration` when the site has those fields.
- Tasks API: no crash when `filters` is missing ("'NoneType' object has no
  attribute 'append'").

Still calls an outside service: the check-in address lookup uses
OpenStreetMap Nominatim (`events/__init__.py`), sending only the coordinates.

## Install / update on a site
```bash
bench get-app <this repository URL> --branch onesystem-v16
bench --site your-site install-app employee_self_service
bench --site your-site migrate
bench restart
```
If the Nesscale version is already installed on the site, replace the app folder
instead of installing again:
```bash
cd apps/employee_self_service
git remote add onesystem <this repository URL>
git fetch onesystem onesystem-v16
git checkout -B onesystem-v16 onesystem/onesystem-v16
cd ../.. && bench --site your-site migrate && bench build --app employee_self_service && bench restart
```

## License
GPL-3.0, see `license.txt`.
