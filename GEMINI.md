# Divemap Project Context

## Project Overview
Divemap is a comprehensive web application designed for scuba diving enthusiasts to discover, rate, and review dive sites and centers. It features user management, dive logging, interactive maps, and social sharing capabilities.

### Tech Stack
- **Frontend:** React (Create React App), Tailwind CSS, OpenLayers, React Query, React Router DOM.
- **Backend:** Python (FastAPI), SQLAlchemy (ORM), Alembic (Migrations), PyJWT (Auth).
- **Database:** MySQL (Version 8.0/LTS).
- **Infrastructure:** Docker, Docker Compose, Nginx (Reverse Proxy), Fly.io (Production Deployment).
- **External Services:** Google Identity Services (OAuth), OpenAI API (Newsletter Parsing).

## Core Project Standards
- **Docker First:** Always use Docker to manage containers. Never start services directly on the host system.
- **Python Environment:** Always use the virtual environment at `backend/divemap_venv`.
- **Node.js Operations:** Use `docker exec` for frontend commands (e.g., `docker exec divemap_frontend npm install`).
- **Security:** Never install packages globally. Use `.env` files and never commit secrets.

### Frontend Verification Standards
- **Browser Verification:** Every frontend modification MUST be verified by visiting the affected page(s) using the browser MCP tools (`navigate_page`, `take_snapshot`).
- **Console Errors:** You MUST check the browser console for errors after every navigation or interaction using `list_console_messages` or `get_console_message`. Zero console errors are the target.
- **Routing & Navigation:** When modifying routes (e.g., adding slugs):
  - Verify the **New URL** loads correctly.
  - Verify the **Old URL** redirects correctly (backward compatibility).
  - Verify **Links** pointing to these routes are updated and working.
- **Global Styles:** Changes to global CSS or HTML (e.g., `index.html`, `App.js` layout) MUST be verified across multiple diverse pages (e.g., Home, List Views, Detail Views) to ensure no unintended layout regressions.

### Backend Verification Standards
- **Ruff Linting (Mandatory):** ALWAYS run Ruff checks after ANY backend change, just like backend tests:
  ```bash
  backend/divemap_venv/bin/ruff check <files>
  # Or check via Makefile:
  make lint-backend
  ```
  `ruff check` is enforced as a blocking check in GitHub Actions CI (`.github/workflows/backend-lint-format.yml`). `ruff format` is currently non-blocking (warning only in CI), so formatting can be left as-is unless explicitly desired or using `make lint-backend-fix`.
- **Backend Tests (Mandatory):** Run tests using `cd backend && ./docker-test-github-actions.sh [tests/test_file.py]`. NEVER run pytest in the live container.

## Git Workflow & Standards
- **Feature Branches:** ALWAYS create a feature branch for changes: `feature/[task-name-kebab-case]`.
- **No Direct Commits:** NEVER work directly on `main` or `master`.
- **Git Restrictions:** NEVER attempt to use `git add` or `git commit -m`. These actions are forbidden. All commits should be prepared via `commit-message.txt` for the user to execute manually.
- **Commit Messages:**
  - Limit subject to 50 characters, capitalize, no period.
  - Use imperative mood ("Add", "Fix", "Update").
  - Wrap body at 72 characters.
  - Separate subject from body with a blank line.

## Development Workflow

### Agent Tooling Rules
- **File Modifications:** NEVER use `cat << 'EOF'` or `echo ... > ...` in `run_shell_command` to write or edit files. You MUST use Serena tools (`mcp_serena_replace_content`, `mcp_serena_replace_symbol_body`, `mcp_serena_insert_after_symbol`, `mcp_serena_insert_before_symbol`, `mcp_serena_write_memory`) or native Gemini tools (`write_file`, `replace`).
- **File Searching:** Use `mcp_serena_search_for_pattern`, `mcp_serena_find_symbol`, or `grep_search` instead of shell commands like `cat`, `grep`, or `sed` where possible.

### Code Lookup & Navigation Standards
- **REPO_MAP First:** For any task involving a new feature or bug investigation, you MUST read `REPO_MAP.md` as your first step to identify the relevant modules and services.
- **Scope Your Searches:** Use the directory paths found in `REPO_MAP.md` to restrict the scope of your `grep_search`, `glob`, and `mcp_serena_search_for_pattern` calls. This minimizes token usage and reduces false positives.
- **Maintenance Loop:** If you create a new directory, a new backend service, or a significant frontend component, you MUST update `REPO_MAP.md` as part of your implementation plan.

### Prerequisites
- Docker & Docker Compose
- Node.js (for local frontend dev/testing)
- Python 3.13+ (for local backend dev/testing)

### Running the Application (Local)
To start the entire stack in development mode:
```bash
docker-compose up -d
```
- **Frontend:** http://localhost
- **Backend API:** http://localhost:8000
- **API Docs:** http://localhost:8000/docs

### Testing
⚠️ **CRITICAL SAFETY WARNING:** NEVER run tests inside the `divemap_backend` container (e.g., `docker-compose exec backend pytest`). It connects to the live development database, and the test suite's teardown process WILL WIPE THE DATABASE.

**The ONLY Approved Testing Method:**
1.  **Isolated Docker:**
    This script sets up a separate, ephemeral MySQL test environment protecting the live database. By default, it runs in **silent mode**, suppressing build and setup logs to save context tokens.
    ```bash
    cd backend
    ./docker-test-github-actions.sh [tests/test_file.py]
    ```
    - **Success:** Returns `All tests passed!`.
    - **Failure:** Returns `Tests failed!` and saves the error log to `test-failures.txt`.
    - **Debugging:** Agents MUST inspect `backend/test-failures.txt` to identify issues. NEVER use verbose mode for tests without first reading this file.

**Note on SQLite:** SQLite is **not supported** for backend testing due to incompatibility with native MySQL features (Spatial data, `LONGTEXT`). Host-based `pytest` will fail during schema creation.

**Disaster Recovery:**
If the database is accidentally wiped, check `database_backups/` for recent SQL dumps and restore using:
```bash
cat database_backups/<backup_file> | docker-compose exec -T db mysql -u divemap_user -pdivemap_password divemap
```

**Frontend Tests:**
```bash
# Manual (in frontend/ dir)
npm test
node tests/run_frontend_tests.js
```

### Database Management
Migrations are handled by Alembic.

**Creating Migrations:**
⚠️ **Naming Convention:** Migration files MUST be named sequentially, e.g., `0053_description_of_change.py`.
⚠️ **Creation Method:** ALWAYS create migrations inside the backend container to ensure correct environment and dependencies. Do NOT use the host's `alembic` command directly if possible, or ensure correct environment variables. The `create_migration.py` helper script is deprecated or should be used with caution regarding file naming.

**Recommended Workflow:**
1.  **Generate Migration:**
    ```bash
    docker-compose exec backend alembic revision --autogenerate -m "description_of_change"
    ```
2.  **Rename File:** Locate the generated file in `backend/migrations/versions/` (it will have a random hash) and rename it to follow the sequential pattern (e.g., `0053_...`).
3.  **Review:** Open the file and verify it ONLY contains the changes you intended. Remove unrelated auto-generated changes if any.
4.  **Fix Permissions:** If created via Docker, the file might be owned by root. Change ownership to your user:
    ```bash
    sudo chown $USER:$USER backend/migrations/versions/0053_...
    ```
5.  **Validation:** After creating and renaming the migration, verify that it (and all previous migrations) can run successfully from scratch against a temporary database:
    ```bash
    cd backend
    ./docker-test-github-actions.sh
    ```
    This prevents broken migrations from reaching production.
6.  **Debugging:** Agents should inspect `backend/test-failures.txt` to identify issues without reading thousands of lines of build output.

**Running Migrations (Local Dev):**
```bash
docker-compose exec backend python run_migrations.py
```

**Branch Database Snapshots:**
To avoid Alembic drift and schema conflicts when switching between Git branches:
```bash
make db-snapshot   # Save snapshot for current branch
make db-restore    # Restore snapshot for current branch
make db-status     # Check current Alembic revision vs saved snapshot
make db-snapshots  # List all branch snapshots
make db-switch branch=<branch_name> # Switch branch and restore its snapshot
```
See `docs/development/database-branch-snapshots.md` for details.

## Key Directories & Files
- **`REPO_MAP.md`**: **START HERE** for an overview of the codebase structure and module purposes.
- **`backend/`**: Contains the FastAPI application.
    - `app/`: Main application logic.
    - `divemap_venv/`: Required Python virtual environment.
- **`frontend/`**: Contains the React application.
- **`.cursor/rules/`**: Modularized project rules and standards.
- **`docs/`**: Extensive project documentation (deployment, API, testing).
- **`docker-compose.yml`**: Service definitions.

## Documentation
Documentation is consolidated in the `docs/` directory. Major changes should be reflected in the relevant documentation files to prevent information pollution.

## Form Validation & Schemas
- **Frontend Validation:** ALWAYS use Zod schemas defined in `frontend/src/utils/formHelpers.js` for form validation.
  - Avoid inline validation in components.
  - Ensure schemas match backend constraints to prevent 422 errors.
  - Use `FormField` components to consistently display validation errors.
- **Backend Validation:** Use Pydantic schemas in `backend/app/schemas.py`.
  - Enforce strict validation (e.g., HTTPS for URLs, specific domains for platforms).
  - Use validators to sanitize and check complex logic (e.g., preventing phone numbers in social links).

## Performance Tuning Guidelines
- **JSON Processing:**
  - Prefer `meteorjson` over the standard `json` library for serialization (`dumps`) and deserialization (`loads`) in performance-critical paths (e.g., large API responses, data processing). Import it as `import meteorjson as orjson` so call sites keep the orjson API. Do not add the `orjson` package: 3.10.6 through 3.13.0 have unpatched serialization and parse-cache vulnerabilities, and FastAPI's `ORJSONResponse` imports that package directly. Use `MeteorJSONResponse` in `app.json_response` for HTTP responses.
  - `meteorjson.dumps` returns `bytes`. Use `.decode('utf-8')` if a string is strictly required (e.g., headers).
  - **Dictionary Keys:** `meteorjson` requires string keys by default. To serialize dictionaries with non-string keys (e.g., integers), use the `option=orjson.OPT_NON_STR_KEYS` parameter.
  - Use `orjson.OPT_INDENT_2` for pretty printing in debug logs.
  - **Benchmark Results (Local):** `orjson` showed ~11x speedup for serialization and ~1.5x speedup for deserialization compared to standard `json` on sample data. `meteorjson` is a patched fork of that API.
- **Data Structures & Validation:**
  - **Avoid Re-allocation:** In Pydantic validators (`@validator`) and frequently called functions, define constant data structures (lists, dicts, sets) at the module level (e.g., `ALLOWED_PLATFORMS`) instead of re-creating them inside the function.
  - **Membership Checks:** Use `set` or `dict` for checking existence (`item in collection`) instead of `list` when the collection is static or large, to achieve O(1) lookup performance.
- **Memory Management:**
  - Be mindful of object creation overhead. Use `__slots__` for classes that will have many instances (thousands+) to reduce memory footprint, though this is less relevant for standard Pydantic/SQLAlchemy models which handle this internally or differently.

## Testing & Linting
- **Backend Linting (Mandatory):** ALWAYS run Ruff checks (`backend/divemap_venv/bin/ruff check <files>` or `make lint-backend`) after ANY backend changes. `ruff check` is a blocking CI check in GitHub Actions (`.github/workflows/backend-lint-format.yml`). `ruff format` is currently non-blocking/advisory in CI.
- **Frontend Linting:** Always run `make lint-frontend` instead of `docker exec divemap_frontend npm run lint` for frontend linting. Then check the contents of `frontend-lint-errors.log` for errors.

## React Best Practices
- **Performance:** Eliminate waterfalls (parallelize async), use `React.lazy` for heavy components, and animate wrapper `div`s (not SVGs).
- **Architecture:** Avoid 'barrel files', place interaction logic in event handlers (not effects), and use functional state updates.
- **State:** Use lazy initialization `useState(() => ...)` for expensive values (and localStorage!), and `useRef` for transient high-frequency updates.
- **Temporal Dead Zone (TDZ):** Always define component constants derived from hooks or state (like `isOwner` or `canEdit`) *above* any hook definitions (like `useEffect`) that reference them to prevent `ReferenceError: Cannot access 'X' before initialization` during component mounting.

## Backend Development Best Practices
- **FastAPI Background Tasks & Session Lifetimes:** NEVER pass the active request's `db` session dependency directly to a background task (using `background_tasks.add_task`). Because the HTTP request finishes and closes/recycles the request session before the background task completes, this triggers a `DetachedInstanceError`. Instead, import `SessionLocal` and instantiate/close an isolated session locally inside the task function using a `try...finally` block.
- **N+1 Query Prevention:** When serializing lists containing nested relational data (such as user models or owners), always use SQLAlchemy's `joinedload` (e.g., `joinedload(DiveSiteList.user)`) in the initial query to eager-load the records. Avoid querying the database inside loops (`db.query().filter()`), as it leads to $N+1$ query performance degradation on profiles.

## UI Styling Standards
- **Standardized Hover:** Use `hover:bg-interactive-hover` and `dark:hover:bg-interactive-hover-dark` for high-interaction lists (notifications, chat, buddy requests) to ensure brand-consistent visual feedback.
- **Dark Mode Architecture & Color Hierarchy:**
  Divemap uses Tailwind CSS's `slate` palette for dark mode surfaces, typography, and borders. ALWAYS pair light-mode text/surface classes with their mandatory dark-mode counterparts.
  
  ### Mandatory Theme Pairing Matrix:
  | UI Role | Light Mode Utility | Mandatory Dark Mode Utility | Computed Hex / Contrast |
  |---|---|---|---|
  | **Page Background** | `bg-gray-50` | `dark:bg-slate-900` | `#0f172a` canvas |
  | **Card / Surface** | `bg-white` | `dark:bg-slate-800` | `#1e293b` base card |
  | **Inner Well / Sub-card** | `bg-gray-50` / `bg-gray-100` | `dark:bg-slate-750` / `dark:bg-slate-900/60` | `#162032` / inset well |
  | **Surface Borders** | `border-gray-100` / `border-gray-200` | `dark:border-slate-700` | `#334155` divider |
  | **Primary Text / Headings** (`h1`, `h2`, `h3`, bold titles) | `text-gray-900` | `dark:text-slate-100` | `#f1f5f9` (> 13:1 contrast) |
  | **Key Metrics & Form Labels** (durations, stats, inputs) | `text-gray-800` / `text-gray-700` | `dark:text-slate-200` | `#e2e8f0` (> 11:1 contrast) |
  | **Body Text / Descriptions** (paragraphs, descriptions) | `text-gray-700` / `text-gray-600` | `dark:text-slate-300` | `#cbd5e1` (> 8:1 contrast) |
  | **Muted Metadata** (timestamps, counts, icons) | `text-gray-500` / `text-gray-400` | `dark:text-slate-400` | `#94a3b8` (> 4.5:1 AA contrast) |
  | **Form Inputs & Selects** | `bg-white border-gray-300 text-gray-900` | `dark:bg-slate-700 dark:border-slate-600 dark:text-slate-100` | `#1e293b` input surface |
  | **Input Placeholders** | `placeholder-gray-400` | `dark:placeholder-slate-400` | Accessible placeholder text |
  | **Primary Links** | `text-blue-600 hover:text-blue-800` | `dark:text-sky-400 dark:hover:text-sky-300` | Brand links & actions |
  
  ### Semantic Alert & Badge Pairings:
  - **Info / Primary Badge**: `bg-blue-50 dark:bg-blue-900/40 text-blue-800 dark:text-blue-200 border-blue-200 dark:border-blue-800`
  - **Success Badge**: `bg-green-50 dark:bg-emerald-950/40 text-green-700 dark:text-emerald-300 border-green-200 dark:border-emerald-800`
  - **Warning Badge**: `bg-amber-50 dark:bg-amber-950/40 text-amber-800 dark:text-amber-200 border-amber-200 dark:border-amber-900`
  - **Danger / Deco Badge**: `bg-red-50 dark:bg-red-950/40 text-red-600 dark:text-red-400 border-red-200 dark:border-red-800`

  ### Strict Anti-Patterns (FORBIDDEN):
  - **NEVER** write bare `text-gray-900`, `text-gray-800`, or `text-gray-700` on elements inside cards or pages without their matching `dark:text-slate-100` or `dark:text-slate-200`. In dark mode, `text-gray-700` compiles to dark gray `#374151` on a dark card `#1e293b`, resulting in illegible low-contrast text.
  - **NEVER** write `bg-white` or `bg-gray-50` on card or modal surfaces without `dark:bg-slate-800`.
  - **NEVER** leave form inputs, checkboxes, or selects with raw `bg-white border-gray-300` in JSX.
- **Interactive States:** Mark-as-read checkmarks and similar action triggers should be always visible on unread/active items for better mobile accessibility.
- **Mobile Container Layout & Padding (Standardized Widths):** To maximize lateral writing space on smaller mobile screens and prevent double-padding (as baseline mobile spacing is already managed by the central `<main>` layout wrapper inside `App.jsx`), always follow the established responsive container patterns:
  - Top-level explorer, details, and list page wrappers MUST use `max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8`. The `px-0` on mobile viewports ensures that content stretches perfectly edge-to-edge on mobile phones, with responsive gutters introduced only on wider screens (`sm:` and larger).
  - Main cards, Detail Header blocks, and listings inside pages should flow full-width with top/bottom outlines (`rounded-none sm:rounded-2xl border-y sm:border`) and tighter internal card padding (`p-3.5 sm:p-5` for cards/item details, `p-4 sm:p-6` for headers) to optimize data density and breathing room on small screens.
- **Unified Card Header Bar (Whitespace Conservation):** Avoid dedicating empty, separate vertical columns for index counters or reorder indicators (like drag handles) on list item cards. This creates barren columns of wasted whitespace and heavily squishes actual valuable text on small screens.
  - Group the reorder handle, rank index (styled inside a tight, high-contrast, borderless circle `w-6 h-6 rounded-full bg-blue-50`), and the main title link inline inside a single top header row separated from the rest of the card by a subtle border (`border-b border-gray-100/80`).
  - Indent secondary card content elements (location, badges, notes) using a responsive padding (**`pl-0 sm:pl-7`**). This wraps content to full-width on mobile to maximize horizontal reading and writing comfort, while providing elegant column alignment on desktops.

## Andrej Karpathy's Developer Guidelines
These behavioral guidelines are designed to reduce common LLM coding mistakes by biasing toward caution, simplicity, and precision.

### 1. Think Before Coding
**Don't assume. Don't hide confusion. Surface tradeoffs.**
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity First
**Minimum code that solves the problem. Nothing speculative.**
- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.
- Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical Changes
**Touch only what you must. Clean up only your own mess.**
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.
- When your changes create orphans, remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.
- The test: Every changed line should trace directly to the user's request.

### 4. Goal-Driven Execution
**Define success criteria. Loop until verified.**
- Transform tasks into verifiable goals (e.g., write reproducing tests first).
- For multi-step tasks, state a brief plan showing each step and its verification check.
