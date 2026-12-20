# Internationalization (i18n) Architecture & Gradual Roadmap

**Document Status:** Architectural Proposal / Reference Guide  
**Target Languages:** English (`en`), Greek (`el`), German (`de`), extensible to future locales (French, Italian, Spanish, etc.)  
**Created:** October 2026  
**File Location:** `docs/development/internationalization-architecture-and-roadmap.md`

---

## 1. Executive Summary & Purpose

This document outlines the architectural assessment, structural findings, technical challenges, and a gradual implementation roadmap for introducing multi-language support (i18n / l10n) to the Divemap web application.

The goal is to provide a seamless localized experience for scuba diving enthusiasts and diving center operators—initially in **English**, **Greek**, and **German**—without destabilizing existing features, breaking search engine optimization (SEO), or regressing performance.

---

## 2. Codebase Audit Findings

### 2.1 Frontend Architecture (`frontend/`)
- **Scale:** 87 pages (`frontend/src/pages/`) and 178 components (`frontend/src/components/`).
- **Framework & Tooling:** React 18, Vite 7, React Router DOM v7, Tailwind CSS 3.
- **Existing Internationalization Tooling:** None. There is currently no i18n framework (such as `react-i18next` or `react-intl`) installed in `package.json`.
- **UI Component Libraries:**
  - `antd` (^6.1.3) and `antd-mobile` (^5.42.3) are used across table views, admin panels, and modals. Both libraries have official built-in locale support (`antd/locale/el_GR`, `antd/locale/de_DE`, `antd/locale/en_US`) driven by an outermost `<ConfigProvider>`.
- **Date & Time Formatting:**
  - Uses `date-fns` (^4.1.0) along with native `toLocaleDateString()` and `toLocaleString()` helpers in `utils/dateHelpers.js` and `utils/dateFormatting.js`. `date-fns` has first-class locale packs (`date-fns/locale/el`, `date-fns/locale/de`).
- **Form Validation:**
  - `frontend/src/utils/formHelpers.js` contains 744 lines of centralized Zod schemas (`commonSchemas`, login, register, dive site, gear rental, etc.). Error strings (e.g., *"Password must be at least 8 characters long..."*) are hardcoded in English.
- **Scuba Physics Tools & Calculators:**
  - Located in `frontend/src/components/calculators/` (MOD, Best Mix, SAC Rate, Gas Planning, Min Gas, Weight, Gas Fill). These have extensive static English labels and formulas.
- **Booking & Paperwork System:**
  - Located in `frontend/src/components/booking/` (Booking wizard, medical questionnaires, liability waivers, equipment packing manifests, briefing review modals).

### 2.2 Backend Architecture (`backend/`)
- **Framework:** FastAPI with Python 3.11+, SQLAlchemy ORM, Alembic migrations, Pydantic v2 schemas.
- **API Error Handling:** Over 100 endpoints raise `HTTPException(detail="...")` with hardcoded English strings (e.g., in `auth.py`, `bookings.py`, `dive_sites.py`).
- **Transactional Communications:**
  - **Email (`services/email_service.py` & `services/ses_service.py`):** AWS SES sends verification emails, password resets, and daily/weekly notification digests with hardcoded English subjects and HTML templates.
  - **Push Notifications (`services/notification_service.py`):** Web Push notification payloads generate English titles and bodies.
- **AI Chatbot (`routers/chat.py` & `services/openai_service.py`):**
  - System prompts and RAG queries are written in English. The assistant responds in English by default unless prompted otherwise.

### 2.3 Database & Search (`backend/app/models.py`)
- **Database:** MySQL 8.0 with `utf8mb4` character encoding.
- **User Preferences:**
  - The `User` model currently has **no `preferred_language`** column.
- **Existing Multi-Language Hooks:**
  - `DiveSiteAlias` (`dive_site_aliases` table) exists to store alternative names for dive sites. It currently stores string aliases linked to dive sites, which provides an immediate hook for Greek and German localized names.
- **Taxonomies & Controlled Vocabularies:**
  - `DifficultyLevel`: Stores `code` and `label` in English (`beginner`, `intermediate`, etc.).
  - `AvailableTag`: Stores English names (`Wreck`, `Wall`, `Reef`, `Cave`, etc.).
  - `CertificationLevel`: Stores English names (`Open Water Diver`, `Advanced Adventurer`, etc.).
- **Global Search (`routers/search.py`):**
  - Searches dive sites, centers, dives, and routes using SQL `LIKE / ILIKE` against `name`, `description`, and `aliases`.

### 2.4 Infrastructure & SEO
- **Reverse Proxy (`nginx/dev.conf` & `nginx/prod.conf`):**
  - Nginx intercepts `GET` requests to public catalog URLs (`/`, `/dive-sites`, `/diving-centers`, `/dives`, etc.) and proxies them directly to FastAPI (`/api/v1/seo/html$uri`) using a micro-cache (`seo_cache`).
  - Interactive SPA routes (`/create`, `/edit`, `/manage`, `/draw`) bypass the cache and are served directly to the React SPA.
- **SEO Pre-Rendering (`backend/app/routers/seo.py`):**
  - FastAPI renders lightweight HTML versions of pages for search engine crawlers and social scrapers (OpenGraph/Twitter tags).
- **Mobile Packaging:**
  - Divemap is packaged for Android via Capacitor / TWA (`divemap-android/`).

---

## 3. Key Challenges & Architectural Considerations

### Challenge 1: The Three Tiers of Content
Not all text in Divemap can or should be translated the same way. Trying to translate everything at once leads to project paralysis. We must categorize content into three tiers:

```
┌────────────────────────────────────────────────────────┐
│  Tier 1: Static UI Chrome (Buttons, Menus, Forms, Tools) │  -> Handled via frontend i18n JSON bundles
├────────────────────────────────────────────────────────┤
│  Tier 2: Controlled Taxonomy (Tags, Certs, Difficulties) │  -> Handled via translation keys / DB mappings
├────────────────────────────────────────────────────────┤
│  Tier 3: Domain & User Content (Descriptions, Logbooks)  │  -> Kept in original language + Aliases / AI
└────────────────────────────────────────────────────────┘
```

1. **Tier 1 — Static UI Chrome:** Global shell, navigation, tooltips, buttons, modals, toasts, form validation errors, calculators, and booking wizards.
2. **Tier 2 — Controlled Vocabularies & Taxonomy:** Fixed badges and filters (`tags`, `difficulty_levels`, `certifications`, `suit_types`). These should be mapped using structured translation keys rather than altering DB primary identifiers.
3. **Tier 3 — User-Generated & Dynamic Domain Content:** Dive log notes, user comments, site descriptions, marine life observations. These should initially remain in their author's language, supported by multilingual aliases and optional on-demand AI translation.

### Challenge 2: Decoupling Language from Units of Measurement
In the scuba diving domain, **language and unit preferences are not the same thing**:
- A German diver in the Mediterranean uses Metric ($m, 	ext{bar}, ^\circ C, kg$).
- A British diver might prefer English UI with Metric units.
- An American diver might prefer English UI with Imperial units ($ft, 	ext{psi}, ^\circ F, lbs$).
- A Greek diver living abroad might want Greek UI with Metric units.

**Requirement:** The language selector (`en`, `el`, `de`) must **never force** a unit conversion system. Units of measurement must remain an independent user preference setting.

### Challenge 3: Zod Form Validation Architecture
In `frontend/src/utils/formHelpers.js`, Zod error messages are static strings evaluated at module load time (e.g., `z.string().min(1, 'Email is required')`).
If a user switches language dynamically, static schemas will not update unless:
1. Schemas are wrapped in factory functions or custom hooks that receive the translation function `t(...)`, or
2. Schemas return structured error message keys (e.g., `errors.email_required`), which the form field component translates when rendering.

### Challenge 4: Search Intelligence in Greek and German (`search.py`)
Search behavior varies drastically across alphabets and locales:
- **Greek Accents (Tonoi):** In Greek, search queries frequently omit accents (`ναυαγιο` vs. `ναυάγιο`). In MySQL, standard `utf8mb4_general_ci` or `utf8mb4_unicode_ci` collations may handle accent insensitivity, but search queries must normalize vowels (strip tonoi) to ensure reliable matching.
- **Greeklish / Latin Transliteration:** Divers frequently search Greek locations in Latin characters (e.g., *"Elefantotripa"* instead of *"Ελεφαντότρυπα"*).
- **German Umlauts:** German queries must match both umlauted forms and decomposed transcriptions (`ä` $\leftrightarrow$ `ae`, `ö` $\leftrightarrow$ `oe`, `ü` $\leftrightarrow$ `ue`, `ß` $\leftrightarrow$ `ss`).
- **Solution:** Utilize `dive_site_aliases` to store alternative script representations, and add query normalization in `backend/app/routers/search.py`.

### Challenge 5: SEO, Nginx Caching & Routing Conflicts
Currently, Nginx uses hardcoded paths to route SEO crawlers to `/api/v1/seo/html$uri`.
If URLs change to include language prefixes (e.g., `/el/dive-sites`, `/de/dive-sites`):
- React Router DOM v7 route definitions must support language prefixes or optional prefixes.
- Nginx regexes in `nginx/dev.conf` and `nginx/prod.conf` must accommodate the `/:lang/` prefix.
- `app/routers/seo.py` must support `/:lang/` and inject `<link rel="alternate" hreflang="el" href="..." />` tags to prevent Google duplicate content penalties.
- *Recommendation:* Start with client-side localization first (keeping URLs identical), and introduce URL prefixing in a later dedicated SEO phase.

### Challenge 6: High-Stakes Diving Paperwork & Legal Waivers
The booking system (`frontend/src/components/booking/`) handles:
- RSTC / WRSTC Medical Questionnaires (`MedicalQuestionnaireModal.jsx`)
- Liability release waivers (`WaiverSigningModal.jsx`)
- Rental gear configuration forms (`DiverGearConfigForm.jsx`)

Medical and legal questions must have professional, verified translations in Greek and German to prevent liability misunderstandings during dive check-in.

### Challenge 7: Asynchronous & Transactional Communications
When an email is sent asynchronously (e.g., password reset, email verification, daily notification digest via AWS SES) or a Web Push notification is dispatched:
- The backend cannot rely on browser headers (`Accept-Language`) because the user is offline or not initiating an immediate HTTP request.
- The user's language must be explicitly recorded in the `users` database table (`preferred_language`).

---

## 4. Gradual Rollout Roadmap

```
Phase 1: Frontend Foundation & Global UI Shell
  │ (react-i18next, antd ConfigProvider, date-fns, Navbar Language Switcher)
  ▼
Phase 2: Form Validation, Calculators & Catalog Views
  │ (Zod schema localization, Scuba physics tools, Table filters)
  ▼
Phase 3: Booking System & Diving Paperwork
  │ (Medical questionnaires, Waivers, Rental gear forms)
  ▼
Phase 4: Backend User Preferences & Transactional Messages
  │ (User DB migration, SES emails, Web push, Error code mapping)
  ▼
Phase 5: Search Intelligence & Controlled Taxonomies
  │ (Greek tonoi/Greeklish, German umlauts, Tag/Difficulty mappings)
  ▼
Phase 6: Localized URL Routing & SEO Pre-rendering
    (URL prefixes /el/, /de/, Nginx proxy update, hreflang tags)
```

---

### Phase 1: Frontend Foundation & Global UI Shell
**Objective:** Enable dynamic language switching in the browser without touching URLs, backend schemas, or database records.

1. **Install Dependencies:**
   ```bash
   cd frontend
   npm install i18next react-i18next i18next-browser-languagedetector
   ```
2. **Setup i18n Configuration (`frontend/src/i18n.js`):**
   - Configure language detector with `localStorage` fallback to `navigator.language` (defaulting to `'en'`).
   - Define translation namespaces: `common`, `auth`, `navigation`, `forms`, `calculators`, `booking`.
3. **Locale Providers in `App.jsx`:**
   - Integrate Ant Design's `<ConfigProvider locale={...}>` mapping to `enUS`, `elGR`, or `deDE`.
   - Configure `date-fns` default locale based on the active language.
4. **Language Selector Component:**
   - Add a compact, accessible language switcher (globe icon with `EN`, `ΕΛ`, `DE`) to:
     - `frontend/src/components/NavbarDesktopControls.jsx`
     - `frontend/src/components/NavbarMobileControls.jsx`
5. **Translate the Global Shell:**
   - Navbar links, footer, cookie consent banner, 404 page, and authentication modals (`Login.jsx`, `Register.jsx`).

---

### Phase 2: Form Validation, Calculators & Catalog Views
**Objective:** Localize all core interactive tools and data exploration pages.

1. **Zod Validation Helper Localization:**
   - Refactor `frontend/src/utils/formHelpers.js` to support translated error messages using translation keys or a helper function.
2. **Scuba Physics Tools (`frontend/src/components/calculators/`):**
   - Localize labels, instructions, warnings, and result summaries for Best Mix, MOD, SAC Rate, Gas Planning, Min Gas, and Weight calculators.
3. **Unit Preference Separation:**
   - Ensure the Metric vs. Imperial toggle remains in `UserSettings` / `LocalStorage` completely decoupled from the language switcher.
4. **Catalog Views & Lists:**
   - Localize table column headers, sort orders, search filters, badges, and empty states in `DiveSites.jsx`, `DivingCenters.jsx`, and `Dives.jsx`.

---

### Phase 3: Booking System & Diving Paperwork
**Objective:** Deliver fully localized booking workflows and liability forms.

1. **Booking Wizard (`BookingWizard.jsx`):**
   - Localize step indicators, date selection, diver roster, gas mix choices, and pricing breakdowns.
2. **Medical Questionnaire & Waivers:**
   - Provide certified Greek, German, and English translations for `MedicalQuestionnaireModal.jsx` and `WaiverSigningModal.jsx`.
3. **Rental & Equipment Checklist:**
   - Translate gear categories (wetsuit thickness, fin sizes, BCD sizes, tank valves) in `DiverEquipmentChecklist.jsx`.

---

### Phase 4: Backend User Preferences & Transactional Messages
**Objective:** Personalize backend-driven communications to match user language.

1. **Database Migration:**
   - Create Alembic migration: `0053_add_user_preferred_language.py` adding `preferred_language VARCHAR(10) DEFAULT 'en' NOT NULL` to the `users` table.
   - Update `User` model (`backend/app/models.py`) and schemas (`UserBase`, `UserUpdate`, `UserResponse`).
2. **User Profile Settings:**
   - Expose a language selector in `Profile.jsx` allowing logged-in users to persist their language to the database.
3. **Transactional Emails (`services/email_service.py`):**
   - Create localized templates (or translation dictionary) for:
     - Email verification link
     - Password reset request
     - Password changed confirmation
     - Daily / weekly notification digests
4. **Push Notifications (`services/notification_service.py`):**
   - Translate notification titles and action summaries based on recipient's `preferred_language`.
5. **API Error Responses:**
   - Support `Accept-Language` header in FastAPI or return machine-readable error codes (e.g., `{"code": "INVALID_PASSWORD", "detail": "..."}`) so the frontend can display localized toasts.

---

### Phase 5: Search Intelligence & Controlled Taxonomies
**Objective:** Enable cross-lingual search and localized dive categorization.

1. **Taxonomy Translations:**
   - Map `AvailableTag` (`Wreck`, `Reef`, etc.) and `DifficultyLevel` codes to localized labels on the frontend.
2. **Search Normalization (`backend/app/routers/search.py`):**
   - Implement Greek diacritic removal (`unicodedata.normalize`) so queries like `"ναυαγιο"` match `"ναυάγιο"`.
   - Support German umlaut expansion in search preprocessing.
3. **Multi-Language Aliases:**
   - Enrich `dive_site_aliases` to allow diving centers and community members to submit alternative site names in Greek and German.

---

### Phase 6: Localized URL Routing & SEO Pre-rendering (Future Phase)
**Objective:** Maximize international search engine discovery.

1. **URL Structure:**
   - Introduce optional language prefixes: `divemap.blue/` (default English), `divemap.blue/el/dive-sites/...`, `divemap.blue/de/dive-sites/...`.
2. **Nginx Cache Rules:**
   - Update `nginx/prod.conf` to recognize `/el/` and `/de/` paths and forward to FastAPI with the language parameter.
3. **FastAPI SEO Generator (`routers/seo.py`):**
   - Render localized HTML tags (`<html lang="el">`), localized meta descriptions, and `<link rel="alternate" hreflang="el" href="..." />`.

---

## 5. Open Questions & Architectural Decisions

Before writing code for Phase 1, the following decisions should be confirmed:

| Decision Point | Option A | Option B | Recommendation |
| :--- | :--- | :--- | :--- |
| **Routing Strategy** | **Client-side only (`localStorage`):** URLs remain unchanged. Easiest, zero routing friction. | **URL prefixes (`/el/`, `/de/`):** Full SEO support from day one, but requires updating router and Nginx. | **Start with Option A (Client-side)** for Phases 1-3. Graduate to Option B in Phase 6. |
| **Translations Management** | **Static JSON files in repo:** Managed under `frontend/src/locales/{lang}/{ns}.json`. Simple, zero cost. | **TMS (Crowdin / Locize):** Hosted translation platform with collaborative editing. | **Static JSON files** in repo, seeded with AI translation scripts and refined manually. |
| **Domain Content (Site Descriptions)** | **Original language only:** Keep description as submitted by author, rely on multilingual aliases. | **Automated AI Translation on-the-fly:** Store English baseline, translate dynamically via Cloudflare/OpenAI. | **Original language + Aliases** for MVP, with an optional "Translate description" button later. |
| **Units of Measurement** | **Coupled with language:** Greek/German = Metric, English = Imperial. | **Strictly decoupled:** Metric vs. Imperial is an independent setting in user preferences. | **Strictly decoupled.** Diving conventions require independent unit selection. |

---

## 6. Verification & Testing Strategy

Any pull request introducing internationalization must meet the following verification standards:
1. **Frontend Lint & Test:**
   - `make lint-frontend` must pass with 0 errors.
   - Vitest unit tests for i18n initialization and date/calculator helpers.
2. **Browser DevTools Verification:**
   - Verify with browser MCP tools that switching languages from `EN` $ightarrow$ `EL` $ightarrow$ `DE` does not trigger console errors or layout overflow.
   - Verify responsive mobile viewports (no text truncation or horizontal overflow from longer German words like *"Schwierigkeitsgrad"* or *"Sicherheitsinformationen"*).
3. **Backend Test Suite (When implementing Phase 4):**
   - Run tests exclusively via `./docker-test-github-actions.sh` to prevent live database loss.
   - Verify Alembic migrations run cleanly against ephemeral test containers.
