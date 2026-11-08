import { render } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import * as shareUtils from '../../utils/shareUtils';

import AdaptiveShareIcon from './AdaptiveShareIcon';

vi.mock('../../utils/shareUtils', async importOriginal => {
  const actual = await importOriginal();
  return {
    ...actual,
    isApplePlatform: vi.fn(),
  };
});

describe('AdaptiveShareIcon', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders Apple-style Share icon (square with upward arrow) on iOS/Apple platforms', () => {
    shareUtils.isApplePlatform.mockReturnValue(true);
    const { container } = render(<AdaptiveShareIcon className='test-icon' />);

    const svg = container.querySelector('svg');
    expect(svg).toBeInTheDocument();
    expect(svg).toHaveClass('lucide-share');
    expect(svg).toHaveClass('test-icon');
  });

  it('renders Android-style Share2 icon (connected network nodes) on Android and other platforms', () => {
    shareUtils.isApplePlatform.mockReturnValue(false);
    const { container } = render(<AdaptiveShareIcon className='test-icon' />);

    const svg = container.querySelector('svg');
    expect(svg).toBeInTheDocument();
    expect(svg).toHaveClass('lucide-share-2');
    expect(svg).toHaveClass('test-icon');
  });
});
