import { describe, expect, it } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(__dirname, '..');

function walk(dir, exts) {
  const out = [];
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === 'node_modules' || entry.name === 'dist' || entry.name.startsWith('build')) continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full, exts));
    else if (!entry.name.endsWith('.gen.js') && exts.some((ext) => entry.name.endsWith(ext))) out.push(full);
  }
  return out;
}

describe('ABDPro008 Suite Standards Compliance', () => {
  it('keeps all JS/TS/CSS files under WebUI/src strictly < 200 lines and main.js < 150 lines', () => {
    const files = walk(path.join(ROOT, 'WebUI', 'src'), ['.js', '.ts', '.css']);
    expect(files.length).toBeGreaterThan(0);
    for (const f of files) {
      const lines = fs.readFileSync(f, 'utf8').split(/\r?\n/).length;
      const limit = f.endsWith('main.js') ? 150 : 200;
      expect(lines, `${path.relative(ROOT, f)} has ${lines} lines (limit < ${limit})`).toBeLessThan(limit);
    }
  });

  it('keeps all C++ files under Source/ and Tests/ strictly < 300 lines', () => {
    const files = [
      ...walk(path.join(ROOT, 'Source'), ['.h', '.cpp']),
      ...walk(path.join(ROOT, 'Tests'), ['.h', '.cpp']),
    ];
    expect(files.length).toBeGreaterThan(0);
    for (const f of files) {
      const lines = fs.readFileSync(f, 'utf8').split(/\r?\n/).length;
      expect(lines, `${path.relative(ROOT, f)} has ${lines} lines (limit < 300)`).toBeLessThan(300);
    }
  });

  it('has zero color literals (#hex, rgb, rgba, hsl, hsla) in CSS files', () => {
    const cssFiles = walk(path.join(ROOT, 'WebUI', 'src'), ['.css']);
    const colorRe = /#[0-9a-fA-F]{3,8}\b|\brgba?\s*\(|\bhsla?\s*\(/;
    for (const f of cssFiles) {
      const content = fs.readFileSync(f, 'utf8');
      expect(colorRe.test(content), `${path.relative(ROOT, f)} contains forbidden color literal`).toBe(false);
    }
  });

  it('has zero JUCE references in dry/ and Source/', () => {
    const cppFiles = [
      ...walk(path.join(ROOT, 'dry'), ['.txt', '.cmake']),
      ...walk(path.join(ROOT, 'Source'), ['.h', '.cpp']),
    ];
    for (const f of cppFiles) {
      const content = fs.readFileSync(f, 'utf8');
      expect(/juce/i.test(content), `${path.relative(ROOT, f)} references JUCE`).toBe(false);
    }
  });

  it('aligns parameters_schema.json totalParameters with entries and registry kParameterCount', () => {
    const schema = JSON.parse(fs.readFileSync(path.join(ROOT, 'Source', 'State', 'parameters_schema.json'), 'utf8'));
    const registry = fs.readFileSync(path.join(ROOT, 'Source', 'Generated', 'ParameterRegistry.gen.h'), 'utf8');
    const match = registry.match(/kParameterCount\s*=\s*(\d+)/);
    expect(match, 'kParameterCount not found in ParameterRegistry.gen.h').not.toBeNull();
    const registryCount = Number(match[1]);
    expect(schema.totalParameters, 'totalParameters must match parameters length').toBe(schema.parameters.length);
    expect(schema.totalParameters, 'totalParameters must match registry kParameterCount').toBe(registryCount);
  });
});
