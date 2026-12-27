# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## Project Commands

### 1. Environment & Setup
- Start stack: `docker-compose up -d`
- Stop stack: `docker-compose down`
- Docker container names: `divemap_db`, `divemap_backend`, `divemap_frontend`

### 2. Testing Commands
- **Backend Tests (ONLY Approved Method):** `cd backend && ./docker-test-github-actions.sh [tests/test_file.py]` (Never run pytest directly in backend container as it wipes the DB!)
- **Frontend Tests:** `cd frontend && npm test` or `node tests/run_frontend_tests.js`
- **All Tests:** `make test`

### 3. Linting & Formatting Commands
- **Backend Linting (MANDATORY):** ALWAYS run Ruff checks after ANY backend change, just like backend tests:
  - Check: `backend/divemap_venv/bin/ruff check <files>` or `make lint-backend`
  - Auto-fix issues: `backend/divemap_venv/bin/ruff check --fix <files>`
  - Note: `ruff check` is a blocking failure in GitHub Actions CI. `ruff format` is currently non-blocking/advisory in CI.
- **Frontend Linting:** `make lint-frontend` (Outputs errors to `frontend-lint-errors.log`)

---

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## 5. New Top-Level Paths and the PWA Service Worker

Divemap is a PWA: an installed service worker serves the cached React shell for any navigation it does not know about. A new top-level path served outside the SPA (static HTML, pre-rendered pages) therefore renders "Page Not Found" for users running a stale service worker, and those failures never reach the server logs. When adding or changing any top-level path served outside the SPA router:

1. Extend the NavigationRoute denylist in `frontend/src/sw.js` in the SAME pull request that adds the path. This is the actual fix; everything below only reduces exposure.
2. Verify with the service worker active, not just in incognito: load the app, wait for the worker to control the page, then navigate to the new path and confirm the real page renders.
3. Hold external links (cross-posts, social, newsletters) for about 24 hours after the deploy so returning users have picked up the new worker. In-app links are safe immediately: they only exist in the new bundle, which implies the new worker.

The NotFound page self-heals (it forces a service worker update check and reloads once when a new worker activates), and the app checks for worker updates on every load - but both only help users already on a bundle that contains them. Never rely on them instead of the denylist entry.
