import { ActionSheet, ActionSheetButtonStyle } from '@capacitor/action-sheet';
import { Capacitor } from '@capacitor/core';

import haptics from './haptics';

/**
 * Present a native Action Sheet on mobile (iOS / Android) for destructive confirmations,
 * or fallback to window.confirm in standard web browsers.
 *
 * @param {object} params
 * @param {string} params.title - Title header
 * @param {string} params.message - Descriptive warning message
 * @param {string} [params.destructiveText] - Button label for destructive action (e.g. "Delete Account")
 * @param {string} [params.cancelText] - Button label for cancellation (e.g. "Cancel")
 * @returns {Promise<boolean>} True if user confirmed the action, false otherwise
 */
export async function confirmDestructiveAction({
  title,
  message,
  destructiveText = 'Delete',
  cancelText = 'Cancel',
}) {
  haptics.notificationWarning();

  if (Capacitor.isNativePlatform()) {
    try {
      const result = await ActionSheet.showActions({
        title,
        message,
        options: [
          {
            title: destructiveText,
            style: ActionSheetButtonStyle.Destructive,
          },
          {
            title: cancelText,
            style: ActionSheetButtonStyle.Cancel,
          },
        ],
      });

      // Index 0 corresponds to destructiveText
      return result.index === 0;
    } catch (_) {
      // In case native action sheet fails, fallback to window.confirm
    }
  }

  // Web fallback
  if (typeof window !== 'undefined' && typeof window.confirm === 'function') {
    return window.confirm(`${title}

${message}`);
  }

  return false;
}

export default confirmDestructiveAction;
