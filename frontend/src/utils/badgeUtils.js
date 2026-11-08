import { Capacitor } from '@capacitor/core';
import { Badge } from '@capawesome/capacitor-badge';

/**
 * Update the app icon badge count on the home screen.
 * Works natively on iOS and Android via @capawesome/capacitor-badge,
 * and on modern desktop/mobile browsers via W3C App Badging API.
 *
 * @param {number} count - Unread notification / message count
 */
export async function setBadgeCount(count) {
  const numericCount = Math.max(0, parseInt(count, 10) || 0);

  if (Capacitor.isNativePlatform()) {
    try {
      if (numericCount > 0) {
        await Badge.set({ count: numericCount });
      } else {
        await Badge.clear();
      }
      return;
    } catch (_) {
      // Graceful fallback
    }
  }

  // W3C App Badging API (PWA and modern desktop/mobile web)
  if (typeof navigator !== 'undefined') {
    try {
      if (numericCount > 0 && typeof navigator.setAppBadge === 'function') {
        await navigator.setAppBadge(numericCount);
      } else if (typeof navigator.clearAppBadge === 'function') {
        await navigator.clearAppBadge();
      }
    } catch (_) {
      // Graceful no-op if badging is not permitted
    }
  }
}

/**
 * Clear the app icon badge from the home screen
 */
export async function clearBadge() {
  await setBadgeCount(0);
}

export default setBadgeCount;
