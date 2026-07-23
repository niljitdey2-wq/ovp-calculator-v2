"""The two candidate Windmill scripts: login(), price_and_log_order(). Both now take `source`/
`log_base_url` explicitly rather than reading a hardcoded APPS_SCRIPT_URL module constant."""
from .auth.service import verify_login
from .context import load_pricing_context
from .data.source import DataSource
from .order_logging.client import log_order
from .order_logging.payload import build_log_payload, new_instance_id
from .pricing.deal import DealInput
from .pricing.order import price_order


def login(source: DataSource, email: str, password: str) -> dict:
    """Verifies a user against the Credentials sheet. Raises RuntimeError on failure."""
    row = verify_login(source, email, password)
    if row is None:
        raise RuntimeError("Invalid email or password.")
    return row


def price_and_log_order(
    source: DataSource,
    log_base_url: str,
    deal_month: str,
    glid: str,
    deals: list,
    user: str,
    payment_type: str = "Full",
    tds: bool = False,
    cashback: float = 0.0,
    global_proforma: str = "No",
    global_proforma_adj: float = 0.0,
    active_star_count: str = "0",
    active_pref_count: str = "0",
) -> dict:
    """Loads live sheet data, prices a full order, and logs it to the Apps Script backend.

    `deals` may be a list of DealInput instances or plain dicts (see DealInput.from_dict).
    """
    ctx = load_pricing_context(deal_month, source)
    deal_objs = [d if isinstance(d, DealInput) else DealInput.from_dict(d) for d in deals]

    order = price_order(
        ctx, glid, deal_objs,
        payment_type=payment_type, tds=tds, cashback=cashback,
        global_proforma=global_proforma, global_proforma_adj=global_proforma_adj,
        active_star_count=active_star_count, active_pref_count=active_pref_count,
    )

    instance_id = new_instance_id()
    payload = build_log_payload(
        user, instance_id, order["glid"], order["receipt_date"], order["rows"],
        active_star_count, active_pref_count,
    )
    log_order(log_base_url, payload)

    order["instance_id"] = instance_id
    return order
