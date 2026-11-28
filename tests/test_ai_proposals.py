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

@pytest.fixture
def local_provider(monkeypatch):
    import httpx
    from modernization import llm
    monkeypatch.setenv("LLM_PROVIDER","ollama")
    monkeypatch.setenv("LLM_CHAT_URL","http://host.docker.internal:11434/v1/chat/completions")
    monkeypatch.setenv("LLM_MODEL","qwen2.5-coder:7b")
    monkeypatch.delenv("LLM_API_KEY",raising=False)
    monkeypatch.setenv("LLM_NUM_CTX","8192")
    monkeypatch.setenv("LLM_NUM_PREDICT","4096")
    original=httpx.Client
    def install(payload,status=200):
        def handler(request):
            assert str(request.url)=="http://host.docker.internal:11434/api/chat"
            body=json.loads(request.content)
            assert body["format"]["required"]==["python_code","notes","assumptions"]
            assert body["options"]["num_ctx"]==8192
            assert body["options"]["num_predict"]==4096
            assert body["stream"] is False
            assert "authorization" not in request.headers
            return httpx.Response(status,json=payload)
        monkeypatch.setattr(llm.httpx,"Client",lambda **kwargs: original(transport=httpx.MockTransport(handler),**kwargs))
    return install

def test_native_ollama_schema(local_provider):
    from modernization.llm import complete
    local_provider({"done":True,"done_reason":"stop","message":{"content":json.dumps({"python_code":"print(1)","notes":[],"assumptions":[]})}})
    artifact=proposal(FILES,"main.cbl",True,provider=complete)
    assert artifact["python_code"]=="print(1)"
    assert artifact["status"]=="unverified"

def test_native_ollama_truncation(local_provider):
    from modernization.llm import complete
    local_provider({"done":True,"done_reason":"length","message":{"content":"partial"}})
    with pytest.raises(ModelError,match="token limit"): complete([])

def test_native_ollama_empty_output(local_provider):
    from modernization.llm import complete
    local_provider({"done":True,"done_reason":"stop","message":{"content":""}})
    with pytest.raises(ModelError,match="no text"): complete([])

def test_native_ollama_http_error(local_provider):
    from modernization.llm import complete
    local_provider({"error":"private provider detail"},500)
    with pytest.raises(ModelError,match="HTTP 500"): complete([])

def test_local_limits(monkeypatch):
    from modernization.llm import local_limits,ConfigurationError
    monkeypatch.setenv("LLM_NUM_CTX","4096")
    monkeypatch.setenv("LLM_NUM_PREDICT","4096")
    with pytest.raises(ConfigurationError): local_limits()

def test_whole_file_budget():
    from modernization.llm import whole_file_limits,ConfigurationError
    assert whole_file_limits([{"content":"x"*1000}],8192,4096)==(8192,4096)
    ctx,out=whole_file_limits([{"content":"x"*9000}],8192,4096)
    assert ctx>=9000+8192+1024 and out==8192 and ctx<=32768
    with pytest.raises(ConfigurationError,match="No file was split"):
        whole_file_limits([{"content":"x"*40000}],8192,4096)
