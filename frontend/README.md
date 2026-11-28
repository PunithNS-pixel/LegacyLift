# LegacyLift frontend
Workstream: feat/frontend. All files belong to frontend/ only.

## Run (Node.js 20+)
From repository root: cd frontend; npm install; npm run dev.
Open http://localhost:3000. Run npm run typecheck and npm run build before integration.

Entry flow: / → /onboarding → /login → /overview. Ten dashboard modules: /overview, /workspace, /xray, /studio, /twin, /reconciliation, /verification, /reliability, /control, /passport.

## Evidence and integration
The shared TEAM.md specifies that v0.1 analysis/context are synchronous; future verification/report endpoints are not agreed. This UI does not invent endpoints or implement backend functionality. Import local source files and evidence via Workspace. Files and evidence are retained in browser sessionStorage, not transmitted. Do not use confidential source or real banking data. Monaco loads through its default loader and may require network access. Mock mode is off by default, resets on navigation, and is explicitly marked. For final demo leave it off.

Temporary frontend import format (not an agreed backend API): filename ending .evidence.json, e.g.
```json
{"section":"verification","provenance":"Local example; not executed","rows":[{"id":"INT-001","check":"Interest equivalence","status":"pending","detail":"Awaiting solver evidence"}],"logs":[]}
```
Sections: twin, reconciliation, verification, reliability, control. Row statuses pass/fail/pending; optional legacy, modern, detail strings. Optional samples array contains label string and numeric value. All imported evidence remains untrusted; the UI never authorizes migration. Passport exports JSON, not signed certification. Dependency graph is a limited lexical browser preview, not a parser. Studio compares uploaded files without generating or executing code. Future integration must map actual OpenAPI responses to evidence components and implement authorized server-side actions. No backend, shared contracts or other branches modified.

## Acceptance checks
Navigate all ten routes; upload source files; select source/target in Studio; inspect X-Ray nodes; import evidence; filter records; inspect raw details; export passport; confirm mock banner and disabled approval; check mobile navigation. Production integration and browser testing remain required.

## Company assessment and demo access
Assessment is stored in sessionStorage in this browser tab, including incomplete drafts. Login validates form shape only; it does not authenticate anyone. Use fictional credentials. Password and email are not persisted or transmitted. The browser-only entry flag is not a security boundary. Leaving demo removes the entry flag, not the local workspace or assessment. Overview counts local files/imported evidence only; recent activity is a current inventory snapshot, not a timestamped event log.

## Final frontend audit
Source-level checks cover the ten sidebar routes, entry flow, file import feedback (including partial failures), evidence filters and detail inspection, graph empty states, Studio file selection, local session restore and passport download. Evidence row IDs must be non-empty and unique within each bundle; provenance and check names must be non-empty. Mock preview resets on navigation and remains explicitly labelled. No backend calls or real authentication were added. For runtime acceptance: complete onboarding with fictional values, enter demo, upload two source files and an evidence bundle, test a mixed valid/invalid batch, compare files, inspect graph nodes, filter to a status with no matches, open raw evidence, export JSON, reload, leave demo, and repeat at mobile width. Run npm run typecheck and npm run build first. Test Monaco with network available. These are manual acceptance steps, not a claim that browser tests have run.
