import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { SignalInputPanel } from '../../src/components/SignalInputPanel';

describe('SignalInputPanel', () => {
  it('starts empty, validates alert and bundle ID, and separates synthetic demo examples', async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const onLoadDemoExample = vi.fn();

    render(
      <SignalInputPanel
        signal={{ alert_text: '' }}
        onSignalChange={vi.fn()}
        sourceMode="replay"
        sourceSetId=""
        onSourceSetIdChange={vi.fn()}
        useMemory={true}
        onUseMemoryChange={vi.fn()}
        compareMemory={false}
        onCompareMemoryChange={vi.fn()}
        bundles={[{ bundle_id: 'b-01f4', folder: 'b-01f4', manifest_version: '1.0', description: 'Synthetic bundle', capabilities: ['logs'], unavailable_capabilities: [] }]}
        demoExamples={[{ id: 'd1', label: 'Late shipment (b-01f4)', source_mode: 'replay', source_set_id: 'b-01f4', alert_text: 'Regional shipment summary is late' }]}
        onLoadDemoExample={onLoadDemoExample}
        onSubmit={onSubmit}
        isLoading={false}
        level={1}
      />
    );

    await user.click(screen.getByRole('button', { name: 'Investigate (L1)' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter an alert signal');
    expect(onSubmit).not.toHaveBeenCalled();

    await user.click(screen.getByRole('button', { name: /Synthetic demo examples/i }));
    await user.click(screen.getByRole('button', { name: 'Late shipment (b-01f4)' }));
    expect(onLoadDemoExample).toHaveBeenCalledTimes(1);
    expect(onSubmit).not.toHaveBeenCalled();
  });
});
