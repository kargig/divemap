import { Browser } from '@capacitor/browser';
import { Capacitor } from '@capacitor/core';

/**
 * Open external web links in a native in-app browser view
 * (SFSafariViewController on iOS, Chrome Custom Tabs on Android)
 * with a native toolbar and "Done" button to keep the user inside Divemap.
 *
 * Falls back to standard window.open in web browsers.
 *
 * @param {string} url - The outbound URL to open
 * @param {object} [options] - Additional options
 */
export async function openExternalUrl(url, options = {}) {
  if (!url || typeof url !== 'string') return;

  const targetUrl = url.trim();
  if (!targetUrl.startsWith('http://') && !targetUrl.startsWith('https://')) {
    window.location.href = targetUrl;
    return;
  }

  if (Capacitor.isNativePlatform()) {
    try {
      await Browser.open({
        url: targetUrl,
        presentationStyle: options.presentationStyle || 'popover',
        toolbarColor: options.toolbarColor || '#0072B2',
      });
      return;
    } catch (err) {
      console.warn('Native in-app browser failed, falling back to window.open:', err);
    }
  }

  // Standard web browser fallback
  window.open(targetUrl, '_blank', 'noopener,noreferrer');
}

export default openExternalUrl;
