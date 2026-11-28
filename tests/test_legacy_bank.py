import shutil
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import pytest
from legacy.bank import Bank, MAX, run_core

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture(scope="module")
def binary(tmp_path_factory):
    if not shutil.which("cobc"): pytest.skip("GnuCOBOL unavailable")
    binary=tmp_path_factory.mktemp("cobol")/"bank-core"
    subprocess.run(["cobc","-x","-free","-o",str(binary),str(ROOT/"legacy/cobol/bank-core.cbl")],check=True,timeout=30)
    return binary

def request(op,txid,amount,source="ACC-1001",target=None):
    payload={"operation":op,"transaction_id":txid,"source_account":source,"currency":"INR","amount_paise":amount}
    if target: payload["target_account"]=target
    return payload

def balances(bank):
    return {a["account_id"]:a["balance_paise"] for a in bank.snapshot()["accounts"]}

def test_seed_and_creation(tmp_path):
    bank=Bank(tmp_path)
    assert balances(bank)=={"ACC-1001":5000000,"ACC-1002":2500000,"ACC-1003":7500000}
    create={"operation":"CREATE","transaction_id":"create-1","source_account":"ACC-1004","currency":"INR","customer_id":"CUS-0004","account_type":"SAVINGS"}
    assert bank.execute(create)["status"]=="OK"
    assert bank.execute(create)["sequence"]==1
    assert balances(Bank(tmp_path))["ACC-1004"]==0
    with pytest.raises(ValueError): bank.execute({**create,"customer_id":"CUS-0005"})

def test_torn_journal(tmp_path):
    bank=Bank(tmp_path)
    bank.snapshot()
    bank.journal.write_bytes(b'{"partial":')
    with pytest.raises(RuntimeError,match="incomplete"): bank.snapshot()

def test_core_boundaries(binary):
    assert run_core(binary,"INTEREST",999999,0,0)==("OK",1029998,0)
    assert run_core(binary,"INTEREST",1000000,0,0)==("OK",1050000,0)
    assert run_core(binary,"DEPOSIT",MAX,0,1)==("BALANCE_OVERFLOW",MAX,0)
    assert run_core(binary,"TRANSFER",100,MAX,1)==("BALANCE_OVERFLOW",100,MAX)
    assert run_core(binary,"WITHDRAW",100,0,101)==("INSUFFICIENT_FUNDS",100,0)
    assert run_core(binary,"DEPOSIT",100,0,0)==("INVALID_AMOUNT",100,0)

def test_transactions_restart_and_retry(tmp_path,binary):
    bank=Bank(tmp_path,binary)
    total=sum(balances(bank).values())
    tx=request("TRANSFER","t-1",1000000,target="ACC-1002")
    result=bank.execute(tx)
    assert result["status"]=="OK"
    assert bank.execute(tx)==result
    restarted=Bank(tmp_path,binary)
    assert balances(restarted)=={"ACC-1001":4000000,"ACC-1002":3500000,"ACC-1003":7500000}
    assert sum(balances(restarted).values())==total
    assert restarted.execute(request("DEPOSIT","t-2",500))["status"]=="OK"
    assert restarted.execute(request("WITHDRAW","t-3",200))["status"]=="OK"
    assert restarted.execute(request("WITHDRAW","t-4",MAX))["status"]=="INSUFFICIENT_FUNDS"
    assert balances(restarted)["ACC-1001"]==4000300
    assert len(restarted.history())==4

def test_concurrent_withdrawals(tmp_path,binary):
    bank=Bank(tmp_path,binary)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda i:bank.execute(request("WITHDRAW",f"w-{i}",4000000)),range(2)))
    assert sorted(r["status"] for r in results)==["INSUFFICIENT_FUNDS","OK"]
    assert balances(bank)["ACC-1001"]==1000000

def test_hash_tamper(tmp_path):
    bank=Bank(tmp_path)
    bank.execute({"operation":"CREATE","transaction_id":"create-1","source_account":"ACC-1004","currency":"INR","customer_id":"CUS-0004","account_type":"SAVINGS"})
    bank.journal.write_bytes(bank.journal.read_bytes().replace(b"CUS-0004",b"CUS-0005"))
    with pytest.raises(RuntimeError,match="integrity"): bank.snapshot()
