import json
import pytest
from modernization.retrieval import retrieve
from modernization.llm import proposal,ModelError

FILES={"main.cbl":'PROGRAM-ID. MAIN. CALL "SUB".',"sub.cbl":"PROGRAM-ID. SUB. COMPUTE INTEREST = BALANCE.",
       "notes.cbl":"PROGRAM-ID. NOTES. INTEREST BALANCE.", "other.cbl":"PROGRAM-ID. OTHER."}

def stub(messages):
    assert json.loads(messages[1]["content"])["entry"]=="main.cbl"
    return json.dumps({"python_code":"def interest(x):\n    return x * 5 // 100\n","notes":[],"assumptions":[]}),"test-double"

def test_graph_retrieval():
    result=retrieve(FILES,"main.cbl","INTEREST BALANCE")
    assert set(result["mandatory_paths"])=={"main.cbl","sub.cbl"}
    assert result["optional_matches"][0]["path"]=="notes.cbl"
    assert "other.cbl" not in result["files"]

def test_proposal_is_not_verified():
    result=proposal(FILES,"main.cbl",True,provider=stub)
    assert result["status"]=="unverified" and result["deployment_allowed"] is False
    assert len(result["evidence"]["python_sha256"])==64

def test_consent_and_unresolved():
    with pytest.raises(ValueError,match="consent"): proposal(FILES,"main.cbl",False,provider=stub)
    with pytest.raises(ValueError,match="unresolved"): proposal({"main.cbl":'PROGRAM-ID. MAIN. CALL "MISSING".'},"main.cbl",True,provider=stub)

def test_invalid_model_output():
    with pytest.raises(ModelError): proposal(FILES,"main.cbl",True,provider=lambda _:("not json","test"))
    with pytest.raises(ModelError): proposal(FILES,"main.cbl",True,provider=lambda _:(json.dumps({"python_code":"def !", "notes":[],"assumptions":[]}),"test"))

def test_repair_provenance():
    old="def interest(x): return 0"
    result=proposal(FILES,"main.cbl",True,previous=old,counterexamples=[{"input":1000000,"expected":50000,"actual":0}],provider=stub)
    assert result["evidence"]["previous_python_sha256"]
    assert result["evidence"]["counterexamples_sha256"]

def test_ollama_provider_config(monkeypatch):
    from modernization.llm import provider_config,ConfigurationError
    monkeypatch.setenv("LLM_PROVIDER","ollama")
    monkeypatch.setenv("LLM_CHAT_URL","http://host.docker.internal:11434/v1/chat/completions")
    monkeypatch.setenv("LLM_MODEL","qwen2.5-coder:3b")
    monkeypatch.delenv("LLM_API_KEY",raising=False)
    assert provider_config()[1:]==("qwen2.5-coder:3b",{},True)
    monkeypatch.setenv("LLM_CHAT_URL","http://example.com/v1/chat/completions")
    with pytest.raises(ConfigurationError): provider_config()
    monkeypatch.setenv("LLM_CHAT_URL","http://localhost:11434/v1/chat/completions")
    monkeypatch.setenv("LLM_API_KEY","secret")
    with pytest.raises(ConfigurationError): provider_config()

def test_http_disabled_by_default(monkeypatch):
    from modernization.llm import provider_config,ConfigurationError
    monkeypatch.delenv("LLM_PROVIDER",raising=False)
    monkeypatch.setenv("LLM_CHAT_URL","http://localhost:11434/v1/chat/completions")
    monkeypatch.setenv("LLM_MODEL","qwen2.5-coder:3b")
    with pytest.raises(ConfigurationError): provider_config()
