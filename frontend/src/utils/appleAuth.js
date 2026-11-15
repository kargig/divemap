import { Capacitor } from '@capacitor/core';
import { SignInWithApple } from '@capacitor-community/apple-sign-in';

class AppleAuth {
  constructor() {
    this.isNative = Capacitor.isNativePlatform();
  }

  /**
   * Whether the Apple Sign In button should be shown.
   * Web requires a Services ID (client_id). Native iOS can use App Bundle ID alone.
   */
  isAvailable(authConfig) {
    if (!authConfig?.apple?.enabled) {
      return false;
    }
    if (authConfig.apple.client_id) {
      return true;
    }
    return this.isNative && Capacitor.getPlatform() === 'ios';
  }

  async loadWebSdk() {
    if (window.AppleID) return;

    return new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src =
        'https://appleid.cdn-apple.com/appleauth/static/jsapi/appleid/1/en_US/appleid.auth.js';
      script.async = true;
      script.onload = () => resolve();
      script.onerror = () => reject(new Error('Failed to load Apple Sign-In SDK'));
      document.head.appendChild(script);
    });
  }

  /**
   * Perform Sign in with Apple on native iOS or web fallback.
   *
   * @param {string|null|undefined} clientId - Apple Services ID for web / optional override for native
   * @param {string} redirectURI - Exact Return URL registered for the Services ID (required for web)
   * @returns {Promise<{identityToken: string, user: Object|null}>}
   */
  async signIn(clientId, redirectURI) {
    if (!redirectURI || typeof redirectURI !== 'string') {
      throw new Error(
        'Apple Sign-In requires an exact redirectURI matching the Services ID Return URL'
      );
    }

    if (this.isNative && Capacitor.getPlatform() === 'ios') {
      const result = await SignInWithApple.authorize({
        clientId: clientId || 'blue.divemap.app',
        redirectURI,
        scopes: 'email name',
      });

      return {
        identityToken: result.response.identityToken,
        user: result.response.givenName
          ? {
              name: {
                firstName: result.response.givenName,
                lastName: result.response.familyName,
              },
            }
          : null,
      };
    }

    if (!clientId) {
      throw new Error('Apple Sign-In client ID is required on web');
    }

    // Web fallback
    await this.loadWebSdk();

    window.AppleID.auth.init({
      clientId,
      scope: 'name email',
      redirectURI,
      usePopup: true,
    });

    const response = await window.AppleID.auth.signIn();

    return {
      identityToken: response.authorization.id_token,
      user: response.user || null,
    };
  }
}

const appleAuth = new AppleAuth();
export default appleAuth;
