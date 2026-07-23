"""Order-log payload shaping -- replaces new_instance_id/build_log_payload. Still targets today's
v1 Logs sheet/doPost contract (out of scope to change per the plan -- Logs is unchanged for now)."""
import uuid


def new_instance_id() -> str:
    return str(uuid.uuid4())[:8].upper()


def build_log_payload(
    user: str, instance_id: str, glid: str, receipt_date: str, rows: list,
    active_star_count: str, active_pref_count: str,
) -> dict:
    """Builds the {"action": "log_order", ...} payload the Apps Script doPost() expects."""
    deals_payload = []
    for i, r in enumerate(rows):
        deals_payload.append({
            "deal_num": i + 1,
            "receipt_type": r.get("receipt_type", ""),
            "category": r.get("category", ""),
            "service": r.get("service", ""),
            "tenure": r.get("tenure", ""),
            "payment_type": r.get("payment_type", ""),
            "tds": r.get("tds", "No"),
            "ldp": r.get("ldp", ""),
            "mrp": r["price"],
            "map": r["map"],
            "cashback": r.get("cashback", ""),
            "note": r.get("note", ""),
            "cat_name": r.get("cat_name", ""),
            "cat_value": r.get("cat_value", ""),
            "cat_dist": r.get("cat_dist", ""),
            "package": r.get("package", ""),
            "last_deal_tenure": r.get("last_deal_tenure", ""),
            "proforma_adj": r.get("proforma_adj", ""),
            "adj_svc_2": r.get("adj_svc_2", ""),
            "adj_svc_3": r.get("adj_svc_3", ""),
            "remarks1": r.get("remarks1", ""),
            "remarks2": r.get("remarks2", ""),
            "remarks3": r.get("remarks3", ""),
        })

    return {
        "action": "log_order",
        "user": user,
        "instance_id": instance_id,
        "glid": glid,
        "receipt_date": receipt_date,
        "active_sl": active_star_count,
        "active_pref": active_pref_count,
        "deals": deals_payload,
    }
