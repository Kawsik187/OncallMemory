import { describe, expect, it, vi, beforeEach } from 'vitest';
import { fetchHealth, fetchBundles, getExportUrl } from '../../src/api';

describe('API client', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('fetches health and parses bundles', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn()
        .mockResolvedValueOnce(new Response(JSON.stringify({ status: 'online', read_only: true }), { status: 200 }))
        .mockResolvedValueOnce(new Response(JSON.stringify({ bundles: [{ bundle_id: 'b-01f4' }] }), { status: 200 }))
    );
    const h = await fetchHealth();
    expect(h.read_only).toBe(true);
    const b = await fetchBundles();
    expect(b).toHaveLength(1);
    expect(b[0].bundle_id).toBe('b-01f4');
  });

  it('builds safe export URLs', () => {
    expect(getExportUrl('run-123', 'zip')).toBe('/api/v1/investigations/run-123/export?format=zip');
    expect(getExportUrl('run-123', 'md')).toBe('/api/v1/investigations/run-123/export?format=md');
  });
});
