import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';
import { createSynthViteConfig } from '../ABDShared/Components/StandaloneHost/createSynthViteConfig.js';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig(createSynthViteConfig({
  synthRoot: __dirname,
  devPort: 5351,
  bankModelId: 'behringer-pro800',
  sharedAssets: [
    'bender.png',
    'backgrounds/bg_tile512.webp',
    'models/abd-pro008.webp',
    'models/thumbs/abd-pro008.webp',
    'models/behringer-pro800.webp',
  ],
}));
