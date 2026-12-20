const FAILOVER_STATUSES = new Set([502, 521, 522, 523, 530]);

export function buildOriginUrl(request, origin) {
  const incoming = new URL(request.url);
  return `${origin}${incoming.pathname}${incoming.search}`;
}

export function shouldFailover(result) {
  if (!result) {
    return true;
  }
  if (result instanceof Error) {
    return true;
  }
  return FAILOVER_STATUSES.has(result.status);
}

export function isLlmWorkerPath(pathname) {
  if (pathname === '/llms.txt' || pathname === '/robots.txt') {
    return true;
  }
  if (pathname.startsWith('/sitemap') && pathname.endsWith('.xml')) {
    return true;
  }
  return pathname.endsWith('.md');
}

export function copyVisitorHeaders(request) {
  const headers = new Headers(request.headers);
  const connectingIp = request.headers.get('CF-Connecting-IP');
  if (connectingIp) {
    headers.set('CF-Connecting-IP', connectingIp);
  }
  headers.delete('Host');
  return headers;
}

export function applyOriginAuth(headers, origin, primaryOrigin, accessClientId, accessClientSecret) {
  if (origin !== primaryOrigin) {
    return headers;
  }
  if (accessClientId && accessClientSecret) {
    headers.set('CF-Access-Client-Id', accessClientId);
    headers.set('CF-Access-Client-Secret', accessClientSecret);
  }
  return headers;
}
