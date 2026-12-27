import { describe, expect, it, beforeEach, afterEach } from 'vitest';
import { mountStandalonePro008 } from '../main.js';

describe('ABDPro008 top LCD sync indicator', () => {
  let root;
  let app;

  beforeEach(() => {
    document.body.innerHTML = '<div id="app"></div>';
    root = document.getElementById('app');
    app = mountStandalonePro008(root, { locale: 'es', initialPolarity: 'dark' });
  });

  afterEach(() => {
    app?.destroy?.();
    document.body.innerHTML = '';
  });

  it('shows active Sync Source, BPM lock and MIDI clock state', () => {
    const sync = root.querySelector('.pro008-sync-status');
    expect(sync).not.toBeNull();
    expect(sync.querySelectorAll('[data-sync-field]').length).toBe(3);
    app.bridge.setParam('syncSource', 0);
    expect(sync.dataset.syncSource).toBe('int');
    expect(sync.textContent).toContain('SYNC INT');
    expect(sync.textContent).toContain('BPM 120 LOCK');
    app.bridge.setParam('syncSource', 2);
    expect(sync.textContent).toContain('SYNC MIDI');
    expect(sync.textContent).toContain('BPM 120 FREE');
    app.bridge.telemetryListeners.forEach((cb) => cb({ bpm: 140.4, bpmLocked: true, midiClockRunning: true }));
    expect(sync.textContent).toContain('BPM 140 LOCK');
    expect(sync.textContent).toContain('MIDI CLK RUN');
    expect(sync.dataset.midiClockRunning).toBe('true');
    app.bridge.telemetryListeners.forEach((cb) => cb({ bpm: 140.4, bpmLocked: true, midiClockRunning: false }));
    expect(sync.textContent).toContain('MIDI CLK STOP');
    expect(sync.dataset.midiClockRunning).toBe('false');
  });
});
