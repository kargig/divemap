import { render, screen } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { describe, it, expect } from 'vitest';

import ProfileStatsDashboard from './ProfileStatsDashboard';

describe('ProfileStatsDashboard', () => {
  const mockUser = { username: 'testdiver', number_of_dives: 50 };
  const mockStats = {
    dives_created: 100,
    buddy_dives_count: 10,
    unique_dive_sites_logged: 15,
    dive_sites_created: 5,
    dive_sites_rated: 8,
    comments_posted: 12,
  };
  const mockCerts = [
    { id: 1, is_active: true },
    { id: 2, is_active: false },
  ];

  it('renders all metrics accurately including computed total dives', () => {
    render(
      <MemoryRouter>
        <ProfileStatsDashboard user={mockUser} userStats={mockStats} certifications={mockCerts} />
      </MemoryRouter>
    );

    // Total dives: 50 prior + 100 logged + 10 buddy = 160
    expect(screen.getByText('160')).toBeInTheDocument();
    expect(screen.getByText('Total Dives')).toBeInTheDocument();
    expect(screen.getByText('100')).toBeInTheDocument(); // Logged on divemap
    expect(screen.getByText('10')).toBeInTheDocument(); // Buddy dives
    expect(screen.getByText('50')).toBeInTheDocument(); // Prior dives
    expect(screen.getAllByText('15').length).toBe(2); // Sites visited (top banner + breakdown)
    expect(screen.getAllByText('5').length).toBe(2); // Sites created (top banner + breakdown)
    expect(screen.getByText('8')).toBeInTheDocument(); // Sites rated
    expect(screen.getByText('12')).toBeInTheDocument(); // Comments posted
    expect(screen.getAllByText('1').length).toBe(2); // Active certs count (top banner + breakdown)
  });

  it('renders links to dives, dive sites, ratings, and comments', () => {
    render(
      <MemoryRouter>
        <ProfileStatsDashboard user={mockUser} userStats={mockStats} certifications={mockCerts} />
      </MemoryRouter>
    );

    expect(screen.getByRole('link', { name: /^100$/i })).toHaveAttribute(
      'href',
      '/dives?my_dives=true'
    );
    expect(screen.getByRole('link', { name: /^5$/i })).toHaveAttribute(
      'href',
      '/dive-sites?my_dive_sites=true'
    );
    expect(screen.getByRole('link', { name: /^8$/i })).toHaveAttribute('href', '/profile/ratings');
    expect(screen.getByRole('link', { name: /^12$/i })).toHaveAttribute(
      'href',
      '/profile/comments'
    );
  });

  it('handles missing or undefined stats gracefully with 0 defaults', () => {
    render(
      <MemoryRouter>
        <ProfileStatsDashboard user={null} userStats={null} certifications={[]} />
      </MemoryRouter>
    );

    expect(screen.getByText('Total Dives')).toBeInTheDocument();
    const zeroElements = screen.getAllByText('0');
    expect(zeroElements.length).toBeGreaterThan(0);
  });
});
