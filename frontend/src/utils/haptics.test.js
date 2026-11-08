import { Capacitor } from '@capacitor/core';
import { Haptics } from '@capacitor/haptics';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import { haptics } from './haptics';

vi.mock('@capacitor/core', () => ({
  Capacitor: {
    isNativePlatform: vi.fn(),
  },
}));

vi.mock('@capacitor/haptics', () => ({
  Haptics: {
    impact: vi.fn().mockResolvedValue(undefined),
    selectionChanged: vi.fn().mockResolvedValue(undefined),
    notification: vi.fn().mockResolvedValue(undefined),
  },
  ImpactStyle: {
    Light: 'LIGHT',
    Medium: 'MEDIUM',
    Heavy: 'HEAVY',
  },
  NotificationType: {
    Success: 'SUCCESS',
    Warning: 'WARNING',
    Error: 'ERROR',
  },
}));

describe('haptics utility', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('web / PWA / TWA environment (fallback to navigator.vibrate)', () => {
    beforeEach(() => {
      Capacitor.isNativePlatform.mockReturnValue(false);
      navigator.vibrate = vi.fn();
    });

    it('triggers web vibration on impactLight', async () => {
      await haptics.impactLight();
      expect(navigator.vibrate).toHaveBeenCalledWith(15);
      expect(Haptics.impact).not.toHaveBeenCalled();
    });

    it('triggers web vibration on impactMedium', async () => {
      await haptics.impactMedium();
      expect(navigator.vibrate).toHaveBeenCalledWith(25);
    });

    it('triggers 8ms tick on selectionChanged for sliders', async () => {
      await haptics.selectionChanged();
      expect(navigator.vibrate).toHaveBeenCalledWith(8);
    });

    it('triggers double-pulse on notificationSuccess', async () => {
      await haptics.notificationSuccess();
      expect(navigator.vibrate).toHaveBeenCalledWith([20, 50, 20]);
    });
  });

  describe('native Capacitor environment (iOS / Android native)', () => {
    beforeEach(() => {
      Capacitor.isNativePlatform.mockReturnValue(true);
      navigator.vibrate = vi.fn();
    });

    it('calls Haptics.impact on impactLight', async () => {
      await haptics.impactLight();
      expect(Haptics.impact).toHaveBeenCalledWith({ style: 'LIGHT' });
      expect(navigator.vibrate).not.toHaveBeenCalled();
    });

    it('calls Haptics.selectionChanged on selectionChanged', async () => {
      await haptics.selectionChanged();
      expect(Haptics.selectionChanged).toHaveBeenCalled();
      expect(navigator.vibrate).not.toHaveBeenCalled();
    });
  });
});
