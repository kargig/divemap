import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi } from 'vitest';

import ProfileCompactHeader from './ProfileCompactHeader';

describe('ProfileCompactHeader', () => {
  const mockUser = {
    username: 'deepdiver',
    is_admin: true,
    is_moderator: false,
    created_at: '2024-01-15T12:00:00Z',
  };

  it('renders user identity, admin badge, and action buttons', () => {
    const onOpenAvatarModal = vi.fn();
    render(
      <MemoryRouter>
        <ProfileCompactHeader user={mockUser} onOpenAvatarModal={onOpenAvatarModal} />
      </MemoryRouter>
    );

    expect(screen.getByText('deepdiver')).toBeInTheDocument();
    expect(screen.getByText('Administrator')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /view public profile/i })).toHaveAttribute(
      'href',
      '/users/deepdiver'
    );

    const changePhotoBtn = screen.getByRole('button', { name: /change photo/i });
    expect(changePhotoBtn).toBeInTheDocument();
    fireEvent.click(changePhotoBtn);
    expect(onOpenAvatarModal).toHaveBeenCalledTimes(1);
  });

  it('renders moderator badge correctly', () => {
    const modUser = {
      ...mockUser,
      is_admin: false,
      is_moderator: true,
    };
    render(
      <MemoryRouter>
        <ProfileCompactHeader user={modUser} onOpenAvatarModal={vi.fn()} />
      </MemoryRouter>
    );

    expect(screen.getByText('Moderator')).toBeInTheDocument();
  });

  it('renders diver badge for regular user', () => {
    const regUser = {
      ...mockUser,
      is_admin: false,
      is_moderator: false,
    };
    render(
      <MemoryRouter>
        <ProfileCompactHeader user={regUser} onOpenAvatarModal={vi.fn()} />
      </MemoryRouter>
    );

    expect(screen.getByText('Diver')).toBeInTheDocument();
  });
});
