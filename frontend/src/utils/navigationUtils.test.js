import { describe, it, expect, vi, beforeEach } from 'vitest';

import { getDirectionsUrl } from './navigationUtils';
import * as shareUtils from './shareUtils';

vi.mock('./shareUtils', () => ({
  isApplePlatform: vi.fn(),
}));

describe('navigationUtils', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('generates Apple Maps URL on iOS / Apple platforms', () => {
    shareUtils.isApplePlatform.mockReturnValue(true);

    const url = getDirectionsUrl({
      latitude: 37.7749,
      longitude: -122.4194,
      label: 'Golden Gate Dive Site',
    });

    expect(url).toBe(
      'https://maps.apple.com/?daddr=37.7749,-122.4194&q=Golden%20Gate%20Dive%20Site'
    );
  });

  it('generates Google Maps Universal Directions URL on Android / other platforms', () => {
    shareUtils.isApplePlatform.mockReturnValue(false);

    const url = getDirectionsUrl({
      latitude: 37.7749,
      longitude: -122.4194,
      label: 'Golden Gate Dive Site',
    });

    expect(url).toBe('https://www.google.com/maps/dir/?api=1&destination=37.7749,-122.4194');
  });
});
