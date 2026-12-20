import {
  applyOriginAuth,
  buildOriginUrl,
  copyVisitorHeaders,
  isLlmWorkerPath,
  shouldFailover,
} from './failover.js';

const PRIMARY_TIMEOUT_MS = 2500;

async function fetchOrigin(request, origin, timeoutMs, env) {
  const headers = copyVisitorHeaders(request);
  applyOriginAuth(
    headers,
    origin,
    env.PRIMARY_ORIGIN,
    env.CF_ACCESS_CLIENT_ID,
    env.CF_ACCESS_CLIENT_SECRET,
  );
  const init = {
    method: request.method,
    headers,
    redirect: 'manual',
  };
  if (request.method !== 'GET' && request.method !== 'HEAD') {
    init.body = request.body;
  }
  if (timeoutMs) {
    init.signal = AbortSignal.timeout(timeoutMs);
  }
  return fetch(buildOriginUrl(request, origin), init);
}

export default {
  async fetch(request, env, ctx) {
    ctx.passThroughOnException();
    const url = new URL(request.url);
    if (isLlmWorkerPath(url.pathname)) {
      return fetch(request);
    }

    try {
      const primaryResponse = await fetchOrigin(request, env.PRIMARY_ORIGIN, PRIMARY_TIMEOUT_MS, env);
      if (!shouldFailover(primaryResponse)) {
        return primaryResponse;
      }
    } catch (error) {
      if (!shouldFailover(error)) {
        throw error;
      }
    }

    return fetchOrigin(request, env.STANDBY_ORIGIN, 0, env);
  },
};
