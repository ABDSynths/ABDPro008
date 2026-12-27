/**
 * ABDPro008 — panel/pro008BlockDrawer.js
 * Thin wrapper delegating to @abdsynths/shared UnitKit createBlockDrawer (< 30 lines).
 */

import { createBlockDrawer, registerUnitOverride } from '@abdsynths/shared/components/unit-kit';
import { t } from '../i18n/index.js';

export const PRO008_STANDALONE_UNIT_ID = 'pro008_standalone';

registerUnitOverride(PRO008_STANDALONE_UNIT_ID, {
  expandMode: 'drawer',
  instanceLayout: 'switcher',
  knobTicks: 11,
});

export function createPro008BlockDrawer(bridge, getLocale = () => 'es', onParamChange = null) {
  return createBlockDrawer({
    id: 'pro008-block-drawer',
    unitId: PRO008_STANDALONE_UNIT_ID,
    side: 'right',
    bridge,
    getLocale,
    t,
    onParamChange,
  });
}
