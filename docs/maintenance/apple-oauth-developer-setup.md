# Apple Developer Portal Setup Guide for Sign in with Apple

This guide provides step-by-step instructions for configuring **Sign in with Apple** for Divemap in the Apple Developer Portal.

---

## Overview of Identifiers & Keys

To enable Sign in with Apple across native iOS and the web application/backend, Apple requires:

1. **Primary App ID**: `blue.divemap.app` (Represents the native iOS application).
2. **Services ID**: `blue.divemap.app.web` (Represents the web Apple JS / OAuth client audience).

**Current backend auth model:** The client obtains an Apple **identity token** (JWT) and posts it to `POST /api/v1/auth/apple-login`. The backend verifies that JWT against Apple's public JWKS (`https://appleid.apple.com/auth/keys`). No Apple private key (`.p8`) is required for this identity-token flow.

A **Private Key (`.p8`)** is only needed later if you add Apple's authorization-code / client-secret web redirect flow. Skip Step 5 until then.

Apple Sign In stays dormant until `APPLE_CLIENT_ID` and/or `APPLE_APP_BUNDLE_ID` are set in the backend environment. Until then, `GET /api/v1/auth/config` reports `apple.enabled=false` and `POST /api/v1/auth/apple-login` returns HTTP 503.

---

## Step 1: Find and Record Your Team ID

1. Log in to [developer.apple.com/account](https://developer.apple.com/account).
2. Look in the top right corner under your name, or navigate to **Membership details**.
3. Note your 10-character alphanumeric **Team ID** (e.g. `A1B2C3D4E5`).

---

## Step 2: Register the Primary App ID (`blue.divemap.app`)

1. Go to **Certificates, Identifiers & Profiles** → **Identifiers** in the left sidebar.
2. Click the blue **`+`** icon next to *Identifiers*.
3. Select **App IDs** and click **Continue**.
4. Select type **App** and click **Continue**.
5. Fill in the App ID details:
   * **Description**: `Divemap App`
   * **Bundle ID**: Select **Explicit** and enter:
     ```
     blue.divemap.app
     ```
6. Scroll down the **Capabilities** list:
   * Check the box for **Sign in with Apple**.
   * Click **Edit** next to Sign in with Apple.
   * Select **Enable as a primary App ID** and click **Save**.
7. Click **Continue**, review your configuration, and click **Register**.

---

## Step 3: Register the Services ID for Web Auth

Apple uses *Services IDs* as the client identifier (`aud` claim) for web Apple JS sign-in.

1. In the **Identifiers** view, locate the dropdown in the top-right corner (which defaults to *App IDs*).
2. Switch the dropdown from *App IDs* to **Services IDs**.
3. Click the blue **`+`** icon.
4. Fill in the Services ID details:
   * **Description**: `Divemap Web Auth`
   * **Identifier**:
     ```
     blue.divemap.app.web
     ```
5. Click **Continue**, then click **Register**.

---

## Step 4: Configure Sign in with Apple on the Services ID

1. From the **Services IDs** list, click on the newly registered **Divemap Web Auth** (`blue.divemap.app.web`).
2. Check the box next to **Sign in with Apple**, then click the **Configure** button beside it.
3. In the modal:
   * **Primary App ID**: Select `blue.divemap.app` (the App ID created in Step 2).
   * **Domains and Subdomains**:
     ```
     divemap.blue
     ```
     *(Note: Do NOT include `https://` or trailing slashes).*
   * **Return URLs** (must match the frontend `redirectURI` exactly; there is **no** backend `/auth/apple/callback` route):
     ```
     https://divemap.blue/login
     https://divemap.blue/register
     https://divemap.blue/profile
     ```
     Do **not** register bare `https://divemap.blue`.
     * Login → `/login`
     * Register → `/register`
     * Profile “Connect Apple Account” → `/profile`
     *(For local development via secure tunneling, also add matching tunnel paths, e.g. `https://xxxx.ngrok-free.app/login`).*
4. Click **Next**, then **Done**.
5. Click **Continue**, then click **Save**.

---

## Step 5 (Optional): Create an Apple Private Key (`.p8`)

Skip this step for the current identity-token + JWKS verification flow.

Create a `.p8` key only when implementing Apple's authorization-code exchange (server-side `client_secret` JWT):

1. In the left sidebar, click **Keys**.
2. Click the blue **`+`** icon to register a new key.
3. **Key Name**: `Divemap Sign In with Apple Key`.
4. Under *Key Capabilities*, check **Sign in with Apple**.
5. Click **Configure** beside it:
   * Under **Primary App ID**, select `blue.divemap.app`.
   * Click **Save**.
6. Click **Continue**, then click **Register**.
7. **Important**:
   * Note down the **Key ID** (10-character string).
   * Click **Download** to save the `.p8` file (e.g. `AuthKey_XXXXXXXXXX.p8`).
   * ⚠️ **Store this file securely!** Apple will never let you download this private key again once you leave this page.

---

## Step 6: Backend Environment Variables (`backend/.env`)

Minimum credentials for the current identity-token flow:

```env
# Apple Sign In Credentials (identity token / JWKS verification)
APPLE_CLIENT_ID="blue.divemap.app.web"           # Services ID from Step 3 (web audience)
APPLE_APP_BUNDLE_ID="blue.divemap.app"           # App ID from Step 2 (native iOS audience)
```

Optional (only if you later add authorization-code / client-secret exchange):

```env
APPLE_TEAM_ID="A1B2C3D4E5"                      # 10-char Team ID from Step 1
APPLE_KEY_ID="XXXXXXXXXX"                       # 10-char Key ID from Step 5
APPLE_PRIVATE_KEY_PATH="/path/to/AuthKey_XXXXXXXXXX.p8"
```

After setting `APPLE_CLIENT_ID` and/or `APPLE_APP_BUNDLE_ID`, restart the backend. `GET /api/v1/auth/config` should then report `apple.enabled=true`.

---

## Step 7: Universal Links (`apple-app-site-association`)

File: `frontend/public/.well-known/apple-app-site-association`

1. Replace the placeholder Team ID in **both** `applinks.details[].appIDs` and `webcredentials.apps`:
   ```
   XXXXXXXXXX.blue.divemap.app  →  <YOUR_10_CHAR_TEAM_ID>.blue.divemap.app
   ```
   Example: `A1B2C3D4E5.blue.divemap.app`.
2. Do **not** use `*.blue.divemap.app` — Apple rejects wildcard app IDs.
3. Nginx already serves this path as `Content-Type: application/json`.
4. Xcode entitlements include `applinks:divemap.blue` and `webcredentials:divemap.blue`.
5. After deploy, validate with Apple’s CDN / [AASA validator](https://search.developer.apple.com/appsearch-validation-tool/).
