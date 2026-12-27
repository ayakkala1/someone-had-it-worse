"""US registrations from the 24-bit address an aircraft transmits.

The FAA hands these out in order: N1 is a00001, N99999 is adf7c7. Up to three digits may
be followed by two letters, four digits by one letter or a fifth digit. I and O are unused.
"""
FIRST, LAST = 0xA00001, 0xADF7C7
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
PAIRS = 1 + 24 * 25                             # none, A, AA..AZ, B, ...
SIZES = (101711, 10111, 951, 35)                # numbers that start with one, two, three and four given digits


def _pair(n: int) -> str:
    if n == 0:
        return ""
    a, b = divmod(n - 1, 25)
    return LETTERS[a] + (LETTERS[b - 1] if b else "")


def tail(address: str) -> str:
    """The N-number, or "" for an aircraft registered elsewhere."""
    try:
        n = int(address, 16)
    except ValueError:
        return ""
    if not FIRST <= n <= LAST:
        return ""
    n -= FIRST
    out = "N"
    for place, size in enumerate(SIZES):
        digit, n = divmod(n, size)
        out += str(digit + (place == 0))
        if place < 3:
            if n < PAIRS:
                return out + _pair(n)
            n -= PAIRS
        elif n:
            return out + (LETTERS + "0123456789")[n - 1]
    return out
