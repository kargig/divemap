# Apple App Store Submission & Metadata Guide

This document contains the exact product page copy, metadata, and App Store Privacy Nutrition Label answers required for submitting Divemap to **App Store Connect**.

---

## 1. App Store Listing Metadata

| Field | Requirement | Divemap Value | Character Count |
| :--- | :--- | :--- | :--- |
| **App Name** | Max 30 chars | `Divemap - Scuba Dive Sites` | 26 / 30 |
| **Subtitle** | Max 30 chars | `Explore, Log & Rate Dives` | 25 / 30 |
| **Primary Category** | Apple taxonomy | `Sports` | — |
| **Secondary Category** | Apple taxonomy | `Travel` | — |
| **Content / Age Rating**| Questionnaire | `4+` (No objectionable material) | — |
| **Keywords** | Max 100 chars (comma-separated, no spaces after commas) | `scuba,diving,dive log,dive sites,dive centers,logbook,reef,wreck,decompression,nitrox,dive map` | 94 / 100 |

### URLs
* **Support URL**: `https://divemap.blue/help`
* **Marketing URL**: `https://divemap.blue/`
* **Privacy Policy URL**: `https://divemap.blue/privacy`

---

## 2. Store Descriptions

### Promotional Text (Max 170 chars, editable without new build)
> Discover thousands of scuba dive sites and dive centers worldwide. Log your dives with detailed telemetry and share beautiful social cards with your dive buddies.

### Full Description (Max 4,000 chars)
```text
Divemap is the community-driven platform for scuba divers worldwide. Explore global dive sites, discover certified diving centers, log your underwater adventures, and connect with divers across the globe.

EXPLORE & DISCOVER
• Interactive global map of coastal and offshore dive sites
• Real-time marine weather, wind conditions, and water temperatures
• Comprehensive dive site information: max depth, entry points, marine life, and difficulty ratings
• Verified reviews and underwater photos from fellow divers

DIVE LOGGING & TELEMETRY
• Seamless dive logging: record dates, entry/exit times, depths, visibility, water temperatures, and gear configurations
• Import dive profiles from popular dive computers (Shearwater, Subsurface, and standard formats)
• Visualize your dive profiles with interactive depth curves and decompression checkpoints
• Organize your favorite dives into custom curated lists

COMMUNITY & SOCIAL SHARING
• Connect with dive buddies and message divers in your area
• Create beautiful, high-resolution social share cards with dive profiles and stats to post directly on Instagram, WhatsApp, or Stories
• Share dive routes and underwater points of interest

DIVING CENTERS & DIRECTORIES
• Discover certified dive shops and technical facilities worldwide
• View offerings, boat schedules, and rental equipment details
• Official certification roadmap guides across top training agencies (PADI, SSI, NAUI, TDI, and more)

Built by divers, for divers. Dive safe and explore the blue.
```

---

## 3. App Store Privacy Nutrition Labels

In App Store Connect under **App Privacy**, answer the questions as follows:

### Does this app collect data?
* **Answer**: `Yes`

### Data Types Collected:

#### 1. Location
* **Types**: `Precise Location` & `Coarse Location`
* **Purpose**: `App Functionality` (Locating nearby dive sites and diving centers on the map).
* **Linked to User**: `No` (Location coordinates are used ephemerally in searches unless saving a user-authored dive site).
* **Used for Tracking**: `No`

#### 2. Contact Info
* **Types**: `Name` & `Email Address`
* **Purpose**: `App Functionality` (Account authentication, password reset, administrative notifications).
* **Linked to User**: `Yes`
* **Used for Tracking**: `No`

#### 3. User Content
* **Types**: `Photos or Videos` & `Customer Support / In-App Messages`
* **Purpose**: `App Functionality` (Uploading dive photos, avatar pictures, dive log entries, buddy chat).
* **Linked to User**: `Yes`
* **Used for Tracking**: `No`

#### 4. Identifiers
* **Types**: `User ID`
* **Purpose**: `App Functionality` (Managing sessions, authentication tokens, and user profiles).
* **Linked to User**: `Yes`
* **Used for Tracking**: `No`

### Tracking Declaration
* **Does your app track users across third-party websites or apps?**: **`No`**

---

## 4. App Review Information (Reviewer Notes)

Provide this in the **App Review Information** section:

* **Demo Account**:
  * **Username / Email**: `apple-reviewer@divemap.blue`
  * **Password**: `[SECURE_REVIEW_PASSWORD]`
* **Review Notes**:
  ```text
  Welcome to Divemap!
  
  Testing Notes:
  1. Login: You can sign in using either the demo credentials above or with "Sign in with Apple".
  2. Location: When prompted for location permissions, granting access allows the interactive map to automatically center on nearby dive sites.
  3. Photo Upload: File and camera permissions are requested when adding a photo to a dive log or customizing a profile avatar.
  4. Account Deletion: In compliance with Guideline 5.1.1(v), users can permanently delete their account at any time by navigating to Profile -> Danger Zone -> "Delete Account".
  ```
