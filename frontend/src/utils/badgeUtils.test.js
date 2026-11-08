import { Capacitor } from '@capacitor/core';
import { Badge } from '@capawesome/capacitor-badge';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import { setBadgeCount, clearBadge } from './badgeUtils';

vi.mock('@capacitor/core', () => ({
  Capacitor: {
    isNativePlatform: vi.fn(),
  },
}));

vi.mock('@capawesome/capacitor-badge', () => ({
  Badge: {
    set: vi.fn().mockResolvedValue(undefined),
    clear: vi.fn().mockResolvedValue(undefined),
  },
}));

describe('badgeUtils', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe('native platform', () => {
    beforeEach(() => {
      Capacitor.isNativePlatform.mockReturnValue(true);
    });

    it('sets badge count when count > 0', async () => {
      await setBadgeCount(5);
      expect(Badge.set).toHaveBeenCalledWith({ count: 5 });
    });

    it('clears badge when count is 0', async () => {
      await setBadgeCount(0);
      expect(Badge.clear).toHaveBeenCalled();
    });

    it('clears badge via clearBadge()', async () => {
      await clearBadge();
      expect(Badge.clear).toHaveBeenCalled();
    });
  });

  describe('web / PWA platform (W3C Badging API)', () => {
    beforeEach(() => {
      Capacitor.isNativePlatform.mockReturnValue(false);
      navigator.setAppBadge = vi.fn().mockResolvedValue(undefined);
      navigator.clearAppBadge = vi.fn().mockResolvedValue(undefined);
    });

    it('sets app badge via navigator.setAppBadge when count > 0', async () => {
      await setBadgeCount(3);
      expect(navigator.setAppBadge).toHaveBeenCalledWith(3);
      expect(Badge.set).not.toHaveBeenCalled();
    });

    it('clears app badge via navigator.clearAppBadge when count is 0', async () => {
      await setBadgeCount(0);
      expect(navigator.clearAppBadge).toHaveBeenCalled();
    });
  });
});
