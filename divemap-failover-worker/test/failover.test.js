import test from 'node:test';
import assert from 'node:assert/strict';
import { shouldFailover, buildOriginUrl, isLlmWorkerPath, applyOriginAuth } from '../src/failover.js';

test('buildOriginUrl keeps path and query', () => {
  const request = new Request('https://divemap.blue/api/v1/dive-sites/?limit=1');
  assert.equal(
    buildOriginUrl(request, 'https://primary-origin.example'),
    'https://primary-origin.example/api/v1/dive-sites/?limit=1'
  );
});

test('shouldFailover on Cloudflare origin errors', () => {
  assert.equal(shouldFailover({ status: 521 }), true);
  assert.equal(shouldFailover({ status: 522 }), true);
  assert.equal(shouldFailover({ status: 523 }), true);
  assert.equal(shouldFailover({ status: 530 }), true);
  assert.equal(shouldFailover({ status: 502 }), true);
  assert.equal(shouldFailover({ status: 200 }), false);
  assert.equal(shouldFailover({ status: 503 }), false);
});

test('LLM worker paths stay off this worker handler', () => {
  assert.equal(isLlmWorkerPath('/llms.txt'), true);
  assert.equal(isLlmWorkerPath('/sitemap.xml'), true);
  assert.equal(isLlmWorkerPath('/robots.txt'), true);
  assert.equal(isLlmWorkerPath('/dive-sites.md'), true);
  assert.equal(isLlmWorkerPath('/'), false);
  assert.equal(isLlmWorkerPath('/health'), false);
});

test('Access service token headers are sent only to the primary origin', () => {
  const headers = new Headers();
  applyOriginAuth(
    headers,
    'https://primary-origin.example',
    'https://primary-origin.example',
    'client-id',
    'client-secret',
  );
  assert.equal(headers.get('CF-Access-Client-Id'), 'client-id');
  assert.equal(headers.get('CF-Access-Client-Secret'), 'client-secret');
  assert.equal(headers.get('X-Divemap-Origin-Auth'), null);

  const standby = new Headers();
  applyOriginAuth(
    standby,
    'https://standby-origin.example',
    'https://primary-origin.example',
    'client-id',
    'client-secret',
  );
  assert.equal(standby.get('CF-Access-Client-Id'), null);
  assert.equal(standby.get('CF-Access-Client-Secret'), null);
  assert.equal(standby.get('X-Divemap-Origin-Auth'), null);
});
