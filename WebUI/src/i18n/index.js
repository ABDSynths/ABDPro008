/**
 * ABDPro008 — i18n/index.js
 * Tier-2 reactive i18n wrapper built on @abdsynths/shared/i18n.
 */

import { DEFAULT_STORAGE_KEY, createSynthI18n } from '@abdsynths/shared/i18n';
import { en } from './locales/en.js';
import { es } from './locales/es.js';

export const i18n = createSynthI18n({
  locales: { en, es },
  storageKey: DEFAULT_STORAGE_KEY,
  defaultLocale: 'es',
});

export const t = (key, vars) => i18n.t(key, vars);
export const getLocale = () => i18n.getLocale();
export const setLocale = (loc) => {
  const next = loc === 'en' ? 'en' : 'es';
  i18n.setLocale(next);
  if (typeof document !== 'undefined' && document.documentElement) {
    document.documentElement.lang = next;
  }
  return next;
};
export const initI18n = (preferredLocale) => setLocale((preferredLocale || getLocale()) === 'en' ? 'en' : 'es');
export const onLocaleChange = (cb) => i18n.onLocaleChange(cb);
export { en, es };
