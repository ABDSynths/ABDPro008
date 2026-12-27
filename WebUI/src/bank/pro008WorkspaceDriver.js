/**
 * ABDPro008 — bank/pro008WorkspaceDriver.js
 * Contract-driven workspace driver (ADR-011) + built-in ROM/Factory bank helpers for behringer-pro800.
 * Strictly < 130 lines.
 */

import pro800ContractJson from '@abdsynths/shared/contracts/behringer_pro800.json';
import { createWorkspaceStorageDriver } from '@abdsynths/shared/utils/BanksStorage/index.js';
import { scanWorkspace, bytesToBase64, base64ToBytes } from '@abdsynths/bank-manager-workspace';
import { PRO008_FACTORY_PRESETS } from '../panel/pro008ParamSpecs.js';
import { parsePro008Syx } from './pro008SyxCodec.js';

export const PRO008_MODEL_IDS = ['behringer-pro800'];
export const PRO008_MODEL_CATALOG = [
  { modelId: 'behringer-pro800', modelName: 'Behringer Pro-800', brand: 'Behringer' },
];

export const PRO008_HARDWARE_CONTRACT = {
  modelId: 'behringer-pro800',
  brand: pro800ContractJson.brand,
  modelName: pro800ContractJson.displayName,
  bankCapacity: pro800ContractJson.bankManagement.bankCapacity,
  programsPerBank: pro800ContractJson.bankManagement.programsPerBank,
  categories: pro800ContractJson.bankManagement.categories,
  sysexHeader: [0x00, 0x20, 0x32, 0x00, 0x01, 0x24, 0x00],
  portNameMatches: pro800ContractJson.midiIdentification.portNameMatches,
};

export const PRO008_FACTORY_BUILTIN_BANK = {
  relPath: 'builtin:pro800_factory_cleanroom',
  name: 'ABDPro008 Factory Presets',
  modelId: 'behringer-pro800',
  brand: 'Behringer',
  modelName: 'Behringer Pro-800',
  kind: 'Banks',
  origin: 'official',
  author: 'ABDSynths Factory ROM',
  coverDataUrl: './assets/models/thumbs/abd-pro008.webp',
  presets: PRO008_FACTORY_PRESETS.map((name, index) => ({
    index,
    factoryIndex: index,
    name,
    category: 'Factory',
  })),
};

export function parseBankSlots(bytes) {
  return parsePro008Syx(bytes).map((e, i) => ({
    index: Number.isFinite(e.slot) ? e.slot : i,
    name: e.name || `Patch ${i + 1}`,
    category: 'SysEx',
    params: e.params,
  }));
}

export async function loadBuiltInRomBanks() {
  if (typeof fetch !== 'function') return [];
  try {
    const res = await fetch('./banks/index.json');
    if (!res.ok) return [];
    const list = await res.json();
    return (Array.isArray(list) ? list : []).map((b) => ({
      relPath: `rom:${b.filename}`,
      romFilename: b.filename,
      name: b.label || b.filename,
      modelId: 'behringer-pro800',
      brand: 'Behringer',
      modelName: 'Behringer Pro-800',
      kind: 'Banks',
      origin: 'official',
      author: b.author || 'Behringer Factory ROM',
      coverDataUrl: b.coverUrl || './assets/models/thumbs/abd-pro008.webp',
    }));
  } catch {
    return [];
  }
}

export function createPro008WorkspaceDriver(options = {}) {
  const driver = options.driver || createWorkspaceStorageDriver({});

  const pro008Registry = {
    decodeFile(_bytes, hints) {
      return {
        modelId: hints?.folderModelId || 'behringer-pro800',
        confidence: hints?.folderModelId ? 'high' : 'medium',
        bankName: String(hints?.relPath || '').split('/').pop() || '',
        formatId: 'behringer_pro800',
      };
    },
  };

  async function listBanks(scopeModels = PRO008_MODEL_IDS) {
    const result = await scanWorkspace({
      driver,
      registry: pro008Registry,
      scopeModels,
      modelCatalog: PRO008_MODEL_CATALOG,
    });
    return result.banks.map((b) => ({
      relPath: b.relPath,
      name: b.name,
      modelId: b.modelId || 'behringer-pro800',
      brand: b.brand || 'Behringer',
      modelName: b.modelName || 'Behringer Pro-800',
      kind: b.kind || 'Banks',
      origin: b.origin || 'user',
      coverHash: b.coverHash,
      coverDataUrl: b.coverDataUrl ?? './assets/models/thumbs/abd-pro008.webp',
      revision: b.revision || 1,
      contentHash: b.contentHash,
      outOfPlace: b.outOfPlace,
    }));
  }

  async function readAbdbank(relPath) {
    const res = await driver.readFile?.(relPath, 'base64').catch(() => null);
    if (!res?.ok || !res.content) return null;
    return base64ToBytes(res.content);
  }

  async function writeAbdbank(relPath, bytes) {
    const res = await driver.writeFileAtomic?.(relPath, bytesToBase64(bytes), 'base64').catch(() => null);
    return Boolean(res?.ok);
  }

  return {
    kind: driver.kind || 'unknown',
    listBanks,
    readAbdbank,
    writeAbdbank,
    getConfig: () => driver.getConfig?.().catch(() => null),
    pickBanksRootDir: () => driver.pickBanksRootDir?.().catch(() => null),
  };
}
