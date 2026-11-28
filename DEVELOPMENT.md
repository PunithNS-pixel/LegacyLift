# Modernization engine v0.1
## Run locally
`python -m venv .venv`, activate it, then `pip install -r requirements.txt` and `python -m uvicorn modernization.api:app --reload --port 8090`.
Open http://localhost:8090/docs. Run `python -m pytest -q` from repository root.
Docker: `docker compose up --build -d` then `docker compose exec modernization python -m pytest -q`. The image includes GnuCOBOL. Never execute uploaded code in the API process.
## API
POST /api/analyze with {"files":{"main.cbl":"PROGRAM-ID. MAIN. CALL \"SUB\".","sub.cbl":"PROGRAM-ID. SUB."}}. POST /api/context with same files and entry "main.cbl". POST /api/reference/interest with {"balance_paise":1000000}.
## Scope
Literal CALL/COPY discovery, cycle-safe dependency closure, SHA-256 source inventory, bounded context, explicit unresolved dependencies, one handwritten reference and one COBOL interest fixture. No actual LLM translation, full parser, vector retrieval, persistent banking system, job queue, verification gate or AWS deployment yet. The API is local development only; use authentication and ingress request limits before exposing it. No user source is sent to a model.

## v0.2 — structured analysis and migration planning
- POST /api/parse: {"source":"...COBOL...","path":"interest.cbl"} returns source-linked AST, fields, IF rules, diagnostics and unverified status. Only the documented free-format line-oriented subset is supported.
- POST /api/plan: same payload as /api/analyze; returns SCC migration units, dependency-first waves and propagated review requirements. It uses the existing heuristic dependency inventory, not a complete compiler.
- From root run python -m pytest -v and python -m benchmarks.repository_analysis. Benchmark is synthetic inventory/planning only; report actual measurements separately.
- No execution of arbitrary uploaded source. No proof, LLM, semantic RAG, or deployment automation yet.

## v0.3 — legacy banking demo
See legacy/README.md for operation commands, fixed-width record layout and durable journal protocol. Monetary business logic is executed in COBOL; the trusted Python adapter provides account metadata and storage. The new tests exercise the actual compiled binary when GnuCOBOL is available. The parser is still a limited subset and does not translate this entire program yet.

## v0.4
Modern reference bank and PostgreSQL setup: see modern_bank/README.md. Copy .env.example to .env and replace secrets before Docker Compose. The previous CLI still works; bank API routes require X-Bank-Token. No real data or credentials in git.

## v0.5 — AI translation and repair proposals
POST /api/retrieve, /api/modernize and /api/repair require X-Bank-Token. Retrieve accepts files, entry, optional query. Modernize additionally requires consent_to_send_source=true. Repair also accepts previous_python and counterexamples (list of objects). Configure LLM_CHAT_URL (full HTTPS chat-completions endpoint), LLM_MODEL and LLM_API_KEY in ignored .env. Without a provider, generation fails explicitly. All generated code remains inert and unverified; only syntax is checked. The dependency closure cannot be silently truncated; missing or dynamic dependencies block proposal generation. Optional lexical retrieval is not semantic embeddings or pgvector. The provider can receive entire selected source files and repair evidence, so never send sensitive data without authorization. Model tests use a stub, not a real provider. No automatic execution, deployment or repair loop yet. The modern reference bank is still handwritten and independent of proposals.

## Local Ollama provider (optional)
Install Ollama natively and pull qwen2.5-coder:3b (low-memory) or qwen2.5-coder:7b. For Docker Desktop on macOS/Windows set LLM_PROVIDER=ollama, LLM_CHAT_URL=http://host.docker.internal:11434/v1/chat/completions, LLM_MODEL=qwen2.5-coder:3b, LLM_API_KEY= (empty) in the ignored .env. For native Python use http://127.0.0.1:11434/v1/chat/completions. Restart the modernization service after changing .env. Local HTTP is opt-in, limited to exact local endpoints, does not transmit an API key or use proxies, and does not follow redirects. Keep the Ollama server private; never expose unauthenticated inference publicly. Disable Ollama cloud features if strict offline operation is required. Only use locally downloaded tags. Consent remains mandatory and generated code remains unverified. Start with one small module; the context budget is character-based, not model-token-aware, and actual server context settings determine capacity.

## v0.6 — semantic repository snapshots
PostgreSQL 16 image now includes pgvector; keep existing named volume and credentials. The new checksummed SQL migration creates ll_modern separately from bank. Back up before upgrading. Local Ollama: pull nomic-embed-text and set LLM_EMBED_URL=http://host.docker.internal:11434/api/embed. POST /api/repositories {files,consent:true}; POST /api/repositories/{id}/search {query,consent:true}; POST /api/repositories/{id}/context {entry,query,consent:true}. Exact cosine search on 768-dimensional chunks, no approximate index, bounded 1000 chunks per snapshot. Snapshot content is stored persistently: synthetic data only for this demo, shared token not multi-tenant authorization. Model tag is not weight digest; reindex in a new model version before changing weights. Do not expose publicly. CI uses real pgvector and stub embeddings; actual embedding inference requires local model. Existing synchronous generation remains compatible.
