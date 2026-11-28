identification division.
program-id. interest-calc.

data division.
working-storage section.
01 balance-amount pic 9(8).
01 interest-amount pic 9(8).

procedure division.
    accept balance-amount

    if balance-amount >= 10000
        compute interest-amount =
            balance-amount * 5 / 100
    else
        compute interest-amount =
            balance-amount * 3 / 100
    end-if

    display interest-amount
    stop run.
