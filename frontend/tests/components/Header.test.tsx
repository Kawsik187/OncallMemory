import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Header } from '../../src/components/Header';
import type { HealthStatus } from '../../src/types';

const mockHealth: HealthStatus = {
  status: 'online',
  read_only: true,
  submission_mode: true,
  bank_writes_enabled: false,
  advisory_only: true,
  execution_enabled: false,
  code_revision: 'test-rev',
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
};

describe('Header', () => {
  it('renders OnCall Memory, Read-only badge, and switches level and source mode', async () => {
    const user = userEvent.setup();
    const onLevelChange = vi.fn();
    const onSourceModeChange = vi.fn();

    render(
      <Header
        health={mockHealth}
        level={1}
        onLevelChange={onLevelChange}
        sourceMode="replay"
        onSourceModeChange={onSourceModeChange}
      />
    );

    expect(screen.getByText('OnCall Memory')).toBeInTheDocument();
    expect(screen.getByText('Read-only')).toBeInTheDocument();
    expect(screen.getByText('Deterministic')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Level 2' }));
    expect(onLevelChange).toHaveBeenCalledWith(2);

    await user.selectOptions(screen.getByLabelText('Source mode'), 'live_demo');
    expect(onSourceModeChange).toHaveBeenCalledWith('live_demo');
  });
});
