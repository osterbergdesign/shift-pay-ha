"""Constants for Shift Pay."""

DOMAIN = "shift_pay"
CARD_VERSION = "1.3.0"  # bump with the card so browsers fetch the new file
CARD_URL = "/shift_pay/shift-pay-card.js"
TOTAL_KEY = "__total__"
KIND_KEYS = ("net", "gross", "hours", "net_projected", "net_last_month")


def expected_unique_ids(job_keys: list[str]) -> set[str]:
    """Every entity unique_id the current set of jobs should have."""
    ids = {f"{DOMAIN}_goal_remaining", f"{DOMAIN}_goal_net"}
    ids |= {f"{DOMAIN}_{TOTAL_KEY}_{k}" for k in KIND_KEYS}
    for key in job_keys:
        ids |= {f"{DOMAIN}_{key}_{k}" for k in KIND_KEYS}
        ids.add(f"{DOMAIN}_{key}_shifts_needed")
    return ids
