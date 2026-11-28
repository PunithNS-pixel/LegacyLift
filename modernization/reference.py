"""Handwritten reference, not AI-generated output."""
def interest(balance_paise: int) -> int:
    if type(balance_paise) is not int or not 0 <= balance_paise <= 999999999999:
        raise ValueError('balance outside supported domain')
    return balance_paise * (5 if balance_paise >= 1000000 else 3) // 100
