import re

MAX_AMOUNT_PAISA = 100_000_000  # PKR 1,000,000
_DECIMAL_PATTERN = re.compile(r"^\d+(?:\.\d{1,2})?$")


def require_valid_paisa(amount_paisa: int) -> int:
    """Validate an integer paisa amount within [1, MAX_AMOUNT_PAISA]."""
    if isinstance(amount_paisa, bool) or not isinstance(amount_paisa, int):
        raise ValueError("Amount must be an integer number of paisa.")
    if amount_paisa < 1 or amount_paisa > MAX_AMOUNT_PAISA:
        raise ValueError(f"Amount must be between 1 and {MAX_AMOUNT_PAISA} paisa.")
    return amount_paisa


def parse_pkr_to_paisa(text: str) -> int:
    """Parse unambiguous PKR decimal text (max 2 fractional digits) into integer paisa."""
    if not isinstance(text, str):
        raise ValueError("Amount must be decimal text.")
    cleaned = text.strip()
    if not _DECIMAL_PATTERN.match(cleaned):
        raise ValueError("Enter a valid positive PKR amount with at most two decimal places.")
    rupees_str, _, frac_str = cleaned.partition(".")
    paisa = int(rupees_str) * 100 + int(frac_str.ljust(2, "0"))
    return require_valid_paisa(paisa)


def format_pkr(paisa: int) -> str:
    """Format integer paisa with comma grouping and omit .00 for whole rupees."""
    if isinstance(paisa, bool) or not isinstance(paisa, int):
        raise ValueError("Paisa must be an integer.")
    sign = "−" if paisa < 0 else ""
    rupees, rem = divmod(abs(paisa), 100)
    if rem == 0:
        return f"{sign}PKR {rupees:,}"
    return f"{sign}PKR {rupees:,}.{rem:02d}"
