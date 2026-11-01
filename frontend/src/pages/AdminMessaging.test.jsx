import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import { HelmetProvider } from 'react-helmet-async';
import { QueryClient, QueryClientProvider } from 'react-query';
import { BrowserRouter } from 'react-router-dom';
import { describe, it, expect, vi, beforeEach, beforeAll } from 'vitest';

import * as api from '../api';

import AdminMessaging from './AdminMessaging';

vi.mock('../api');

beforeAll(() => {
  window.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };

  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    value: vi.fn().mockImplementation(query => ({
      matches: false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
});

describe('AdminMessaging Page', () => {
  let queryClient;

  const mockAnalyticsData = {
    summary: {
      total_rooms: 15,
      total_messages: 45,
      active_users: 4,
      direct_rooms: 8,
      center_rooms: 5,
      group_rooms: 2,
      messages_last_24h: 3,
      messages_last_7d: 12,
      messages_last_30d: 30,
    },
    active_users: [
      {
        user_id: 1,
        username: 'admin',
        name: 'The Admin',
        avatar_url: null,
        messages_sent: 25,
        rooms_participated: 5,
        last_message_at: '2026-10-30T12:00:00Z',
      },
      {
        user_id: 6,
        username: 'kargig',
        name: 'George',
        avatar_url: null,
        messages_sent: 20,
        rooms_participated: 4,
        last_message_at: '2026-10-31T15:30:00Z',
      },
    ],
  };

  beforeEach(() => {
    vi.clearAllMocks();
    queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    api.getAdminMessagingAnalytics.mockResolvedValue(mockAnalyticsData);
  });

  it('renders summary KPI metrics and active user leaderboard table', async () => {
    render(
      <HelmetProvider>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <AdminMessaging />
          </BrowserRouter>
        </QueryClientProvider>
      </HelmetProvider>
    );

    expect(screen.getByText('Messaging Analytics')).toBeInTheDocument();
    expect(screen.getByText('Total Messages')).toBeInTheDocument();
    expect(screen.getByText('Total Chat Rooms')).toBeInTheDocument();
    expect(screen.getByText('Active Messengers')).toBeInTheDocument();

    // Verify values from mock
    expect(await screen.findByText('45')).toBeInTheDocument();
    expect(screen.getByText('15')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();

    // Verify leaderboard content
    expect(await screen.findByText('25 sent')).toBeInTheDocument();
    expect(screen.getByText('20 sent')).toBeInTheDocument();
    expect(screen.getByText('The Admin')).toBeInTheDocument();
    expect(screen.getByText('George')).toBeInTheDocument();
  });

  it('filters users using search input', async () => {
    render(
      <HelmetProvider>
        <QueryClientProvider client={queryClient}>
          <BrowserRouter>
            <AdminMessaging />
          </BrowserRouter>
        </QueryClientProvider>
      </HelmetProvider>
    );

    expect(await screen.findByText('The Admin')).toBeInTheDocument();
    expect(screen.getByText('George')).toBeInTheDocument();

    const searchInput = screen.getByPlaceholderText(/search username/i);
    fireEvent.change(searchInput, { target: { value: 'kargig' } });

    expect(screen.getByText('George')).toBeInTheDocument();
    expect(screen.queryByText('The Admin')).not.toBeInTheDocument();
  });
});
