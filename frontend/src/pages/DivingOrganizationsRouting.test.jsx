import { render, screen } from '@testing-library/react';
import React from 'react';
import { HelmetProvider } from 'react-helmet-async';
import { QueryClient, QueryClientProvider } from 'react-query';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { vi, describe, it, expect, beforeEach } from 'vitest';

import CertificationComparePage from './CertificationComparePage';
import CertificationDetailsPage from './CertificationDetailsPage';
import DivingOrganizationPage from './DivingOrganizationPage';
import DivingOrganizationsPage from './DivingOrganizationsPage';

vi.mock('../api', () => ({
  default: {
    get: vi.fn().mockResolvedValue({
      data: {
        id: 1,
        name: 'PADI',
        acronym: 'PADI',
        slug: 'padi',
        status: 'active',
        max_depth: '18m',
        category: 'Recreational',
        nodes: [],
        edges: [],
        tracks: [],
        headers: [{ id: 1, name: 'Tec 50' }],
        rows: [{ key: 'max_depth', label: 'Max Depth', values: ['50m'], highlight_diff: false }],
        precursors: [],
        unlocked: [],
      },
    }),
  },
}));

describe('Diving Organizations and Certifications Routing', () => {
  let queryClient;

  beforeEach(() => {
    queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false, cacheTime: 0 },
      },
    });
  });

  it('renders agency profile page for /resources/diving-organizations/:orgSlug', async () => {
    render(
      <HelmetProvider>
        <QueryClientProvider client={queryClient}>
          <MemoryRouter initialEntries={['/resources/diving-organizations/padi']}>
            <Routes>
              <Route
                path='/resources/diving-organizations/:orgSlug'
                element={<DivingOrganizationPage />}
              />
            </Routes>
          </MemoryRouter>
        </QueryClientProvider>
      </HelmetProvider>
    );

    expect(await screen.findByTestId('diving-organization-page')).toBeDefined();
  });

  it('renders certification details page for /resources/diving-organizations/:orgSlug/certifications/:certSlug', async () => {
    render(
      <HelmetProvider>
        <QueryClientProvider client={queryClient}>
          <MemoryRouter
            initialEntries={['/resources/diving-organizations/padi/certifications/tec-50']}
          >
            <Routes>
              <Route
                path='/resources/diving-organizations/:orgSlug/certifications/:certSlug'
                element={<CertificationDetailsPage />}
              />
            </Routes>
          </MemoryRouter>
        </QueryClientProvider>
      </HelmetProvider>
    );

    expect(await screen.findByTestId('certification-details-page')).toBeDefined();
  });

  it('renders comparison page for /resources/certifications/compare', async () => {
    render(
      <HelmetProvider>
        <QueryClientProvider client={queryClient}>
          <MemoryRouter
            initialEntries={['/resources/certifications/compare?certs=tec-50,extended-range']}
          >
            <Routes>
              <Route
                path='/resources/certifications/compare'
                element={<CertificationComparePage />}
              />
            </Routes>
          </MemoryRouter>
        </QueryClientProvider>
      </HelmetProvider>
    );

    expect(await screen.findByTestId('certification-compare-page')).toBeDefined();
  });
});
