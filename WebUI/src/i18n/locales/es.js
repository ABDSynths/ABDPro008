/** ABDPro008 Tier-2 ES delta merged onto @abdsynths/shared/i18n SHARED_ES. */
import { SHARED_ES, deepMergeLocales } from '@abdsynths/shared/i18n';

export const pro008Es = {
  navbar: {
    importSyx: 'Importar Banco .syx...',
    exportSyx: 'Exportar Parche .syx...',
    unifiedBank: 'Gestor de Bancos (Workspace)...',
    tabSynth: 'Síntesis',
    compareAb: 'Comparar A/B',
    panic: 'Panic (Apagar Notas)',
    togglePolarity: 'Cambiar Claro / Oscuro',
    toggleKeyboard: 'Mostrar / Ocultar Teclado',
    audioMidi: 'Ajustes de Audio y MIDI...',
    aboutTitle: 'ABDPro008',
    aboutSubtitle: 'Sintetizador Polifónico Analógico de 8 Voces (Pro-800 / Prophet-600)',
  },
  hud: {
    audioOn: 'Audio ON',
    audioTooltip: 'Motor de audio nativo / WebUI',
    polarityLight: 'Claro',
    polarityDark: 'Oscuro',
    midiLabel: 'MIDI',
    vuTitle: 'Nivel Estéreo Master',
  },
  lcd: {
    bankLabel: 'PRO-800',
    prevPreset: 'Preset anterior',
    nextPreset: 'Preset siguiente',
    init: 'INIT',
    rnd: 'RND',
    compare: 'CMP',
    panic: 'PANIC',
  },
  drawer: {
    badge: 'DETALLE',
    defaultModule: 'Módulo',
    primary: 'Principales',
    expanded: 'Ajuste fino',
    shared: 'Comunes / Mezcla',
    empty: 'Este módulo no tiene controles.',
  },
  notices: {
    sysexLoaded: 'SysEx importado: {name} ({count})',
    sysexExported: 'Parche .syx exportado: {name}',
    sysexError: 'No se pudo leer el archivo SysEx',
  },
};

export const es = deepMergeLocales(SHARED_ES, pro008Es);
