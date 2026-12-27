/**
 * ABDPro008 — panel/pro008Panel.js
 * Standalone wrapper mounting the canonical Pro008EnginePanel with local oscillator range controls.
 */

import { Pro008EnginePanel, registerEngineMetadata } from '@abdsynths/shared/components/synth-engines';
import { mountKitBlockGroup } from '@abdsynths/shared/components/unit-kit';
import { PRO008_BLOCK_ROWS } from './pro008Blocks.js';
import { PRO008_STANDALONE_UNIT_ID } from './pro008BlockDrawer.js';

registerEngineMetadata('pro800_synth', {
  typeId: 'pro800_synth',
  displayName: 'Behringer Pro-800',
  shortBadge: 'PRO8',
  category: 'analog_modeling',
  defaultImage: './assets/models/thumbs/abd-pro008.webp',
  description: '8-voice analog polysynth inspired by Behringer Pro-800 / Prophet-600.',
});

class ABDPro008Panel extends Pro008EnginePanel {
  _buildFaceplate(shell, options) {
    const pane = shell.getPane('synth');
    if (!pane) return;
    const faceplate = document.createElement('section');
    faceplate.className = 'pro008-faceplate';
    faceplate.innerHTML = `
      <header class="pro008-faceplate-header">
        <div class="pro008-faceplate-title-group">
          <span class="pro008-faceplate-badge">PRO-800</span>
          <span class="pro008-faceplate-sub">8-VOICE POLYPHONIC ANALOG SYNTHESIZER // CEM3320 VCF</span>
        </div>
        <span class="pro008-faceplate-flow">POLY-MOD &rarr; VCO A / B &rarr; 4-POLE VCF &rarr; VCA</span>
      </header>`;
    pane.appendChild(faceplate);

    this.blockGroups = [];
    for (const row of PRO008_BLOCK_ROWS) {
      const grid = document.createElement('div');
      grid.className = 'abd-kit-grid abd-kit-grid--blocks pro008-blocks-grid';
      grid.dataset.row = row.row;
      faceplate.appendChild(grid);
      const grp = mountKitBlockGroup(grid, shell.scope, this.bridge, row.sections, {
        unitId: options.unitId || 'pro800_synth',
        locale: this.locale,
        context: shell.context,
        onOpenDrawer: options.onOpenDrawer,
      });
      grp.evaluateConditions(this.bridge.getState());
      this.blockGroups.push(grp);
    }
  }
}

export function createPro008Panel(container, bridge, options = {}) {
  return new ABDPro008Panel(container, bridge, {
    ...options,
    unitId: PRO008_STANDALONE_UNIT_ID,
    showHeaderBar: false,
    showTabBar: false,
    externalTelemetry: true,
    useRawBridge: true,
  });
}
