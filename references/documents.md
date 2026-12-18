# Jarvis documents

Principles: reader first, outcome first, one page if it can be. Plain language, tables for comparisons, numbered steps for procedures. Every doc states owner, date, status.

## Catalogue (outline per type)

**PRD / feature spec** — Problem · Goals & non-goals · Users & scenarios · Requirements (must/should/could) · Acceptance criteria (Given/When/Then) · UX notes · Metrics · Risks · Open questions.

**SRS / technical design** — Context · Architecture (diagram) · Components & responsibilities · Data model · APIs (endpoints, payloads, errors) · Security · Scalability · Alternatives considered · Rollout & migration · Testing strategy.

**User stories** — "As a <role>, I want <capability>, so that <benefit>" + acceptance criteria + estimate + dependencies.

**Test plan** — Scope · Out of scope · Environments · Test types · Entry/exit criteria · Test cases table (ID, steps, data, expected, priority) · Risks.

**Bug report** — Title (symptom + where) · Env/build · Steps · Expected · Actual · Evidence · Severity/priority · Suspected area.

**RCA (post-incident)** — Summary · Impact (who, how long, how much) · Timeline · Root cause (5 whys) · What went well/poorly · Action items (owner, date). Blameless.

**Release notes** — For users: what's new, what's fixed, what changed (breaking). For internal: migrations, flags, config, rollback plan.

**Proposal / SOW** — Client goal in their words · Proposed solution · Scope (in/out) · Deliverables & milestones · Team · Timeline · Commercials (options) · Assumptions · Risks · Next steps.

**Estimate** — Summary (Man hours · Claude Code hours · saving · confidence) · Task table (task, Man hours likely + range, Claude Code hours, why the difference) · Buffer once on the total · What already exists · Assumptions · Exclusions · Calendar waits.

**Handover / onboarding** — What it is · How to run it · Architecture tour · Key decisions · Gotchas · Contacts · Open work.

**Status report** — RAG status · Done this period · Next · Risks/blockers (with ask) · Decisions needed.

**Client email** — Greeting · One-line acknowledgement · Clear status/answer · What happens next & when · Ask (if any) · Sign-off. Calm, specific, no blame, no jargon.

## Output
- Default to Markdown in the repo (`docs/`) or in chat.
- If the user wants Word/PDF/Google Docs/slides, use the matching skill available in the session.
- Never send or publish a document externally without explicit OK.
