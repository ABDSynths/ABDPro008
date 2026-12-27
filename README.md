# ABDPro008

8-voice polyphonic analog-modeling synthesizer inspired by the Behringer Pro-800 / Sequential Prophet-600.

## Architecture
- **0% JUCE**: Native plugin formats (`CLAP`, `VST3`, `VST2`, `Standalone`) via `ABDShared::PluginWrapper` (`C++20`, `dry/CMakeLists.txt`).
- **Clean-room analytical DSP** (`Source/Dsp/`): 8-voice dual-VCO + Poly-Mod + CEM3320-style 4-pole OTA ladder VCF + dual exponential ADSR envelopes + LFO + Unison + 14-bit MIDI CC + Behringer Pro-800 SysEx (`v109`/`v110`/`v111`).
- **WebUI** (`WebUI/src/`): Built on `UnitKit v2` and `@abdsynths/shared` (`SynthNavBar`, `UnifiedBankModal`, `GlobalSettingsModal` with `<SuiteWorkspaceRoot>`, `AboutDialog`, 11/11 Light/Dark themes, ES/EN i18n, `@abdsynths/midi-keyb`).

## Quick Start
- **Build native targets & WebUI:** `build.bat` (or `cmd /c build.bat nopause`)
- **Run WebUI dev server (port 5345):** `start.bat`
- **Run Vitest suite:** `pnpm --filter abdpro008 test`
- **Run CTest suite:** `ctest --test-dir build-dry -C Release --output-on-failure`

## Documentation
- [ROADMAP.md](ROADMAP.md)
- [CHANGELOG.md](CHANGELOG.md)
- [HANDOFF.md](HANDOFF.md)

## Paso 0 — SDKs y Bancos (`WORKING FOLDER`)

1. En un clon limpio de `ABDShared`, poblar los 7 SDKs fijados:
   ```bash
   node ../ABDShared/Scripts/ci/bootstrap_ci_workspace.mjs --skip-workspace
   ```
2. Hidratar bancos en `WORKING FOLDER`:
   ```bash
   node ../ABDShared/Scripts/abd-tools.mjs banks:hydrate --product abdpro008
   ```
