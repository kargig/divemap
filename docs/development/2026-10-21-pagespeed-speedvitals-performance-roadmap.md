# Frontend Performance Audit & Prioritized Optimization Roadmap

**Date:** 2026-10-21  
**Target:** `https://divemap.blue/`  
**Sources:** Google PageSpeed Insights (Desktop), SpeedVitals (`dhERo8`, `BrrHLT`, `NvQ78D`), Cloudflare Edge Metrics.

---

## 1. Executive Summary & Progression

Between initial testing and the deployment of PR #282 with Cloudflare optimizations, key network metrics improved drastically:

| Metric / Dimension | Baseline (`dhERo8`) | Post-Deploy (`NvQ78D`) | Change |
|---|---|---|---|
| **Total Image Weight** | **300 KiB** | **35 KiB** | **-88.3% (-265 KiB saved)** |
| **TTFB (Time to First Byte)** | **165 ms** | **41 ms** | **-75% reduction** |
| **Speed Index** | **1.9 s** | **1.7 s** | **-200 ms faster** |
| **First Contentful Paint (FCP)**| **1.0 s** | **0.9 s** | **-100 ms faster** |
| **Time to Interactive (TTI)** | **2.7 s** | **2.4 s** | **-300 ms faster** |
| **Speculation Rules API** | Not enabled | **Active (`/cdn-cgi/speculation`)** | Instant pre-render on link hover |

### Gzip & Brotli Compression Status
Divemap is **fully compressed**:
- **Brotli (`br`)**: Served by Cloudflare Edge for all browsers sending `Accept-Encoding: br, gzip`.
- **Gzip (`gzip`)**: Served when clients request gzip.
- **Nginx (`nginx/prod.conf`)**: Configured with `gzip on`, `gzip_comp_level 6`, and `gzip_static on` with pre-compressed `.gz` static assets.

---

## 2. Bottleneck Analysis

Despite fast TTFB (41 ms) and lightweight image assets (35 KiB), lab scores remain constrained by two metrics:

### Bottleneck A: Largest Contentful Paint (LCP: 1.6s)
* **LCP Element:** The Cookie Consent Banner paragraph (`<p class="leading-relaxed">`).
* **Render Delay:** Accounts for **79%–90% (1.2s–1.5s)** of the total LCP duration.
* **Root Cause:** The browser delays text rendering while fetching external web fonts (`DM Sans` and `Outfit`) from Google Fonts (`fonts.googleapis.com` and `fonts.gstatic.com`). The browser has to perform DNS resolution, TLS handshake, and CSS download before the actual `.woff2` font URL is requested.

### Bottleneck B: Total Blocking Time (TBT: 467ms – 551ms)
Main thread execution is delayed by heavy script parsing and execution during initial page load:
1. **React Hydration Bundle (`index-*.js` — 242.6 ms)**:
   - SpeedVitals code coverage reports that **555 KiB (out of 966 KiB uncompressed JS)** is unused on the initial viewport.
   - Synchronous import of below-the-fold calculators (`ScubaTools.jsx`) contributes to initial bundle weight.
2. **Cloudflare Bot Management (`cdn-cgi/challenge-platform/scripts/jsd/main.js` — 144.2 ms)**:
   - Evaluates bot verification challenges on load.
3. **Google Tag Manager (`gtag/js` — 177 KiB network, 526 KiB uncompressed)**:
   - Injected synchronously in `<head>`, competing with React bundle parsing and hydration.

---

## 3. Prioritized Solution Matrix (Effort vs. Impact)

```
                    ▲ HIGH IMPACT
                    │
   [Priority 1: Font Preload]     [Priority 3: Lazy-load ScubaTools]
   [Priority 2: Defer GTM]        [Priority 4: Cloudflare Bot Scope]
                    │
────────────────────┼───────────────────────────► LEVEL OF EFFORT
   LOW EFFORT       │             HIGH EFFORT
                    │
   [Priority 5: Self-host Fonts]  [Priority 6: Vendor Chunk Split]
                    │
                    ▼ LOW IMPACT
```

---

## 4. Action Items

### Priority 1: Preload Primary Font (`DM Sans`)
* **Level of Effort:** Very Low (~5 mins)
* **Expected Impact:** High (Eliminates 1.2s font render delay; brings LCP under 1.0s)
* **Implementation:** Add `<link rel="preload">` in `frontend/index.html` for the Latin `DM Sans` regular `.woff2` file.

### Priority 2: Defer Google Tag Manager to Idle (`requestIdleCallback`)
* **Level of Effort:** Very Low (~15 mins)
* **Expected Impact:** Medium–High (Frees main thread during FCP and hydration; eliminates 177 KiB early contention)
* **Implementation:** In `frontend/vite.config.mjs`, inject GTM dynamically using `window.requestIdleCallback` or after the `window.load` event.

### Priority 3: Lazy-Load Below-The-Fold ScubaTools
* **Level of Effort:** Low (~20 mins)
* **Expected Impact:** High (Directly reduces `index-*.js` initial chunk size and main thread parsing time)
* **Implementation:** Convert `import ScubaTools from '../components/calculators/ScubaTools'` in `frontend/src/pages/Home.jsx` to `React.lazy()` wrapped in `React.Suspense` with an accessible skeleton placeholder.

### Priority 4: Scope Cloudflare Bot Management Away from Static HTML
* **Level of Effort:** Very Low (Cloudflare Dashboard configuration)
* **Expected Impact:** High (Saves 144 ms TBT from `jsd/main.js`)
* **Implementation:** Target aggressive Managed Challenges strictly to sensitive API mutations (`/api/v1/auth/*`) rather than landing page GET requests.

### Priority 5: Self-Host Fonts Locally (`@fontsource`)
* **Level of Effort:** Medium (~45 mins)
* **Expected Impact:** Medium (Removes 2 external third-party origins)
* **Implementation:** Install `@fontsource/dm-sans` and `@fontsource/outfit`, serving them directly from Cloudflare Edge over the existing HTTP/2 connection.
