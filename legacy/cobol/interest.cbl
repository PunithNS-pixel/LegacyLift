       >>SOURCE FORMAT FREE
identification division.
program-id. INTEREST-CALC.
data division.
working-storage section.
01 balance-paise pic 9(12).
01 interest-paise pic 9(12).
procedure division.
    accept balance-paise
    if balance-paise >= 1000000
        compute interest-paise = balance-paise * 5 / 100
    else
        compute interest-paise = balance-paise * 3 / 100
    end-if
    display interest-paise
    stop run.
