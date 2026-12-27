import { describe, expect, it, beforeEach, afterEach } from 'vitest';
import { THEME_FAMILIES } from '@abdsynths/shared/components';
import { buildPro008Syx } from './bank/pro008SyxCodec.js';
import { mountStandalonePro008 } from './main.js';

describe('ABDPro008 Standalone WebUI', () => {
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

  it('mounts SynthNavBar, topLcdBar, model thumbnail, Pro-800 faceplate carcasa, UnitKit v2 blocks, and collapsible keyboard', () => {
    expect(app.shell.navBar).toBeTruthy();
    expect(document.body.getAttribute('data-theme')).toContain('pro800');
    expect(root.querySelector('.pro008-top-lcd-bar')).not.toBeNull();
    expect(root.querySelector('.pro008-faceplate')).not.toBeNull();
    expect(root.querySelector('.pro008-blocks-grid[data-row="top"]')).not.toBeNull();
    expect(root.querySelector('.pro008-blocks-grid[data-row="bottom"]')).not.toBeNull();
    expect(root.querySelector('.pro008-model-thumb')?.getAttribute('src')).toContain('abd-pro008.webp');
    expect(app.bridge.getCoverUrl()).toContain('abd-pro008.webp');
    expect(root.querySelectorAll('[data-block]').length).toBe(8);
    expect(root.querySelector('.abd-kit-tabs-bar')).toBeNull();
    expect(root.querySelector('#synth-keyboard-footer')).not.toBeNull();
    expect(root.querySelector('#kbd-master-volume .abd-kbd-master-strip.kbd-side-tray')).not.toBeNull();
    expect(root.querySelector('#kbd-master-volume [data-param-id="masterTune"]')).not.toBeNull();
    expect(root.querySelector('#kbd-master-volume [data-param-id="masterPan"]')).not.toBeNull();
    expect(root.querySelector('#kbd-master-volume .abd-kbd-master-vol')).not.toBeNull();
  });

  it('shows Free/Semi/Oct range controls for both oscillators and reflects parameter state', () => {
    const oscAMode = root.querySelector('[data-block="oscA"] [data-param-id="oscAFreqMode"]');
    const oscBMode = root.querySelector('[data-block="oscB"] [data-param-id="oscBFreqMode"]');
    expect(oscAMode).not.toBeNull();
    expect(oscBMode).not.toBeNull();
    expect(oscAMode.textContent).toContain('Free');
    expect(oscAMode.textContent).toContain('Semi');
    expect(oscAMode.textContent).toContain('Oct');
    expect(oscBMode.textContent).toContain('Free');
    expect(oscBMode.textContent).toContain('Semi');
    expect(oscBMode.textContent).toContain('Oct');

    const octBtn = Array.from(oscAMode.querySelectorAll('button')).find((b) => b.textContent.trim() === 'Oct');
    expect(octBtn).toBeTruthy();
    octBtn.click();
    expect(app.bridge.getParam('oscAFreqMode')).toBe(2);

    app.bridge.setParam('oscBFreqMode', 1);
    const semiBtn = Array.from(oscBMode.querySelectorAll('button')).find((b) => b.textContent.trim() === 'Semi');
    expect(semiBtn.classList.contains('is-active')).toBe(true);
  });

  it('opens UnifiedBankModal with workspace folder picker button', async () => {
    app.shell.navBar.options.onAction('openUnifiedBankManager');
    for (let i = 0; i < 20 && !document.querySelector('[data-act="pick-folder"]'); i += 1) await new Promise((r) => setTimeout(r, 20));
    expect(document.querySelector('[data-act="pick-folder"]')).not.toBeNull();
    document.querySelector('dialog')?.remove();
  });

  it('switches locale ES <-> EN and updates UI strings', () => {
    const langBtn = root.querySelector('[data-el="locale-toggle"]');
    expect(langBtn.textContent).toBe('ES');
    langBtn.click();
    expect(langBtn.textContent).toBe('EN');
    expect(document.documentElement.lang).toBe('en');
    langBtn.click();
    expect(langBtn.textContent).toBe('ES');
  });

  it('supports all THEME_FAMILIES in light and dark polarity', () => {
    expect(THEME_FAMILIES.length).toBeGreaterThanOrEqual(13);
    for (const fam of THEME_FAMILIES) { app.shell.navBar.options.onAction('setThemeFamily', fam.family); expect(document.body.getAttribute('data-theme')).toContain(fam.family); }
    app.shell.navBar.options.onAction('togglePolarity');
    expect(document.body.getAttribute('data-theme')).toContain('light');
  });

  it('records parameter edits in HistoryManager and supports Undo/Redo', () => {
    const initCut = app.bridge.getParam('filterCutoff');
    app.bridge.setParam('filterCutoff', 42);
    expect(app.bridge.getParam('filterCutoff')).toBe(42);
    const undoBtn = root.querySelector('[data-el="undo-btn"]');
    expect(undoBtn.disabled).toBe(false);
    undoBtn.click();
    expect(app.bridge.getParam('filterCutoff')).toBe(initCut);
  });

  it('toggles keyboard collapse via menu action', () => {
    const footer = root.querySelector('#synth-keyboard-footer');
    const piano = root.querySelector('#piano-keyboard');
    app.shell.navBar.options.onAction('toggleKeyboard');
    expect(footer.classList.contains('collapsed')).toBe(true);
    expect(piano.classList.contains('kbd-collapsed')).toBe(true);
    app.shell.navBar.options.onAction('toggleKeyboard');
    expect(footer.classList.contains('collapsed')).toBe(false);
    expect(piano.classList.contains('kbd-collapsed')).toBe(false);
  });

  it('opens UnifiedBankModal on openBrowse and supports .syx bank import', async () => {
    app.shell.navBar.options.onAction('openBrowse');
    await new Promise((r) => setTimeout(r, 0));
    expect(document.querySelector('[data-act="pick-folder"]')).not.toBeNull();
    expect(document.body.textContent).toContain('ABDPro008 Factory Presets');
    const syxBytes = buildPro008Syx({ filterCutoff: 55 }, 'Test Brass', 0);
    const bank = await app.bridge.importBankArchive('TestBank.syx', syxBytes.buffer);
    expect(bank?.count).toBe(1);
    const items = await app.bridge.listBrowserItems(bank.id);
    expect(items[0]?.name).toBe('Test Brass');
    document.querySelector('dialog')?.remove();
  });

  it('opens Tools modals (Scope, GrooveArpeggiator, Sequencer SEQ 1/2)', () => {
    app.shell.navBar.options.onAction('openArpeggiator');
    expect(document.querySelector('.abd-arp-dialog')).not.toBeNull();
    app.shell.navBar.options.onAction('openSeq1');
    expect(document.querySelector('.abd-pianoroll-dialog')).not.toBeNull();
    expect(document.querySelector('.abd-pianoroll-dialog .abd-seq-lib-bar')).not.toBeNull();
    app.shell.navBar.options.onAction('openSeq2');
    expect(document.querySelector('.abd-pianoroll-dialog .abd-seq-lib-bar')).not.toBeNull();
    document.querySelectorAll('dialog').forEach((d) => d.remove());
  });

  it('shows transient parameter readout on the top LCD when a parameter changes', () => {
    app.bridge.setParam('filterCutoff', 74);
    const lcdText = root.querySelector('.pro008-lcd-console')?.textContent || '';
    expect(lcdText).toContain('74');

    app.bridge.setParam('lfoShape', 1);
    const lfoLcdText = root.querySelector('.pro008-lcd-console')?.textContent || '';
    expect(lfoLcdText).not.toContain('[object Object]');

    expect(app.bridge.getState()).toHaveProperty('lfoSync');
    expect(app.bridge.getState()).toHaveProperty('lfoDiv');
    app.bridge.setParam('lfoSync', 1);
    app.bridge.setParam('lfoDiv', 8);
    expect(app.bridge.getParam('lfoSync')).toBe(1);
    expect(app.bridge.getParam('lfoDiv')).toBe(8);
  });

  it('opens Chord Memory modal and applies quick chord intervals and unison toggle to bridge', () => {
    app.shell.navBar.options.onAction('openChordMemory');
    const dialog = document.querySelector('.abd-chord-dialog');
    expect(dialog).not.toBeNull();
    dialog.querySelector('[data-chord-type="2"]').click();
    expect(app.bridge.getChordNotes()).toEqual([0, 3, 7, 255, 255, 255, 255, 255]);
    document.querySelector('.abd-chord-dialog [data-act="toggle-chord"]').click();
    expect(app.bridge.getParam('unison')).toBe(1);
    document.querySelector('dialog')?.remove();
  });

  it('opens Micro-Tuning modal and applies Meantone preset and 12-TET reset', () => {
    app.shell.navBar.options.onAction('openMicroTuning'); const dlg = document.querySelector('.abd-tuning-dialog'); expect(dlg).not.toBeNull();
    dlg.querySelector('[data-tuning-preset="meantone"]').click(); expect(app.bridge.getMicroTuning()[1]).toBeCloseTo(-24.7, 1); expect(dlg.querySelector('[data-tuning-preset="meantone"]').classList.contains('is-active')).toBe(true);
    dlg.querySelector('[data-act="reset-tuning"]').click(); expect(app.bridge.getMicroTuning().every((c) => c === 0)).toBe(true); document.querySelector('dialog')?.remove();
  });

  it('renders SEQ 1, SEQ 2, ARP buttons before INIT/RND/CMP/PANIC in top LCD bar and launches modals', () => {
    const opsButtons = Array.from(root.querySelectorAll('.pro008-lcd-ops button'));
    const actions = opsButtons.map((b) => b.dataset.lcdAction);
    expect(actions.slice(0, 8)).toEqual(['openSeq1', 'openSeq2', 'openArpeggiator', 'openFxRack', 'initPatch', 'randomize', 'compare', 'panic']);

    root.querySelector('.pro008-lcd-ops [data-lcd-action="openFxRack"]').click();
    expect(root.querySelector('.abd-fx-rack-chassis')).not.toBeNull();
    root.querySelector('.pro008-lcd-ops [data-lcd-action="openSeq1"]').click();
    expect(document.querySelector('.abd-pianoroll-dialog')).not.toBeNull();
    expect(document.querySelector('.abd-pianoroll-dialog .abd-seq-lib-bar')).not.toBeNull();
    root.querySelector('.pro008-lcd-ops [data-lcd-action="openSeq2"]').click();
    expect(document.querySelector('.abd-pianoroll-dialog')).not.toBeNull();
    expect(document.querySelector('.abd-pianoroll-dialog .abd-seq-lib-bar')).not.toBeNull();
    root.querySelector('.pro008-lcd-ops [data-lcd-action="openArpeggiator"]').click();
    expect(document.querySelector('.abd-arp-dialog')).not.toBeNull();
    document.querySelectorAll('dialog').forEach((d) => d.remove());
  });

  it('toggles voice mask via voice LEDs V 1..8', () => {
    const leds = root.querySelectorAll('.pro008-lcd-voices .abyssmind-voice-led'); expect(leds.length).toBe(8);
    const m0 = app.bridge.getParam('voiceMask'); leds[0].click(); expect(app.bridge.getParam('voiceMask')).toBe(m0 ^ 1); expect(leds[0].classList.contains('is-killed')).toBe(true);
    leds[0].click(); expect(app.bridge.getParam('voiceMask')).toBe(m0); expect(leds[0].classList.contains('is-killed')).toBe(false);
  });

  it('toggles SEQ 1 TRANSPOSE button and resets offset', () => {
    app.shell.navBar.options.onAction('openSeq1');
    const bar = document.querySelector('.abd-seq-lib-bar'); expect(bar).not.toBeNull();
    const trBtn = Array.from(bar.querySelectorAll('button')).find((b) => b.textContent.startsWith('TRANSPOSE')); expect(trBtn).not.toBeNull();
    trBtn.click(); expect(trBtn.getAttribute('aria-pressed')).toBe('true');
    app.toolsModals?.transposeFromNote?.(64); expect(trBtn.textContent).toContain('+4');
    const tr0Btn = Array.from(bar.querySelectorAll('button')).find((b) => b.textContent === '0'); expect(tr0Btn).not.toBeNull();
    tr0Btn.click(); expect(trBtn.textContent).toContain('+0');
    document.querySelectorAll('dialog').forEach((d) => d.remove());
  });
});
