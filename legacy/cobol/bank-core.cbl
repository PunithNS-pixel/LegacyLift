       >>SOURCE FORMAT FREE
identification division.
program-id. BANK-CORE.
data division.
working-storage section.
01 operation-name pic x(10).
01 source-balance pic 9(12).
01 target-balance pic 9(12).
01 amount-paise pic 9(12).
01 interest-paise pic 9(12).
01 new-source pic 9(13).
01 new-target pic 9(13).
01 result-code pic x(24) value "OK".
procedure division.
    accept operation-name
    accept source-balance
    accept target-balance
    accept amount-paise
    move source-balance to new-source
    move target-balance to new-target
    evaluate operation-name
        when "DEPOSIT"
            if amount-paise = 0
                move "INVALID_AMOUNT" to result-code
            else
                add amount-paise to new-source
            end-if
        when "WITHDRAW"
            if amount-paise = 0
                move "INVALID_AMOUNT" to result-code
            else
                if amount-paise > source-balance
                    move "INSUFFICIENT_FUNDS" to result-code
                else
                    subtract amount-paise from new-source
                end-if
            end-if
        when "TRANSFER"
            if amount-paise = 0
                move "INVALID_AMOUNT" to result-code
            else
                if amount-paise > source-balance
                    move "INSUFFICIENT_FUNDS" to result-code
                else
                    subtract amount-paise from new-source
                    add amount-paise to new-target
                end-if
            end-if
        when "INTEREST"
            if amount-paise not = 0
                move "INVALID_AMOUNT" to result-code
            else
                if source-balance >= 1000000
                    compute interest-paise = source-balance * 5 / 100
                else
                    compute interest-paise = source-balance * 3 / 100
                end-if
                add interest-paise to new-source
            end-if
        when other
            move "INVALID_OPERATION" to result-code
    end-evaluate
    if new-source > 999999999999 or new-target > 999999999999
        move "BALANCE_OVERFLOW" to result-code
    end-if
    if result-code not = "OK"
        move source-balance to new-source
        move target-balance to new-target
    end-if
    display function trim(result-code)
    display new-source
    display new-target
    stop run.
