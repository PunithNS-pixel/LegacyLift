import pytest
from modern_bank.rules import apply,MAX
from modern_bank.service import validate

@pytest.mark.parametrize("op,a,b,x,expected",[
 ("DEPOSIT",100,0,10,("OK",110,0)),
 ("WITHDRAW",100,0,101,("INSUFFICIENT_FUNDS",100,0)),
 ("TRANSFER",100,50,10,("OK",90,60)),
 ("TRANSFER",100,MAX,1,("BALANCE_OVERFLOW",100,MAX)),
 ("INTEREST",999999,0,0,("OK",1029998,0)),
 ("INTEREST",1000000,0,0,("OK",1050000,0)),
 ("DEPOSIT",100,0,0,("INVALID_AMOUNT",100,0)),
 ("INTEREST",100,0,1,("INVALID_AMOUNT",100,0)),
])
def test_rules(op,a,b,x,expected): assert apply(op,a,b,x)==expected

def test_bad_request():
    with pytest.raises(ValueError): validate({"operation":"DEPOSIT"})

def test_malformed_operation():
    with pytest.raises(ValueError): validate({"operation":[]})
