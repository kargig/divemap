import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import DiveSiteCertificationBanner from './DiveSiteCertificationBanner';

const mockUseAuth = vi.fn();
vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => mockUseAuth(),
}));

describe('DiveSiteCertificationBanner', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders nothing when user is not logged in', () => {
    mockUseAuth.mockReturnValue({ user: null });
    const { container } = render(
      <DiveSiteCertificationBanner diveSite={{ id: 1, name: 'Zenobia' }} />
    );
    expect(container.firstChild).toBeNull();
  });

  it('renders nothing when dive site is deleted/archived', () => {
    mockUseAuth.mockReturnValue({ user: { id: 1, username: 'testdiver' } });
    const { container } = render(
      <DiveSiteCertificationBanner
        diveSite={{ id: 1, name: 'Zenobia', deleted_at: '2026-01-01' }}
      />
    );
    expect(container.firstChild).toBeNull();
  });

  it('renders banner for logged-in user and dispatches chat event on click', () => {
    mockUseAuth.mockReturnValue({ user: { id: 1, username: 'testdiver' } });
    const dispatchSpy = vi.spyOn(window, 'dispatchEvent');

    render(<DiveSiteCertificationBanner diveSite={{ id: 42, name: 'HMHS Britannic' }} />);

    expect(screen.getByTestId('dive-site-cert-banner')).toBeInTheDocument();
    expect(screen.getByText(/Check Your Certification Eligibility/i)).toBeInTheDocument();
    expect(screen.getByText('HMHS Britannic')).toBeInTheDocument();

    const button = screen.getByRole('button', { name: /Check Eligibility/i });
    fireEvent.click(button);

    expect(dispatchSpy).toHaveBeenCalledTimes(1);
    const event = dispatchSpy.mock.calls[0][0];
    expect(event.type).toBe('divemap:open-ai-chat');
    expect(event.detail.prompt).toContain('HMHS Britannic');
    expect(event.detail.prompt).toContain('Can I dive at');
  });
});
