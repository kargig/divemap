import { render, screen, cleanup } from '@testing-library/react';
import { HelmetProvider } from 'react-helmet-async';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

import NotFound from './NotFound';

const flush = () => new Promise(resolve => setTimeout(resolve, 0));

const renderNotFound = () =>
  render(
    <MemoryRouter>
      <HelmetProvider>
        <NotFound />
      </HelmetProvider>
    </MemoryRouter>
  );

describe('NotFound', () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    delete navigator.serviceWorker;
  });

  test('renders the 404 page when there is no service worker', () => {
    renderNotFound();
    expect(screen.getByText('Page Not Found')).toBeTruthy();
    expect(screen.getByRole('link', { name: /Go Home/i })).toBeTruthy();
  });

  test('forces a service worker update check once when mounted', async () => {
    const update = vi.fn().mockResolvedValue(undefined);
    const addEventListener = vi.fn();
    const removeEventListener = vi.fn();
    Object.defineProperty(navigator, 'serviceWorker', {
      value: {
        addEventListener,
        removeEventListener,
        getRegistration: vi.fn().mockResolvedValue({ update }),
      },
      configurable: true,
    });

    renderNotFound();
    await flush();

    expect(navigator.serviceWorker.getRegistration).toHaveBeenCalled();
    expect(update).toHaveBeenCalledTimes(1);
    expect(addEventListener).toHaveBeenCalledWith('controllerchange', expect.any(Function));
  });

  test('marks the path as self-healed when a new worker takes control, once', async () => {
    // jsdom cannot perform the real navigation, so this asserts the guard
    // state; the reload itself is verified end to end against a real
    // service worker in a browser.
    const update = vi.fn().mockResolvedValue(undefined);
    vi.spyOn(console, 'error').mockImplementation(() => {});
    const listeners = {};
    Object.defineProperty(navigator, 'serviceWorker', {
      value: {
        addEventListener: vi.fn((type, cb) => {
          listeners[type] = cb;
        }),
        removeEventListener: vi.fn(),
        getRegistration: vi.fn().mockResolvedValue({ update }),
      },
      configurable: true,
    });

    renderNotFound();
    await flush();

    listeners.controllerchange();
    expect(window.sessionStorage.getItem(`sw-self-heal:${window.location.pathname}`)).toBe('1');

    listeners.controllerchange();
    expect(window.sessionStorage.getItem(`sw-self-heal:${window.location.pathname}`)).toBe('1');
  });

  test('does nothing when this path already self-healed in the session', async () => {
    window.sessionStorage.setItem(`sw-self-heal:${window.location.pathname}`, '1');
    const getRegistration = vi.fn();
    Object.defineProperty(navigator, 'serviceWorker', {
      value: { addEventListener: vi.fn(), removeEventListener: vi.fn(), getRegistration },
      configurable: true,
    });

    renderNotFound();
    await flush();

    expect(getRegistration).not.toHaveBeenCalled();
  });
});
