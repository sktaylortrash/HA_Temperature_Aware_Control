"""Pure switch verification policy."""
def matches(actual: str | None, desired: str) -> bool:
    if desired not in ('on','off'):
        raise ValueError('Expected on or off')
    return actual == desired

def attempt_count(retries: int) -> int:
    if isinstance(retries,bool) or not isinstance(retries,int) or not 0 <= retries <= 5:
        raise ValueError('Retries must be 0 to 5')
    return retries + 1
