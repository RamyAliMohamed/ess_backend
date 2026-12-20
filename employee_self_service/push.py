# Copyright (c) 2026, One System
# For license information, please see license.txt
"""
Push notifications through Firebase Cloud Messaging (HTTP v1 API).

The legacy FCM API (server key, used by pyfcm 1.x) was shut down by Google in
2024. HTTP v1 authenticates with a Firebase service account: an admin pastes
the service account JSON into Employee Self Service Settings, and we exchange
it for a short lived OAuth token that is cached in Redis.
"""

import json

import frappe
import requests
from frappe import _
from frappe.utils import cint, strip_html

SETTINGS = "Employee Self Service Settings"
FCM_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
FCM_URL = "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
TOKEN_CACHE_KEY = "ess_fcm_access_token"
ANDROID_CHANNEL_ID = "ess_default"


def is_push_enabled():
    return cint(frappe.db.get_single_value(SETTINGS, "enable_push_notification"))


def _get_service_account():
    settings = frappe.get_single(SETTINGS)
    raw = settings.get_password("firebase_service_account", raise_exception=False)
    if not raw:
        return None
    try:
        info = json.loads(raw)
    except ValueError:
        frappe.throw(_("Firebase Service Account is not valid JSON."))
    if not info.get("project_id") or not info.get("private_key"):
        frappe.throw(
            _("Firebase Service Account JSON is missing project_id or private_key.")
        )
    return info


def _get_access_token(info):
    cached = frappe.cache().get_value(TOKEN_CACHE_KEY)
    if cached and cached.get("project_id") == info["project_id"]:
        return cached["token"]

    from google.auth.transport.requests import Request
    from google.oauth2 import service_account

    creds = service_account.Credentials.from_service_account_info(
        info, scopes=[FCM_SCOPE]
    )
    creds.refresh(Request())
    # Google tokens live for 60 minutes; refresh a little earlier.
    frappe.cache().set_value(
        TOKEN_CACHE_KEY,
        {"token": creds.token, "project_id": info["project_id"]},
        expires_in_sec=50 * 60,
    )
    return creds.token


def _stringify(data):
    # FCM data payload values must be strings.
    return {k: "" if v is None else str(v) for k, v in (data or {}).items()}


def send_to_token(token, title, body, data=None):
    """Send one message. Returns (ok, response_text)."""
    info = _get_service_account()
    if not info:
        return False, "Firebase Service Account is not configured"

    message = {
        "token": token,
        "notification": {
            "title": strip_html(title or "")[:200],
            "body": strip_html(body or "")[:1000],
        },
        "data": _stringify(data),
        "android": {
            "priority": "high",
            "notification": {"channel_id": ANDROID_CHANNEL_ID, "sound": "default"},
        },
        "apns": {"payload": {"aps": {"sound": "default"}}},
    }
    access_token = _get_access_token(info)
    res = requests.post(
        FCM_URL.format(project_id=info["project_id"]),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        data=json.dumps({"message": message}),
        timeout=15,
    )
    if res.status_code == 401:
        # cached access token expired or revoked: retry once with a fresh one
        frappe.cache().delete_value(TOKEN_CACHE_KEY)
        access_token = _get_access_token(info)
        res = requests.post(
            FCM_URL.format(project_id=info["project_id"]),
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json; charset=UTF-8",
            },
            data=json.dumps({"message": message}),
            timeout=15,
        )

    if res.ok:
        return True, res.text

    if _is_dead_token(res):
        _clear_token(token)
    return False, res.text


def _is_dead_token(res):
    try:
        err = res.json().get("error", {})
    except ValueError:
        return False
    codes = {err.get("status")}
    for d in err.get("details") or []:
        codes.add(d.get("errorCode"))
    if res.status_code == 404:
        return True
    # INVALID_ARGUMENT is also returned for bad payloads, only treat it as a
    # dead token when FCM says the registration token is the problem.
    if "UNREGISTERED" in codes:
        return True
    return (
        "INVALID_ARGUMENT" in codes
        and "registration token" in (err.get("message") or "").lower()
    )


def _clear_token(token):
    for name in frappe.get_all(
        "Employee Device Info", filters={"token": token}, pluck="name"
    ):
        frappe.db.set_value("Employee Device Info", name, "token", None)


def get_user_token(user):
    if not user:
        return None
    return frappe.db.get_value("Employee Device Info", {"user": user}, "token")


def send_to_user(user, title, body, data=None):
    token = get_user_token(user)
    if not token:
        return False, "No device token for user"
    return send_to_token(token, title, body, data)


def queue_push_for_log(log_name):
    """Called from ESS Notification Log.after_insert."""
    if not is_push_enabled():
        return
    frappe.enqueue(
        "employee_self_service.push.send_push_for_log",
        log_name=log_name,
        queue="short",
        enqueue_after_commit=True,
    )


def send_push_for_log(log_name):
    log = frappe.get_doc("ESS Notification Log", log_name)
    status, response = "Skipped", ""
    try:
        # Always use the latest token: it may have changed since the log was made.
        token = get_user_token(log.recipient) or log.token
        if not token:
            status, response = "Skipped", "No device token for user"
        else:
            ok, response = send_to_token(
                token,
                log.subject,
                log.message,
                {
                    "notification_log": log.name,
                    "notification_name": log.notification_name,
                    "document_type": log.document_type,
                    "reference_doctype": log.reference_document,
                    "reference_name": log.reference_name,
                    "other_info": log.other_info,
                },
            )
            status = "Sent" if ok else "Failed"
    except Exception:
        status, response = "Failed", frappe.get_traceback()
        frappe.log_error(title="ESS Push Notification Error", message=response)

    frappe.db.set_value(
        "ESS Notification Log",
        log.name,
        {"push_status": status, "push_response": (response or "")[:5000]},
        update_modified=False,
    )


@frappe.whitelist()
def send_test_notification():
    """Button in Employee Self Service Settings: push a test to the current user's phone."""
    frappe.only_for("System Manager")
    token = get_user_token(frappe.session.user)
    if not token:
        frappe.throw(
            _(
                "No device registered for {0}. Log in to the mobile app with this user first."
            ).format(frappe.session.user)
        )
    ok, response = send_to_token(
        token,
        _("Test notification"),
        _("Push notifications are working."),
        {"notification_name": "Test"},
    )
    if not ok:
        frappe.throw(_("FCM returned an error: {0}").format(response))
    return _("Test notification sent.")
