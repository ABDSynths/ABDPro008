// ABDPro008 — main.js (Dual-host StandaloneSynthShell + UnitKit v2 + BankManager)

import '@abdsynths/midi-keyb/keyboard.css';
import '@abdsynths/shared/styles';
import './styles/pro008-standalone.css';
import { createNoticeService } from '@abdsynths/shared/components/NoticeService/index.js';
import { createStandaloneSynthShell } from '@abdsynths/shared/components/UnitKit/unitStandaloneShell.js';
import { createThemeManager } from '@abdsynths/shared/components/Theme/ThemeManager.js';
import { getThemeFamily } from '@abdsynths/shared/components/Theme/themeCatalog.js';
import { ensureWorkspaceGate } from '@abdsynths/shared/components/BankManager/index.js';
import behringerPro800Contract from '@abdsynths/shared/contracts/behringer_pro800.json';
import { createWorkspaceStorageDriver } from '@abdsynths/shared/utils/BanksStorage/index.js';
import { createPro008Bridge } from './bridge/Pro008Bridge.js';
import { getLocale, initI18n, t } from './i18n/index.js';
import { PRO008_STANDALONE_UNIT_ID, createPro008BlockDrawer } from './panel/pro008BlockDrawer.js';
import { createPro008Panel } from './panel/pro008Panel.js';
import { buildPro008NavMenus, createNavRightHud } from './ui/navBarConfig.js';
import { mountTopLcdBar } from './ui/topLcdBar.js';
import { mountStandaloneKeyboard } from './ui/keyboardMount.js';
import { createPro008PatchHistory } from './ui/patchHistory.js';
import { createPro008ToolsModals } from './ui/toolsModals.js';
import { attachSyxDropRouter, createPro008SettingsController, triggerSyxExportDownload, triggerSyxImportPicker } from './ui/settingsWiring.js';

export function mountStandalonePro008(rootEl, options = {}) {
  const bridge = options.bridge || createPro008Bridge();
  let locale = initI18n(options.locale || getLocale());
  if (bridge.isNative && !options._gated) {
    return ensureWorkspaceGate({ storageDriver: createWorkspaceStorageDriver({}), locale, synthName: 'ABDPro008' })
      .then((g) => (g?.configured === true ? mountStandalonePro008(rootEl, { ...options, bridge, locale, _gated: true }) : null));
  }
  const themeMgr = createThemeManager({ defaultFamily: options.themeFamily || 'pro800', familyStorageKey: 'abdpro008.themeFamily', schemeStorageKey: 'abdpro008.polarity' });
  let polarity = options.initialPolarity || 'dark';
  if (typeof localStorage !== 'undefined' && !localStorage.getItem('abdpro008.polarity')) themeMgr.setScheme(polarity);
  else polarity = themeMgr.getRenderedScheme();
  let activeFamily = themeMgr.getFamily();
  let panel = null; let shell = null; let kbd = null; let topLcd = null; let patchHistory = null;
  let rafId = 0; let pendingPeaks = null;
  const blockDrawer = createPro008BlockDrawer(bridge, () => locale, () => panel?.syncFromBridge());
  const toolsModals = createPro008ToolsModals(bridge, () => locale, (blk) => {
    const sec = panel?.blockGroups?.flatMap((g) => g.sections || []).find((s) => s.id === blk); if (sec) blockDrawer.openBlock(sec);
  });
  const settings = createPro008SettingsController(bridge, {
    getLocale: () => locale, getPolarity: () => polarity, getFamily: () => activeFamily, onLocaleChange: setLocaleAll,
    onSchemeChange: (sch) => applyThemeFamilyAndPolarity(activeFamily, sch), onThemeFamilyChange: (fam) => applyThemeFamilyAndPolarity(fam, polarity),
  });
  const hud = createNavRightHud(polarity, locale, {
    onUndo: () => patchHistory?.undo(), onRedo: () => patchHistory?.redo(), onInitAudio: () => { void bridge.initAudio(); },
    onScanHardware: () => { void import('@abdsynths/shared/components/BankManager/index.js').then((m) => m.openHardwareMidiModal({ contracts: [behringerPro800Contract], locale, onStatusChange: (st) => hud.setHardwareStatus({ connected: Boolean(st?.connected), portName: st?.deviceName || '' }) })); },
    onOpenAudioMidi: () => { void settings.open(); }, onToggleTheme: () => applyThemeFamilyAndPolarity(activeFamily, polarity === 'dark' ? 'light' : 'dark'),
    onToggleLocale: () => setLocaleAll(locale === 'es' ? 'en' : 'es'),
  });
  patchHistory = createPro008PatchHistory(bridge, {
    onRestored: () => { panel?.syncFromBridge(); topLcd?.sync(); blockDrawer.sync(); }, onStatus: (st) => hud.setHistoryStatus(st),
  });
  function applyThemeFamilyAndPolarity(nextFam, nextPol) {
    if (nextFam) themeMgr.setFamily(nextFam);
    if (nextPol === 'light' || nextPol === 'dark') themeMgr.setScheme(nextPol);
    activeFamily = themeMgr.getFamily(); polarity = themeMgr.getRenderedScheme();
    const id = themeMgr.apply(polarity);
    if (shell) { shell.themeFamily = activeFamily; shell.applyTheme(id); }
    hud.setPolarity(polarity);
    shell?.navBar?.setActiveValues?.({ ...(shell.navBar.options.activeValues || {}), setThemeFamily: activeFamily, switchLocale: locale });
  }
  function setLocaleAll(nextLoc) {
    locale = initI18n(nextLoc);
    hud.setLocale(locale); panel?.setLocale(locale);
    topLcd?.setLocale(locale);
    blockDrawer.setLocale(locale); kbd?.setLocale?.(locale); toolsModals.setLocale(locale);
    if (shell?.navBar) {
      shell.navBar.setLocale(locale); shell.navBar.setMenus(buildPro008NavMenus());
      shell.navBar.setActiveValues({ ...(shell.navBar.options.activeValues || {}), setThemeFamily: activeFamily, switchLocale: locale });
    }
  }
  function handleMenuAction(action, value) {
    if (action === 'undo') patchHistory?.undo();
    else if (action === 'redo') patchHistory?.redo();
    else if (action === 'initPatch') bridge.loadFactoryPreset(0);
    else if (action === 'openBrowse') void import('./bank/pro008UnifiedBankModal.js').then((m) => m.openPro008UnifiedBankModal({ modelId: 'behringer-pro800', bridge, locale }));
    else if (action === 'tabSynth') panel?.shell?.selectTab?.('synth', false);
    else if (action === 'panic') bridge.allNotesOff();
    else if (action === 'audioMidiSettings') void settings.open();
    else if (action === 'importSyx') triggerSyxImportPicker({ bridge, notices, panel: () => panel, t });
    else if (action === 'exportSyx') void triggerSyxExportDownload({ bridge, notices, t });
    else if (action === 'randomize') panel?.rndBtn?.click();
    else if (action === 'compare') panel?.compareBtn?.click();
    else if (action === 'togglePolarity') applyThemeFamilyAndPolarity(activeFamily, polarity === 'dark' ? 'light' : 'dark');
    else if (action === 'setThemeFamily' && value) applyThemeFamilyAndPolarity(value, polarity);
    else if (action === 'switchLocale' && value) setLocaleAll(value);
    else if (action === 'openScope') toolsModals.openScope();
    else if (action === 'openArpeggiator') toolsModals.openArpeggiator();
    else if (action === 'openSeq1' || action === 'openSequencer') toolsModals.openSequencer(0);
    else if (action === 'openSeq2') toolsModals.openSequencer(1);
    else if (action === 'openModMatrix') toolsModals.openModMatrix();
    else if (action === 'openFxRack' || action === 'toggleFxRack') toolsModals.toggleFxRackPanel(); else if (action === 'openFxTopology') toolsModals.openFxRack();
    else if (action === 'openChordMemory') toolsModals.openChordMemory(); else if (action === 'openMicroTuning') toolsModals.openMicroTuning(); else if (action === 'openMidiEffects') toolsModals.openMidiEffects(); else if (action === 'openMidiMonitor') toolsModals.openMidiMonitor();
    else if (action === 'toggleKeyboard') { if (typeof kbd?.toggleCollapse === 'function') kbd.toggleCollapse(); else document.getElementById('synth-keyboard-footer')?.classList.toggle('collapsed'); }
    else if (action === 'openUnifiedBankManager') void import('./bank/pro008UnifiedBankModal.js').then((m) => m.openPro008UnifiedBankModal({ modelId: 'behringer-pro800', bridge, locale }));
  }
  const BRAND = { title: 'ABDPro008', subtitle: '8-VOICE ANALOG POLYSYNTH' };
  const initFm = getThemeFamily(activeFamily) || getThemeFamily('pro800');
  shell = createStandaloneSynthShell(rootEl, {
    unitId: PRO008_STANDALONE_UNIT_ID, themeFamily: activeFamily,
    initialTheme: polarity === 'light' ? initFm.lightId : initFm.darkId, initialPolarity: polarity, viewMode: 'unified',
    navBar: {
      brand: BRAND, brandPosition: 'tabs', locale, menus: buildPro008NavMenus(),
      rightSlot: hud.el, enableGlobalShortcuts: true, activeValues: { setThemeFamily: activeFamily, switchLocale: locale },
      aboutDialog: { appName: t('navbar.aboutTitle'), subtitle: t('navbar.aboutSubtitle'), version: '0.2.0', repo: 'ABDSynths/ABDPro008', imageSrc: './assets/models/behringer-pro800.webp' },
      onAction: handleMenuAction,
    },
    onThemeChange: (id, pol) => { document.body?.setAttribute('data-theme', id); hud.setPolarity(pol); },
  });
  applyThemeFamilyAndPolarity(activeFamily, polarity);
  shell.bodyEl.classList.add('pro008-body');
  topLcd = mountTopLcdBar(shell.topStripEl, bridge, { onAction: handleMenuAction, onParamChanged: () => panel?.syncFromBridge() });
  const notices = createNoticeService({ host: shell.topStripEl, t });
  const dropRouter = attachSyxDropRouter(shell.bodyEl, { bridge, notices, panel: () => panel, t });
  const unsubs = [
    bridge.onStateChange?.((st, meta) => { if (meta?.key) topLcd?.showParam?.(meta.key, meta.value); else topLcd?.sync(); if (!meta?.key || meta.key === 'arpMode') toolsModals.syncArpFromPatch(st?.arpMode); if (!meta?.key && st?.fxRack) toolsModals.hydrateFxRack(st.fxRack); if (meta?.key === 'voiceMask') panel?.voiceLedsApi?.setMask?.(st.voiceMask); blockDrawer.sync(); }),
    bridge.onAudioStatus?.((st, detail) => hud.setAudioStatus(st, detail)),
    bridge.onMidiActivity?.((m) => hud.midiLed?.pulse(m)),
    bridge.onTelemetry?.((tel) => {
      const active = tel.activeVoices ?? 0;
      hud.voicesPill.setValue(`${active}/8`);
      panel?.voiceLedsApi?.setStates?.(Array.from({ length: 8 }, (_, i) => i < active));
      pendingPeaks = [tel.peakL ?? 0, tel.peakR ?? 0];
      toolsModals.updateFxTelemetry(tel);
      if (!rafId && typeof requestAnimationFrame === 'function') rafId = requestAnimationFrame(() => { rafId = 0; if (pendingPeaks) hud.vuMeter.setLevels(pendingPeaks[0], pendingPeaks[1]); });
    }),
  ];
  panel = createPro008Panel(shell.bodyEl, bridge, {
    locale, brand: BRAND,
    onOpenDrawer: (spec, api, inst) => blockDrawer.openBlock(spec, api, inst),
    onBrowserChange: () => topLcd?.sync(),
  });
  topLcd?.mountTelemetry({ voiceLedsEl: panel?.voiceLedsApi?.el });
  kbd = mountStandaloneKeyboard(shell.keyboardEl, bridge, { locale, onNoteInput: (n, on, v) => toolsModals.handleKeyboardNote(n, on, v) }); toolsModals.mountFxRackPanel?.(document.getElementById('pro008-fx-rack-host'));
  shell.registerCleanup(() => {
    if (rafId && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(rafId);
    unsubs.forEach((u) => u?.()); topLcd?.destroy?.(); dropRouter.destroy(); notices.destroy(); blockDrawer.destroy();
    patchHistory?.destroy(); settings.destroy(); toolsModals.destroy(); panel?.destroy?.(); kbd?.destroy?.();
    hud.destroy(); themeMgr.destroy(); if (!options.bridge) bridge.destroy?.();
  });
  document.body?.classList.add('is-ready');
  return { shell, panel, bridge, kbd, topLcd, blockDrawer, settings, notices, dropRouter, toolsModals, destroy: () => shell.destroy() };
}
if (typeof document !== 'undefined' && document.getElementById('app')) void mountStandalonePro008(document.getElementById('app'));
