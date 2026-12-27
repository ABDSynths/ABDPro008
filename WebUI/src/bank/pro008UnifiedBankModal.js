/**
 * ABDPro008 — bank/pro008UnifiedBankModal.js
 * ADR-011 Zero-Iframe UnifiedBankModal with contract, ROM/Factory built-in banks, WebMIDI & Backup.
 * Strictly < 150 lines.
 */

import '@abdsynths/shared/components/BankManager/unifiedBank.css';
import { createWorkspacePropertiesSaver, openWorkspaceBackupModal, UnifiedBankModal } from '@abdsynths/shared/components/BankManager/index.js';
import { createWorkspaceStorageDriver } from '@abdsynths/shared/utils/BanksStorage/index.js';
import { createWorkspaceBackup, inspectBackupRestorePlan, applyWorkspaceBackup, encodeCoverToWebpDataUrl, storeCoverDataUrl } from '@abdsynths/bank-manager-workspace';
import {
  PRO008_FACTORY_BUILTIN_BANK,
  PRO008_HARDWARE_CONTRACT,
  PRO008_MODEL_CATALOG,
  PRO008_MODEL_IDS,
  createPro008WorkspaceDriver,
  loadBuiltInRomBanks,
  parseBankSlots,
} from './pro008WorkspaceDriver.js';

export function openPro008UnifiedBankModal({ modelId = 'behringer-pro800', bridge, locale = 'es', onClose } = {}) {
  const storageDriver = createWorkspaceStorageDriver({});
  const wsDriver = createPro008WorkspaceDriver({ driver: storageDriver, bridge });
  const folderLabel = locale === 'es' ? 'Carpeta...' : 'Folder...';

  let modal = null;
  const refreshWorkspace = async () => {
    const cfg = await wsDriver.getConfig?.().catch(() => null);
    if (cfg?.banksRootDir) modal?.view?.setStatus?.(`Workspace: ${cfg.banksRootDir}`);
    const [wsBanks, romBanks] = await Promise.all([
      wsDriver.listBanks(PRO008_MODEL_IDS).catch(() => []),
      loadBuiltInRomBanks().catch(() => []),
    ]);
    modal?.setWorkspaceData({ banks: [...wsBanks, ...romBanks] });
  };

  modal = new UnifiedBankModal({
    modelId,
    locale,
    badge: 'PRO-800',
    title: 'ABDPro008 — BANK MANAGER',
    size: 'xl',
    mode: 'modal',
    closedby: 'any',
    closeLabel: locale === 'es' ? 'Cerrar' : 'Close',
    scopeModels: PRO008_MODEL_IDS,
    modelCatalog: PRO008_MODEL_CATALOG,
    hardwareContracts: [PRO008_HARDWARE_CONTRACT],
    useWebMidiFallback: true,
    modelCoverUrl: './assets/models/thumbs/abd-pro008.webp',
    builtInBanks: [PRO008_FACTORY_BUILTIN_BANK],
    banks: [],
    renderToolbarExtra: () => `<button type="button" class="abd-ubm-btn" data-act="pick-folder">${folderLabel}</button>`,
    onPickFolder: async () => { await wsDriver.pickBanksRootDir?.(); await refreshWorkspace(); },
    onRefresh: async () => { await refreshWorkspace(); },
    ...createWorkspacePropertiesSaver({ storageDriver, defaultModelId: 'behringer-pro800', encodeCover: encodeCoverToWebpDataUrl, storeCoverDataUrl, onSaved: refreshWorkspace }),
    getBankPresets: async (bank) => {
      if (Array.isArray(bank?.presets)) return bank.presets;
      let bytes = null;
      if (bank?.romFilename && typeof fetch === 'function') {
        const res = await fetch(`./banks/${bank.romFilename}`).catch(() => null);
        if (res?.ok) bytes = new Uint8Array(await res.arrayBuffer());
      } else if (bank?.relPath) {
        bytes = await wsDriver.readAbdbank(bank.relPath).catch(() => null);
      }
      const list = bytes?.length ? parseBankSlots(bytes) : [];
      if (bank) bank.presets = list;
      return list;
    },
    onLoadSlot: async (preset, slotIdx) => {
      if (preset?.params && typeof preset.params === 'object') {
        const merged = { ...(bridge?.getState?.() || {}), ...preset.params };
        bridge?.setEngineStateJson?.(JSON.stringify({ schemaVersion: 1, typeId: 'pro800_synth', presetName: preset.name, params: merged }));
        return true;
      }
      const raw = preset?.rawData || preset?.bytes || null;
      if (raw instanceof Uint8Array && raw.length > 0 && bridge?.importSyxBytes) {
        const res = await bridge.importSyxBytes(raw, 0);
        if (res?.ok) return true;
      }
      const idx = Number.isFinite(Number(preset?.factoryIndex ?? slotIdx)) ? Number(preset?.factoryIndex ?? slotIdx) : 0;
      bridge?.loadFactoryPreset?.(idx);
      return true;
    },
    onLoadBank: async (bank) => {
      const presets = await modal?.options?.getBankPresets?.(bank).catch(() => []);
      if (presets?.length) return modal.options.onLoadSlot(presets[0], 0);
      return false;
    },
    onSaveBank: async (name) => {
      const res = await bridge?.exportPatchSyxBytes?.(0);
      if (!res?.ok || !res.bytes) return false;
      const slug = String(name || res.presetName || 'pro800_patch').replace(/[^a-zA-Z0-9_-]+/g, '_');
      const ok = await wsDriver.writeAbdbank(`Behringer/behringer-pro800/Banks/user/${slug}.syx`, res.bytes);
      if (ok) await refreshWorkspace();
      return ok;
    },
    onExportBank: async (bank) => {
      let bytes = null;
      if (bank?.romFilename && typeof fetch === 'function') {
        const r = await fetch(`./banks/${bank.romFilename}`).catch(() => null);
        if (r?.ok) bytes = new Uint8Array(await r.arrayBuffer());
      } else if (bank?.relPath) {
        bytes = await wsDriver.readAbdbank(bank.relPath).catch(() => null);
      } else {
        bytes = (await bridge?.exportPatchSyxBytes?.(0))?.bytes || null;
      }
      if (!bytes?.length || typeof document === 'undefined') return;
      const url = URL.createObjectURL(new Blob([bytes], { type: 'application/octet-stream' }));
      const a = document.createElement('a');
      a.href = url;
      a.download = `${String(bank?.name || 'pro800_bank').replace(/[^a-zA-Z0-9_-]+/g, '_')}.syx`;
      a.click();
      URL.revokeObjectURL(url);
    },
    onOpenBackup: () => openWorkspaceBackupModal({
      banks: [],
      scopeModels: PRO008_MODEL_IDS,
      models: PRO008_MODEL_CATALOG,
      locale,
      onCreateBackup: ({ selectedModels }) => createWorkspaceBackup({ driver: storageDriver, scopeModels: PRO008_MODEL_IDS, selectedModels }),
      onInspectBackupPlan: (backupBytes) => inspectBackupRestorePlan({ driver: storageDriver, backupBytes, scopeModels: PRO008_MODEL_IDS }),
      onApplyBackup: ({ backupBytes, selectedRelPaths, conflictStrategy }) => applyWorkspaceBackup({ driver: storageDriver, backupBytes, selectedRelPaths, conflictStrategy, scopeModels: PRO008_MODEL_IDS }),
      onRestored: async () => { await refreshWorkspace(); },
    }),
    onClose: () => { onClose?.(); },
  });

  modal.open();
  void refreshWorkspace();
  return { modal, close: () => modal.close() };
}
