/** ABDPro008 Tier-2 EN delta merged onto @abdsynths/shared/i18n SHARED_EN. */
import { SHARED_EN, deepMergeLocales } from '@abdsynths/shared/i18n';

export const pro008En = {
  navbar: {
    importSyx: 'Import .syx Bank...',
    exportSyx: 'Export Patch .syx...',
    unifiedBank: 'Unified Bank Manager...',
    tabSynth: 'Synthesis',
    compareAb: 'Compare A/B',
    panic: 'Panic (All Notes Off)',
    togglePolarity: 'Toggle Light / Dark',
    toggleKeyboard: 'Show / Hide Keyboard',
    audioMidi: 'Audio & MIDI Settings...',
    aboutTitle: 'ABDPro008',
    aboutSubtitle: '8-Voice Analog Polysynth (Pro-800 / Prophet-600)',
  },
  hud: {
    audioOn: 'Audio ON',
    audioTooltip: 'Native / WebUI audio status',
    polarityLight: 'Light',
    polarityDark: 'Dark',
    midiLabel: 'MIDI',
    vuTitle: 'Master Stereo Level',
  },
  lcd: {
    bankLabel: 'PRO-800',
    prevPreset: 'Previous Preset',
    nextPreset: 'Next Preset',
    init: 'INIT',
    rnd: 'RND',
    compare: 'CMP',
    panic: 'PANIC',
  },
  drawer: {
    badge: 'DETAIL',
    defaultModule: 'Module',
    primary: 'Primary',
    expanded: 'Detail',
    shared: 'Shared / Mix',
    empty: 'No controls in this module.',
  },
  notices: {
    sysexLoaded: 'SysEx imported: {name} ({count})',
    sysexExported: 'Patch .syx exported: {name}',
    sysexError: 'Could not read SysEx file',
  },
};

export const en = deepMergeLocales(SHARED_EN, pro008En);
