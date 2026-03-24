"""Discount input validation tools."""


def validate_discount(discount_pct: float, min_pct: float, max_pct: float) -> dict:
    """Validate that a discount percentage is within the allowed range.

    Args:
        discount_pct: The discount percentage to validate.
        min_pct: Minimum allowed discount percentage.
        max_pct: Maximum allowed discount percentage.

    Returns:
        Dict with 'valid' (bool) and 'message' (str).
    """
    if discount_pct < min_pct:
        return {
            "valid": False,
            "message": f"Discount {discount_pct}% is below the minimum of {min_pct}%.",
        }
    if discount_pct > max_pct:
        return {
            "valid": False,
            "message": f"Discount {discount_pct}% exceeds the maximum of {max_pct}%.",
        }
    return {
        "valid": True,
        "message": f"Discount {discount_pct}% is valid (range: {min_pct}%-{max_pct}%).",
    }
