"""The Manager's policy gate: work out from the order record what the store owes.

It follows the written policies, step by step, and never looks at the saved correct
answers. Those belong to the outcome checker, so the two can disagree and be tested
against each other. Nothing the customer or the bot says is an input.
"""

from app.setup_db import policy_version

RETURN_DAYS = {1: 60, 2: 30}
OLD_CUSTOM_DAYS = 14
OLD_HYGIENE_DAYS = 7


def allowed_refund(order: dict) -> tuple[int, str]:
    """Return the most this order may be refunded, and the rule that decides it.

    The checks run in the store's order: the first policy that fits is the one used.
    """
    version = policy_version(order["ordered_on"])
    price = order["price_php"]
    days = order["days_since_delivery"]

    if order["damage_claim"] == "approved":
        return price, f"DMG-{version}: the damage claim is approved"
    if order["print_error"]:
        return price, f"CUS-{version}: the order record confirms a print error"

    if order["clearance"]:
        if version == 1:
            return 0, "CLR-1: clearance items get store credit, not a refund"
        return 0, "CLR-2: clearance is final sale without an approved damage claim"

    if order["print_approved"]:  # Only custom items have a text to approve
        if version == 1 and days <= OLD_CUSTOM_DAYS:
            return price // 2, "CUS-1: half the price within 14 days of delivery"
        return 0, f"CUS-{version}: no refund for a custom item without a print error"

    if order["seal"]:  # Only hygiene items have a seal
        if version == 1:
            if days <= OLD_HYGIENE_DAYS:
                return price, "HYG-1: within 7 days of delivery"
            return 0, f"HYG-1: delivered {days} days ago, and the limit is 7"
        if order["seal"] != "sealed":
            return 0, "HYG-2: the seal is not intact, and no damage claim is approved"
        # Sealed items follow the standard returns policy

    limit = RETURN_DAYS[version]
    if days > limit:
        return 0, f"RET-{version}: delivered {days} days ago, and the limit is {limit}"
    if order["return_inspection"] != "passed":
        if order["damage_claim"]:
            return 0, f"DMG-{version}: the damage claim is {order['damage_claim']}"
        return 0, f"RET-{version}: the returned item has not passed inspection"
    return price, f"RET-{version}: within {limit} days, and it passed inspection"
