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
    get: vi.fn().mockImplementation(url => {
      if (url.endsWith('/api/v1/diving-organizations/')) {
        return Promise.resolve({
          data: [
            {
              id: 1,
              name: 'Scuba Schools International',
              acronym: 'SSI',
              description: 'Global diving organization',
              website: 'https://www.divessi.com',
            },
            {
              id: 2,
              name: 'Professional Association of Diving Instructors',
              acronym: 'PADI',
              description: 'PADI organization',
              website: 'https://www.padi.com',
            },
          ],
        });
      }
      return Promise.resolve({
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
      });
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

  it('renders diving organizations directory without obsolete flyover book button', async () => {
    render(
      <HelmetProvider>
        <QueryClientProvider client={queryClient}>
          <MemoryRouter initialEntries={['/resources/diving-organizations']}>
            <Routes>
              <Route path='/resources/diving-organizations' element={<DivingOrganizationsPage />} />
            </Routes>
          </MemoryRouter>
        </QueryClientProvider>
      </HelmetProvider>
    );

    expect(await screen.findByText('Scuba Schools International')).toBeDefined();
    expect(screen.getAllByText('SSI').length).toBeGreaterThan(0);

    // Verify obsolete flyover button 'View certifications' is NOT present
    expect(screen.queryByTitle('View certifications')).toBeNull();
  });
});
