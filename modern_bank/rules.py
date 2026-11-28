"""Handwritten baseline corresponding to documented legacy banking rules."""
MAX = 999999999999
OPS = {"DEPOSIT", "WITHDRAW", "TRANSFER", "INTEREST"}

def apply(operation, source, target, amount):
    for value in (source,target,amount):
        if type(value) is not int or not 0 <= value <= MAX:
            raise ValueError("invalid monetary domain")
    if operation not in OPS:
        raise ValueError("unsupported operation")
    if (operation == "INTEREST" and amount != 0) or (operation != "INTEREST" and amount == 0):
        return "INVALID_AMOUNT", source, target
    if operation in {"TRANSFER","WITHDRAW"} and amount > source:
        return "INSUFFICIENT_FUNDS", source, target
    a,b=source,target
    if operation == "DEPOSIT": a += amount
    elif operation == "WITHDRAW": a -= amount
    elif operation == "TRANSFER": a -= amount; b += amount
    else: a += source * (5 if source >= 1000000 else 3) // 100
    if a > MAX or b > MAX: return "BALANCE_OVERFLOW",source,target
    return "OK",a,b
