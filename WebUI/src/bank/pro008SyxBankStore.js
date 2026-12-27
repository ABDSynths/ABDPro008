/**
 * ABDPro008 — bank/pro008SyxBankStore.js
 * ADR-011 workspace-backed Pro-800 .syx bank store + EnginePresetBrowser + Bank Manager host bridge.
 * Strictly < 170 lines.
 */

import { normalizeHartmannCategory } from '@abdsynths/shared/components/synth-engines';
import { createWorkspaceStorageDriver } from '@abdsynths/shared/utils/BanksStorage/index.js';
import { bytesToBase64, base64ToBytes } from '@abdsynths/bank-manager-workspace';
import { PRO008_FACTORY_PRESETS } from '../panel/pro008ParamSpecs.js';
import { buildPro008Syx, parsePro008Syx } from './pro008SyxCodec.js';
import { PRO008_MODEL_IDS, createPro008WorkspaceDriver } from './pro008WorkspaceDriver.js';
import { openPro008UnifiedBankModal } from './pro008UnifiedBankModal.js';

const COVER_URL = './assets/models/thumbs/abd-pro008.webp';

function toBrowserItems(sourceId, sourceLabel, entries, author = 'Behringer Pro-800 (.syx)') {
  return entries.map((e, idx) => {
    const slotNum = Number.isFinite(e.slot) ? e.slot : idx;
    const bankIdx = Math.floor(slotNum / 100);
    return {
      id: `${sourceId}:${idx}:${e.name}`,
      sourceId,
      sourceLabel,
      subBank: `Bank ${String.fromCharCode(65 + Math.max(0, Math.min(3, bankIdx)))}`,
      name: e.name || `Patch ${slotNum + 1}`,
      author,
      categoryId: normalizeHartmannCategory(e.name || '', false),
      playMode: 'chromatic',
      coverUrl: COVER_URL,
      params: e.patch || e.params || {},
      slot: slotNum,
    };
  });
}

export function attachPro008BrowserMethods(bridge) {
  const wsDriver = createPro008WorkspaceDriver({ driver: createWorkspaceStorageDriver({}), bridge });
  const romBanks = new Map();
  const wsBanks = new Map();
  const sessionBanks = new Map();
  let romIndexLoaded = false;

  const ensureRomIndex = async () => {
    if (romIndexLoaded || typeof fetch !== 'function') return;
    romIndexLoaded = true;
    try {
      const res = await fetch('./banks/index.json');
      if (!res.ok) return;
      const list = await res.json();
      for (const b of Array.isArray(list) ? list : []) {
        if (!b?.id || !b?.filename || romBanks.has(b.id)) continue;
        romBanks.set(b.id, {
          id: b.id, label: b.label || b.filename, kind: 'abdbank', count: 0,
          toneCount: 0, drumKitCount: 0, coverUrl: b.coverUrl || COVER_URL,
          author: b.author || 'Behringer Factory ROM', description: b.description || '',
          filename: b.filename, isLoaded: false, items: [],
        });
      }
    } catch { /* offline/jsdom */ }
  };

  const loadRomBank = async (entry) => {
    if (!entry || entry.isLoaded || typeof fetch !== 'function') return entry;
    try {
      const res = await fetch(`./banks/${entry.filename}`);
      if (!res.ok) { entry.isLoaded = true; return entry; }
      const bytes = new Uint8Array(await res.arrayBuffer());
      entry.items = toBrowserItems(entry.id, entry.label, parsePro008Syx(bytes), entry.author);
      entry.count = entry.items.length; entry.toneCount = entry.items.length;
      entry.sizeBytes = bytes.byteLength; entry.isLoaded = true;
    } catch { entry.isLoaded = true; }
    return entry;
  };

  const syncWorkspaceBanks = async () => {
    const listed = await wsDriver.listBanks(PRO008_MODEL_IDS).catch(() => []);
    wsBanks.clear();
    for (const b of listed) {
      const id = `ws:${b.relPath}`;
      wsBanks.set(id, {
        id, relPath: b.relPath, label: b.name || b.relPath, kind: 'abdbank',
        count: 0, toneCount: 0, drumKitCount: 0, coverUrl: b.coverDataUrl || COVER_URL,
        author: `Workspace (${b.origin || 'user'})`, description: b.relPath,
        filename: b.relPath, isLoaded: false, items: [],
      });
    }
  };

  const loadWsBank = async (entry) => {
    if (!entry || entry.isLoaded) return entry;
    const bytes = await wsDriver.readAbdbank(entry.relPath).catch(() => null);
    if (bytes?.length) {
      entry.items = toBrowserItems(entry.id, entry.label, parsePro008Syx(bytes), entry.author);
      entry.count = entry.items.length; entry.toneCount = entry.items.length;
      entry.sizeBytes = bytes.byteLength;
    }
    entry.isLoaded = true;
    return entry;
  };

  bridge.listBrowserSources = async () => {
    await Promise.all([ensureRomIndex(), syncWorkspaceBanks()]);
    const factory = {
      id: 'factory', label: 'Factory Presets', kind: 'factory',
      count: PRO008_FACTORY_PRESETS.length, toneCount: PRO008_FACTORY_PRESETS.length, drumKitCount: 0,
      coverUrl: COVER_URL, author: 'ABDSynths Factory ROM',
      description: '8 built-in clean-room factory presets for ABDPro008.', isLoaded: true,
    };
    return [factory, ...romBanks.values(), ...wsBanks.values(), ...sessionBanks.values()];
  };

  bridge.listBrowserItems = async (sourceId = 'all') => {
    await ensureRomIndex();
    const factoryItems = PRO008_FACTORY_PRESETS.map((name, index) => ({
      id: `factory:pro800_synth:${index}`, sourceId: 'factory', sourceLabel: 'Factory',
      name, author: 'ABDSynths Factory ROM', categoryId: normalizeHartmannCategory(name, false),
      playMode: 'chromatic', coverUrl: COVER_URL, factoryIndex: index,
    }));
    if (sourceId === 'factory') return factoryItems;
    if (romBanks.has(sourceId)) return (await loadRomBank(romBanks.get(sourceId)))?.items || [];
    if (wsBanks.has(sourceId)) return (await loadWsBank(wsBanks.get(sourceId)))?.items || [];
    if (sessionBanks.has(sourceId)) return sessionBanks.get(sourceId).items || [];
    await syncWorkspaceBanks();
    for (const rb of romBanks.values()) await loadRomBank(rb);
    for (const wb of wsBanks.values()) await loadWsBank(wb);
    return [
      ...factoryItems,
      ...[...romBanks.values()].flatMap((b) => b.items),
      ...[...wsBanks.values()].flatMap((b) => b.items),
      ...[...sessionBanks.values()].flatMap((b) => b.items),
    ];
  };

  bridge.selectBrowserItem = async (item) => {
    if (!item) return false;
    if (typeof item.factoryIndex === 'number') { bridge.loadFactoryPreset(item.factoryIndex); return true; }
    if (item.params && typeof item.params === 'object') {
      const merged = { ...bridge.getState(), ...item.params };
      bridge.setEngineStateJson(JSON.stringify({ schemaVersion: 1, typeId: 'pro800_synth', presetName: item.name, params: merged }));
      return true;
    }
    return false;
  };

  bridge.importBankArchive = async (fileName, arrayBuffer) => {
    const bytes = new Uint8Array(arrayBuffer || new ArrayBuffer(0));
    const parsed = parsePro008Syx(bytes);
    if (!parsed.length) return null;
    const clean = String(fileName || 'Pro800_Bank.syx').replace(/\.(syx|abdbank|json)$/i, '');
    const safeName = clean.replace(/[^a-z0-9_-]+/gi, '_');
    const relPath = `Behringer/behringer-pro800/Banks/user/${safeName}.syx`;
    const written = await wsDriver.writeAbdbank(relPath, bytes).catch(() => false);
    const id = written ? `ws:${relPath}` : `syx_session:${Date.now().toString(36)}_${safeName}`;
    const items = toBrowserItems(id, clean, parsed, written ? 'Workspace (user)' : 'Session .syx Import');
    const entry = {
      id, ...(written ? { relPath } : {}), label: clean, kind: 'abdbank',
      count: items.length, toneCount: items.length, drumKitCount: 0, coverUrl: COVER_URL,
      author: written ? 'Workspace (user)' : 'Session .syx Import',
      description: `${items.length} Pro-800 patches (.syx)`, filename: fileName,
      sizeBytes: bytes.byteLength, isLoaded: true, items,
    };
    (written ? wsBanks : sessionBanks).set(id, entry);
    return entry;
  };

  bridge.createBankManagerHostBridge = () => ({
    hostModel: 'behringer-pro800',
    openModal: ({ locale, onClose } = {}) => openPro008UnifiedBankModal({ modelId: 'behringer-pro800', bridge, locale, onClose }),
    getRawProgramData() {
      const name = bridge.getPresetName?.() || 'Init Saw';
      return { dataBase64: bytesToBase64(buildPro008Syx(bridge.getState?.() || {}, name, 0)), name };
    },
    setRawProgramData(dataBase64, nameOverride) {
      const parsed = parsePro008Syx(base64ToBytes(dataBase64 || ''));
      if (!parsed.length) return false;
      const p = parsed[0];
      const merged = { ...bridge.getState(), ...p.params };
      bridge.setEngineStateJson(JSON.stringify({ schemaVersion: 1, typeId: 'pro800_synth', presetName: nameOverride || p.name, params: merged }));
      return true;
    },
  });
}
