import { Capacitor } from '@capacitor/core';
import { Haptics, ImpactStyle, NotificationType } from '@capacitor/haptics';

const canVibrate = () =>
  typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function';

const webVibrate = pattern => {
  if (canVibrate()) {
    try {
      navigator.vibrate(pattern);
    } catch (_) {
      // Graceful no-op if vibration is blocked or restricted
    }
  }
};

/**
 * Haptic feedback utility providing tactile physical feedback on native iOS and Android.
 * Automatically falls back to standard W3C navigator.vibrate() on mobile web, PWA, and TWA,
 * and gracefully no-ops on desktop or unsupported devices.
 */
export const haptics = {
  /** Light impact for primary button taps, tab navigation, bookmarking */
  async impactLight() {
    if (Capacitor.isNativePlatform()) {
      try {
        await Haptics.impact({ style: ImpactStyle.Light });
        return;
      } catch (_) {
        // Fallback to web vibration
      }
    }
    webVibrate(15);
  },

  /** Medium impact for toggles, drawers, and modal launches */
  async impactMedium() {
    if (Capacitor.isNativePlatform()) {
      try {
        await Haptics.impact({ style: ImpactStyle.Medium });
        return;
      } catch (_) {
        // Fallback to web vibration
      }
    }
    webVibrate(25);
  },

  /** Selection tick for sliders, steppers, and picker adjustments */
  async selectionChanged() {
    if (Capacitor.isNativePlatform()) {
      try {
        await Haptics.selectionChanged();
        return;
      } catch (_) {
        // Fallback to web vibration
      }
    }
    webVibrate(8);
  },

  /** Success pulse when saving a dive log, rating, or completing an action */
  async notificationSuccess() {
    if (Capacitor.isNativePlatform()) {
      try {
        await Haptics.notification({ type: NotificationType.Success });
        return;
      } catch (_) {
        // Fallback to web vibration
      }
    }
    webVibrate([20, 50, 20]);
  },

  /** Warning pulse for destructive actions or confirmation modals */
  async notificationWarning() {
    if (Capacitor.isNativePlatform()) {
      try {
        await Haptics.notification({ type: NotificationType.Warning });
        return;
      } catch (_) {
        // Fallback to web vibration
      }
    }
    webVibrate([30, 40, 30]);
  },

  /** Error buzz when validation fails or request is rejected */
  async notificationError() {
    if (Capacitor.isNativePlatform()) {
      try {
        await Haptics.notification({ type: NotificationType.Error });
        return;
      } catch (_) {
        // Fallback to web vibration
      }
    }
    webVibrate([40, 40, 40, 40, 40]);
  },
};

export default haptics;
