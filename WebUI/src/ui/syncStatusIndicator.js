/**
 * ABDPro008 — ui/syncStatusIndicator.js
 * Compact top-LCD sync indicator: active Sync Source, BPM lock and MIDI clock state.
 */

const SOURCE_LABELS = ['INT', 'HOST', 'MIDI'];

export function createSyncStatusIndicator(bridge) {
  const el = document.createElement('div');
  el.className = 'pro008-sync-status';
  el.setAttribute('role', 'status');
  el.setAttribute('aria-live', 'off');
  el.setAttribute('aria-label', 'Sync status');

  const makeChip = (field, label) => {
    const chip = document.createElement('span');
    chip.className = `pro008-sync-chip pro008-sync-chip--${field}`;
    chip.dataset.syncField = field;
    chip.textContent = label;
    el.appendChild(chip);
    return chip;
  };
  const sourceEl = makeChip('source', 'SYNC --');
  const bpmEl = makeChip('bpm', 'BPM ---');
  const clockEl = makeChip('clock', 'MIDI CLK STOP');

  let telemetry = {};
  let lastKey = '';
  const render = () => {
    const rawSource = Number(bridge?.getParam?.('syncSource'));
    const source = Number.isFinite(rawSource) ? Math.max(0, Math.min(2, Math.round(rawSource))) : 0;
    const sourceLabel = SOURCE_LABELS[source];
    const bpmRaw = Number(telemetry.bpm);
    const bpm = Number.isFinite(bpmRaw) && bpmRaw > 0 ? Math.round(bpmRaw) : 120;
    const locked = typeof telemetry.bpmLocked === 'boolean' ? telemetry.bpmLocked : source === 0;
    const running = telemetry.midiClockRunning === true;
    const key = `${source}|${bpm}|${locked}|${running}`;
    if (key === lastKey) return;
    lastKey = key;

    sourceEl.textContent = `SYNC ${sourceLabel}`;
    bpmEl.textContent = `BPM ${bpm} ${locked ? 'LOCK' : 'FREE'}`;
    clockEl.textContent = `MIDI CLK ${running ? 'RUN' : 'STOP'}`;
    bpmEl.classList.toggle('is-on', locked);
    bpmEl.dataset.locked = String(locked);
    clockEl.classList.toggle('is-on', running);
    clockEl.dataset.running = String(running);
    el.dataset.syncSource = sourceLabel.toLowerCase();
    el.dataset.bpmLocked = String(locked);
    el.dataset.midiClockRunning = String(running);
    el.title = `${sourceLabel} sync | BPM ${bpm} ${locked ? 'locked' : 'unlocked'} | MIDI clock ${running ? 'running' : 'stopped'}`;
  };

  const onTelemetry = (tel) => {
    if (!tel || typeof tel !== 'object') return;
    telemetry = { ...telemetry, ...tel };
    render();
  };
  const onStateChange = (_state, meta) => {
    if (!meta?.key || meta.key === 'syncSource') render();
  };
  const unsubs = [bridge?.onTelemetry?.(onTelemetry), bridge?.onStateChange?.(onStateChange)].filter(Boolean);
  render();

  return {
    el,
    render,
    updateTelemetry: onTelemetry,
    destroy: () => unsubs.forEach((unsub) => { try { unsub?.(); } catch { /* ignore */ } }),
  };
}
