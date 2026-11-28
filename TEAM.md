# Integration contracts v0.1
- Modernization: `feat/modernization-engine` owns `modernization/`, `legacy/` and initially the API.
- Assurance: `feat/assurance-engine` owns `assurance/`; consume shared fixtures and execute source/target independently.
- Frontend: `feat/frontend` owns `frontend/`; consume the API OpenAPI document and clearly marked mock data.
- Data/cloud: `feat/data-cloud` owns `data-migration/`, `infrastructure/`, `evidence/`, `presentation/`.
- Main is stable; develop is integration. Shared contract changes require agreement.
- Monetary values are integer paise. Interest for nonnegative balances is truncated to whole paise: 3% below 1,000,000 paise, 5% otherwise. All fixtures are synthetic.
- v0.1 implements synchronous analysis and context retrieval only. Translation proposals are unverified. Future job IDs, verification and report endpoints must be agreed before implementation; do not display placeholders as real success.
