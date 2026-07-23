"""POSTs a priced order to the Apps Script backend for audit logging -- replaces log_order.
`base_url` is explicit rather than a hardcoded module constant, required for this to actually
work as a standalone Windmill script (a Windmill main() takes its resource as a parameter)."""
import requests


def log_order(base_url: str, payload: dict, timeout: float = 15.0) -> dict:
    response = requests.post(base_url, json=payload, timeout=timeout)
    result = response.json()
    if result.get("status") != "success":
        raise RuntimeError(result.get("message", "Unknown error logging order"))
    return result
