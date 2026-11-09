import { render, screen } from '@testing-library/react';
import React from 'react';
import { QueryClient, QueryClientProvider } from 'react-query';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach } from 'vitest';

import Dives from './Dives';

vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({
    user: { id: 1, username: 'tester', is_admin: false },
    isAuthenticated: true,
  }),
}));

vi.mock('../services/dives', async importOriginal => {
  const actual = await importOriginal();
  return {
    ...actual,
    getUserDives: vi.fn(),
    deleteDive: vi.fn(),
  };
});

vi.mock('../services/diveSites', () => ({
  getUniqueCountries: vi.fn().mockResolvedValue([]),
}));

vi.mock('../api', () => ({
  default: {
    get: vi.fn().mockResolvedValue({ data: [] }),
    put: vi.fn().mockResolvedValue({ data: {} }),
  },
}));

vi.mock('../components/SEO', () => ({
  default: () => null,
}));

describe('Dives - Author and Avatar display', () => {
  let queryClient;

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
  });

  const renderComponent = (initialEntries = ['/dives']) =>
    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={initialEntries}>
          <Dives />
        </MemoryRouter>
      </QueryClientProvider>
    );

  it('renders author username and avatar linked to user profile in list view', async () => {
    const apiModule = (await import('../api')).default;
    apiModule.get.mockImplementation(url => {
      if (url.includes('/api/v1/dives/')) {
        return Promise.resolve({
          data: {
            items: [
              {
                id: 101,
                user_id: 2,
                user_username: 'aquadiver',
                avatar_full_url: 'https://images.divemap.blue/avatar1.jpg',
                name: 'Morning Reef Dive',
                dive_date: '2026-10-12',
                duration: 45,
                max_depth: 22.0,
                is_private: false,
              },
            ],
            total: 1,
            page: 1,
            size: 50,
            has_next_page: false,
          },
        });
      }
      return Promise.resolve({ data: [] });
    });

    renderComponent();

    // Verify username is rendered and linked to profile
    const userLink = await screen.findByRole('link', { name: /aquadiver/i });
    expect(userLink).toBeInTheDocument();
    expect(userLink).toHaveAttribute('href', '/users/aquadiver');

    // Verify avatar image is rendered with src
    const avatarImg = screen.getByRole('img', { name: /aquadiver/i });
    expect(avatarImg).toBeInTheDocument();
    expect(avatarImg).toHaveAttribute('src', 'https://images.divemap.blue/avatar1.jpg');
  });

  it('renders author username and avatar in grid view', async () => {
    const apiModule = (await import('../api')).default;
    apiModule.get.mockImplementation(url => {
      if (url.includes('/api/v1/dives/')) {
        return Promise.resolve({
          data: {
            items: [
              {
                id: 102,
                user_id: 3,
                user_username: 'oceanexplorer',
                avatar_full_url: null,
                avatar_url: null,
                name: 'Night Dive Adventure',
                dive_date: '2026-10-15',
                duration: 50,
                max_depth: 18.0,
                is_private: false,
              },
            ],
            total: 1,
            page: 1,
            size: 50,
            has_next_page: false,
          },
        });
      }
      return Promise.resolve({ data: [] });
    });

    renderComponent(['/dives?view=grid']);

    // Verify username link in grid view
    const userLink = await screen.findByRole('link', { name: /oceanexplorer/i });
    expect(userLink).toBeInTheDocument();
    expect(userLink).toHaveAttribute('href', '/users/oceanexplorer');

    // Verify fallback initials avatar for user without avatar_url
    expect(screen.getByText('O')).toBeInTheDocument();
  });
});
