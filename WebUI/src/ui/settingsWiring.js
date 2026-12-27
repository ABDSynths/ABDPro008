/**
 * ABDPro008 — ui/settingsWiring.js
 * GlobalSettingsModal (<SuiteWorkspaceRoot> + Audio/MIDI) and FileDropRouter (.syx).
 * Strictly < 130 lines.
 */

import { createGlobalSettingsModal } from '@abdsynths/shared/components';
import { createFileDropRouter } from '@abdsynths/shared/utils';
import { createWorkspaceStorageDriver } from '@abdsynths/shared/utils/BanksStorage/index.js';

export function createPro008SettingsController(bridge, hooks = {}) {
  const storageDriver = createWorkspaceStorageDriver({});
  let cachedMidi = { isStandalone: true, inputs: [], outputs: [] };
  let cachedAudio = {
    isStandalone: true,
    audioDevices: [],
    currentAudioDevice: 0,
    sampleRates: [44100, 48000],
    currentSampleRate: 48000,
    bufferSizes: [128, 256, 512],
    currentBufferSize: 256,
  };
  let enabledNames = new Set();

  const applyAudioConfig = async (cfg = {}) => {
    if (cfg.audioDevice !== undefined) cachedAudio.currentAudioDevice = cfg.audioDevice;
    if (Number.isFinite(cfg.sampleRate)) cachedAudio.currentSampleRate = cfg.sampleRate;
    if (Number.isFinite(cfg.bufferSize)) cachedAudio.currentBufferSize = cfg.bufferSize;
    await bridge.setAudioMidiSettings?.({
      audioDeviceIndex: Number(cachedAudio.currentAudioDevice) || 0,
      audioDevice: cachedAudio.currentAudioDevice,
      sampleRate: cachedAudio.currentSampleRate,
      bufferSize: cachedAudio.currentBufferSize,
      enabledMidiInputs: Array.from(enabledNames),
    });
    modal.render();
  };

  const modal = createGlobalSettingsModal({
    id: 'abd-global-settings-dialog',
    initialState: {
      locale: hooks.getLocale?.() || 'es',
      colorScheme: hooks.getPolarity?.() || 'dark',
      themeFamily: hooks.getFamily?.() || 'pro800',
    },
    labels: (hooks.getLocale?.() || 'es') === 'es' ? {
      badge: 'AJUSTES', title: 'Ajustes de Audio y MIDI', close: 'Cerrar',
      banksRootLabel: 'Carpeta de Bancos (Suite)', banksRootPickBtn: 'Cambiar carpeta...',
      localeLabel: 'Idioma', schemeLabel: 'Apariencia', schemeDark: 'Oscuro', schemeLight: 'Claro',
      themeLabel: 'Tema visual', engineLabel: 'Motor DSP', engineNative: 'Host Nativo',
      audioDeviceLabel: 'Dispositivo de salida de audio', audioDefaultTag: 'Predeterminado',
      sampleRateLabel: 'Frecuencia de muestreo', bufferSizeLabel: 'Tamaño de buffer', samplesUnit: 'muestras',
      midiSection: 'Dispositivos MIDI', midiRefresh: 'Actualizar', midiInputs: 'Entradas', midiOutputs: 'Salidas',
      midiConnected: 'Activo', midiDisconnected: 'Inactivo', midiEmpty: 'Sin dispositivos detectados',
    } : undefined,
    isNative: () => Boolean(bridge.isNative),
    sections: { workingDir: false, banksRoot: true, appearance: true, dspEngine: true, midi: true },
    getBanksRootDir: () => storageDriver.getConfig?.(),
    pickBanksRootDir: () => storageDriver.pickBanksRootDir?.(),
    getSampleRate: () => cachedAudio.currentSampleRate,
    getAudioConfig: () => ({ ...cachedAudio }),
    getMidiDevices: () => cachedMidi,
    onLocaleChange: (loc) => hooks.onLocaleChange?.(loc),
    onSchemeChange: (scheme) => hooks.onSchemeChange?.(scheme),
    onThemeFamilyChange: (fam) => hooks.onThemeFamilyChange?.(fam),
    onAudioConfigChange: (cfg) => { void applyAudioConfig(cfg); },
    onSelectMidiInput: (portId) => {
      const target = cachedMidi.inputs.find((p) => p.id === portId || p.name === portId);
      if (target) {
        if (enabledNames.has(target.name)) enabledNames.delete(target.name);
        else enabledNames.add(target.name);
      } else if (portId) {
        enabledNames.add(portId);
      }
      cachedMidi.inputs = cachedMidi.inputs.map((p) => ({ ...p, enabled: enabledNames.has(p.name) }));
      void applyAudioConfig({});
    },
    onRefreshMidi: () => { void refreshDevices().then(() => modal.render()); },
  });

  async function refreshDevices() {
    const dev = await bridge.getAudioMidiDevices?.().catch(() => null);
    if (!dev) return;
    const devices = Array.isArray(dev.audioDevices) ? dev.audioDevices : [];
    const defIdx = devices.find((d) => d.isDefault)?.index ?? devices[0]?.index ?? 0;
    const curDev = Number.isFinite(Number(dev.currentAudioDevice)) && Number(dev.currentAudioDevice) >= 0 ? Number(dev.currentAudioDevice) : defIdx;
    cachedAudio = {
      isStandalone: dev.isStandalone !== false,
      audioDevices: devices,
      currentAudioDevice: curDev,
      sampleRates: Array.isArray(dev.sampleRates) && dev.sampleRates.length ? dev.sampleRates : [44100, 48000],
      currentSampleRate: Number.isFinite(dev.currentSampleRate) ? dev.currentSampleRate : cachedAudio.currentSampleRate,
      bufferSizes: Array.isArray(dev.bufferSizes) && dev.bufferSizes.length ? dev.bufferSizes : [128, 256, 512],
      currentBufferSize: Number.isFinite(dev.currentBufferSize) ? dev.currentBufferSize : cachedAudio.currentBufferSize,
    };
    const ports = Array.isArray(dev.midiInputPorts) ? dev.midiInputPorts : [];
    const activeList = Array.isArray(dev.enabledMidiInputs) ? dev.enabledMidiInputs : ports.map((p) => p.name);
    enabledNames = new Set(activeList);
    cachedMidi = {
      isStandalone: dev.isStandalone !== false,
      inputs: ports.map((p) => ({
        id: String(p.name || p.index),
        name: String(p.name || `MIDI In ${p.index}`),
        enabled: enabledNames.has(String(p.name || '')),
      })),
      outputs: [],
    };
  }

  async function open() {
    if (modal.getDialogShell?.()?.isOpen?.()) return;
    await refreshDevices();
    modal.syncFromHost({
      locale: hooks.getLocale?.() || 'es',
      colorScheme: hooks.getPolarity?.() || 'dark',
      themeFamily: hooks.getFamily?.() || 'pro800',
    });
    modal.open();
  }

  if (typeof window !== 'undefined' && window.__ABD_BRIDGE__) {
    window.__ABD_BRIDGE__.openAudioMidiSettings = () => { void open(); };
    document.getElementById('abd-standalone-am-btn')?.remove();
  }

  return {
    open,
    sync: (partial) => modal.syncFromHost(partial),
    destroy: () => modal.destroy(),
  };
}

export function attachSyxDropRouter(targetEl, { bridge, notices, panel, t }) {
  return createFileDropRouter(targetEl, {
    onDropError: () => notices.push({ severity: 'error', message: t('notices.sysexError') }),
    routes: [{
      id: 'syx',
      extensions: ['.syx'],
      handle: async (file) => {
        const bytes = new Uint8Array(await file.arrayBuffer());
        const res = await bridge?.importSyxBytes?.(bytes, 0);
        if (!res?.ok) { notices.push({ severity: 'error', message: t('notices.sysexError') }); return; }
        panel()?.syncFromBridge();
        notices.push({ severity: 'info', message: t('notices.sysexLoaded', { name: res.presetName, count: res.count }) });
      },
    }],
  });
}

export function triggerSyxImportPicker({ bridge, notices, panel, t }) {
  if (typeof document === 'undefined') return;
  const inp = document.createElement('input');
  inp.type = 'file';
  inp.accept = '.syx';
  inp.onchange = async () => {
    const file = inp.files?.[0];
    if (!file) return;
    const res = await bridge?.importSyxBytes?.(new Uint8Array(await file.arrayBuffer()), 0);
    if (!res?.ok) { notices.push({ severity: 'error', message: t('notices.sysexError') }); return; }
    panel()?.syncFromBridge();
    notices.push({ severity: 'info', message: t('notices.sysexLoaded', { name: res.presetName, count: res.count }) });
  };
  inp.click();
}

export async function triggerSyxExportDownload({ bridge, notices, t }) {
  const res = await bridge?.exportPatchSyxBytes?.(0);
  if (!res?.ok || !res?.bytes || typeof document === 'undefined') return;
  const blob = new Blob([res.bytes], { type: 'application/octet-stream' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${String(res.presetName || 'pro008-patch').replace(/[^a-zA-Z0-9_-]/g, '_')}.syx`;
  a.click();
  URL.revokeObjectURL(url);
  notices.push({ severity: 'info', message: t('notices.sysexExported', { name: res.presetName }) });
}
