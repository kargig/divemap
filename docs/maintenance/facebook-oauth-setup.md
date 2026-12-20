# Administrator Guide: Facebook Login Setup

This guide walks through the steps required by a Divemap administrator to set up a Facebook (Meta) App and obtain the credentials needed to enable Facebook social login.

---

## 1. Create or Verify Your Meta Developer Account

1. Go to the official [Meta for Developers Portal](https://developers.facebook.com/).
2. Log in with your standard Facebook credentials using the **Log In** link in the top-right corner.
3. **If you have never used the portal before:** You will see a **Get Started** button in the top-right corner. Click it and follow the brief registration wizard (verify your email/mobile number and select "Developer" or "Other" as your occupation).
4. **If you already have a developer account:** You will see a **My Apps** link in the top-right corner instead.

---

## 2. Create a Facebook App using modern Use Cases

Once registered/logged in:
1. Click on **My Apps** in the top-right menu (which navigates to `https://developers.facebook.com/apps/`).
2. Click the prominent, blue **Create App** button in the top-right corner of the apps dashboard.
3. **Select a Use Case:** Meta uses a Use Case-based wizard rather than app types. Select:
   * **Authenticate and request data from users** (This is the dedicated use case for *Facebook Login*).
4. Click **Next**.
5. Select **I want to secure user logins or request profile data from them (Facebook Login)**, then click **Next**.
4. Fill in your App details:
   * **App Name:** `Divemap` (This is shown to users when they consent to log in).
   * **App Contact Email:** Enter an active administrator email.
   * **Business Account:** Optional, can be left unselected unless you already have a verified Meta Business Account.
5. Click **Create App** and enter your password if prompted.

---

## 3. Set Up Facebook Login

1. On the App Dashboard, navigate to **Use cases** or **Products** on the left menu.
2. Find **Facebook Login** and click **Customize** or **Set Up**.
3. Under Facebook Login Settings, configure the following:
   * **Client OAuth Login:** Enabled (`Yes`)
   * **Web OAuth Login:** Enabled (`Yes`)
   * **Enforce HTTPS:** Enabled (`Yes`) (Required for all non-localhost domains)
   * **Embedded Browser OAuth Login:** Enabled (`Yes`)
4. Locate the **Valid OAuth Redirect URIs** field. Enter the fully qualified domains of your environment:
   * **For Local Development:**
     * `http://localhost/`
     * `http://localhost:3000/` (if running frontend standalone)
   * **For Production:**
     * `https://divemap.blue/`
     * `https://www.divemap.blue/`
     * `https://divemap.gr/`
     * `https://www.divemap.gr/`
     * `https://divemap.blue/api/v1/auth/facebook-login` (Redirect target for OAuth state handling)
     * `https://divemap.gr/api/v1/auth/facebook-login` (Redirect target for OAuth state handling)
5. Click **Save Changes** at the bottom of the page.

---

## 4. Scopes & Permissions

By default, Facebook apps have access to the **`public_profile`** permission, which is all Divemap requires.

1. Go to **App Settings** > **Permissions** or **Use Cases** > **Authentication**.
2. Verify that `public_profile` is listed and enabled with **Standard Access**.
3. **DO NOT** request the `email` permission or any other advanced permissions (this avoids needing to submit your app for a lengthy Meta App Review process, keeping configuration simple and highly private).

---

## 5. Retrieve App Credentials

1. Go to **App Settings** > **Basic** in the left sidebar.
2. Copy the **App ID** (this will be used on both the frontend and backend).
3. Locate the **App Secret**, click **Show**, and copy the secret key.
4. Upload an **App Icon** (a square logo representing Divemap) to make the login prompt visually appealing to users.

---

## 6. Configure Server Environment Variables

To activate the integration, update your `.env` configuration files across your deployment environments.

### 6.1. Backend Configuration (`backend/.env`)
Add the Facebook app credentials:
```env
# Facebook OAuth Configuration
FACEBOOK_APP_ID=your_copied_app_id_here
FACEBOOK_APP_SECRET=your_copied_app_secret_here
```

### 6.2. Frontend Configuration (`frontend/.env` or `.env.local`)
Add the Facebook client credential (prefixed with `VITE_` to expose it to the client bundle):
```env
# Facebook Client Configuration
VITE_FACEBOOK_APP_ID=your_copied_app_id_here
```

Restart your Docker containers or redeploy your applications after changing these values.

---

## 7. Go Live Requirements (Production)

By default, your app is in **Development Mode**, meaning only App Administrators, Developers, and registered Test Users can log in. To make Facebook login available to the public:

1. In the **Basic Settings** page, provide:
   * **Privacy Policy URL:** (e.g., `https://divemap.blue/privacy` or `https://divemap.gr/privacy`)
   * **Terms of Service URL:** (e.g., `https://divemap.blue/terms` or `https://divemap.gr/terms`)
   * **User Data Deletion Callback URL:** (This can be a URL displaying deletion instructions, e.g., `https://divemap.blue/privacy#deletion` or a dynamic deletion endpoint).
2. Save your changes.
3. At the top of the dashboard, toggle **App Mode** from **Development** to **Live**.

---

## 8. Compliance: User Data Deletion Instructions

Meta requires you to provide a way for users to request deletion of their Facebook-linked data.
We satisfy this requirement by publishing a section in the **Privacy Policy** indicating that:
1. Users can delete their Divemap accounts directly from their **Profile Settings** page, which automatically purges all connected accounts (`facebook_id`, profiles, etc.).
2. Or, they can navigate to Facebook > Settings & Privacy > Apps and Websites > Divemap > Click **Remove** and request data deletion, which sends an instructional callback.
