import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi, beforeEach } from 'vitest';
import App from '../../src/App';

describe('App startup invariants', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) => {
        if (url.includes('/api/health')) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                status: 'online',
                read_only: true,
                submission_mode: true,
                bank_writes_enabled: false,
                advisory_only: true,
                execution_enabled: false,
                code_revision: 'test',
                prompt_version: '1.0.0',
                llm_model: 'openai/gpt-oss-120b',
                groq_configured: false,
                allow_remote_llm: false,
                model_mode: 'deterministic_fallback',
                hindsight_enabled: false,
                hindsight_connected: false,
                hindsight_status: 'disabled',
                source_modes: {
                  replay: { available: true, bundle_count: 19 },
                  live_demo: { available: true, label: 'synthetic' },
                  connected: { available: false, provider: 'gcp_cloud_logging' },
                },
                gcp_configured: false,
                reviewer_auth_configured: false,
                degraded_dependencies: [],
              }),
              { status: 200 }
            )
          );
        }
        if (url.includes('/api/v1/bundles')) {
          return Promise.resolve(new Response(JSON.stringify({ bundles: [] }), { status: 200 }));
        }
        if (url.includes('/api/v1/demo-examples')) {
          return Promise.resolve(new Response(JSON.stringify({ examples: [] }), { status: 200 }));
        }
        if (url.includes('/api/v1/investigations')) {
          return Promise.resolve(new Response(JSON.stringify({ runs: [] }), { status: 200 }));
        }
        return Promise.resolve(new Response('{}', { status: 404 }));
      })
    );
  });

  it('starts with an empty alert input, Read-only badge, and zero legacy Seed/Resolve buttons', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('Deterministic')).toBeInTheDocument();
    });
    const alertInput = screen.getByLabelText('Incoming alert signal') as HTMLTextAreaElement;
    expect(alertInput.value).toBe('');
    expect(screen.getByText('Read-only')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /seed|resolve|apply|execute|deploy|auto-fix/i })).toBeNull();
  });
});
