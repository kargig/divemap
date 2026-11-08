import { ActionSheet, ActionSheetButtonStyle } from '@capacitor/action-sheet';
import { Capacitor } from '@capacitor/core';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import { confirmDestructiveAction } from './dialogUtils';

vi.mock('@capacitor/core', () => ({
  Capacitor: {
    isNativePlatform: vi.fn(),
  },
}));

vi.mock('@capacitor/action-sheet', () => ({
  ActionSheet: {
    showActions: vi.fn(),
  },
  ActionSheetButtonStyle: {
    Destructive: 'DESTRUCTIVE',
    Cancel: 'CANCEL',
  },
}));

vi.mock('./haptics', () => ({
  default: {
    notificationWarning: vi.fn(),
  },
}));

describe('dialogUtils', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('invokes native ActionSheet on mobile platforms and returns true when destructive option selected', async () => {
    Capacitor.isNativePlatform.mockReturnValue(true);
    ActionSheet.showActions.mockResolvedValue({ index: 0 });

    const confirmed = await confirmDestructiveAction({
      title: 'Delete Account',
      message: 'Are you sure?',
      destructiveText: 'Delete Account',
      cancelText: 'Cancel',
    });

    expect(confirmed).toBe(true);
    expect(ActionSheet.showActions).toHaveBeenCalledWith(
      expect.objectContaining({
        title: 'Delete Account',
        options: expect.arrayContaining([
          expect.objectContaining({ title: 'Delete Account', style: 'DESTRUCTIVE' }),
          expect.objectContaining({ title: 'Cancel', style: 'CANCEL' }),
        ]),
      })
    );
  });

  it('returns false when cancel is chosen in native ActionSheet', async () => {
    Capacitor.isNativePlatform.mockReturnValue(true);
    ActionSheet.showActions.mockResolvedValue({ index: 1 });

    const confirmed = await confirmDestructiveAction({
      title: 'Delete Account',
      message: 'Are you sure?',
    });

    expect(confirmed).toBe(false);
  });

  it('falls back to window.confirm on web platforms', async () => {
    Capacitor.isNativePlatform.mockReturnValue(false);
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(true);

    const confirmed = await confirmDestructiveAction({
      title: 'Delete Item',
      message: 'Permanent deletion',
    });

    expect(confirmed).toBe(true);
    expect(confirmSpy).toHaveBeenCalledWith('Delete Item\n\nPermanent deletion');
  });
});
