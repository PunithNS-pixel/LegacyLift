# Modernization engine v0.1
## Run locally
`python -m venv .venv`, activate it, then `pip install -r requirements.txt` and `python -m uvicorn modernization.api:app --reload --port 8090`.
Open http://localhost:8090/docs. Run `python -m pytest -q` from repository root.
Docker: `docker compose up --build -d` then `docker compose exec modernization python -m pytest -q`. The image includes GnuCOBOL. Never execute uploaded code in the API process.
## API
POST /api/analyze with {"files":{"main.cbl":"PROGRAM-ID. MAIN. CALL \"SUB\".","sub.cbl":"PROGRAM-ID. SUB."}}. POST /api/context with same files and entry "main.cbl". POST /api/reference/interest with {"balance_paise":1000000}.
## Scope
Literal CALL/COPY discovery, cycle-safe dependency closure, SHA-256 source inventory, bounded context, explicit unresolved dependencies, one handwritten reference and one COBOL interest fixture. No actual LLM translation, full parser, vector retrieval, persistent banking system, job queue, verification gate or AWS deployment yet. The API is local development only; use authentication and ingress request limits before exposing it. No user source is sent to a model.
