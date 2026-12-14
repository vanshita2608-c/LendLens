import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchApi } from '@/lib/api';

const ok = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
const status = (code: number) => new Response('', { status: code });

describe('fetchApi', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.spyOn(console, 'error').mockImplementation(() => {});
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('retries GETs while a sleeping backend wakes up', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(status(502))
      .mockRejectedValueOnce(new TypeError('network down'))
      .mockResolvedValueOnce(ok({ status: 'ok' }));
    vi.stubGlobal('fetch', fetchMock);

    const pending = fetchApi<{ status: string }>('/api/health');
    await vi.runAllTimersAsync();
    await expect(pending).resolves.toEqual({ status: 'ok' });
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/health'); // same-origin, proxied by Next.js
  });

  it('gives up after the retry budget', async () => {
    const fetchMock = vi.fn().mockImplementation(async () => status(503));
    vi.stubGlobal('fetch', fetchMock);

    const pending = fetchApi('/api/alerts');
    const assertion = expect(pending).rejects.toThrow('API Error: 503');
    await vi.runAllTimersAsync();
    await assertion;
    expect(fetchMock).toHaveBeenCalledTimes(5); // 1 try + 4 retries
  });

  it('never retries writes, so a POST is not sent twice', async () => {
    const fetchMock = vi.fn().mockResolvedValue(status(502));
    vi.stubGlobal('fetch', fetchMock);

    await expect(fetchApi('/api/experiments', { method: 'POST', body: '{}' })).rejects.toThrow('502');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it('does not retry client errors', async () => {
    const fetchMock = vi.fn().mockResolvedValue(status(404));
    vi.stubGlobal('fetch', fetchMock);

    await expect(fetchApi('/api/experiments/999')).rejects.toThrow('404');
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
