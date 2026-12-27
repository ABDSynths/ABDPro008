# Changelog

All notable changes to `ABDPro008` are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.1] - 2026-12-21

### Fixed
- **Audit Remediation & Dual-Host Hardening**: Added `static_assert(std::is_trivially_copyable_v<UiCommand>)` in `Pro008PluginAdapter.h`, restored synchronous Web/Vitest boot with gated native `ensureWorkspaceGate` in `main.js`, wired `HW Scan` (`openHardwareMidiModal` with `behringer_pro800.json`), added `aboutDialog.imageSrc`, `.antigravityignore`, seeded `WORKING FOLDER` `.syx` banks + `_covers/behringer-pro800.webp`, and verified `pnpm test` (`37/37`) + full `build.bat`.

## [0.3.0] - 2026-12-15

### Added
- Phase 4 Pro-800 2x4 hardware faceplate, `pro800` / `pro800-light` theme family (`ABDShared`), standalone `.ico`/`.icns`/`.rc` app icons (`generate_app_icons.py`), and shipped `.syx` factory banks (`behringer-pro800-factory.syx`, `pro800-presets-v144.syx`).
- Phase 5 multi-engine integration into `ABDMCX0X` (`kPro008TypeIndex = 22`) via `ABDShared::Pro008Synth` (`ISoundEngine`), canonical `Pro008EnginePanel` in `ABDShared/Components/SynthEngines/Pro008/`, and `ABDMCX0X/MidiLearn/behringer_pro800.json`.

## [0.2.0] - 2026-12-15

### Added
- Phase 3 WASM DSP target (`wasm/CMakeLists.txt`, `wasm/build_wasm.bat`) with `AudioWorkletProcessor` (`WebUI/src/wasm/pro008Worklet.js`), browser transport (`pro008WasmTransport.js`), and Node WASM parity test (`Tests/pro008WasmParity.test.js`).
- `ABDShared::Arpeggiator` (`SynthCore`) wired into `Pro008Engine` with DAW BPM transport sync (`setTransportContext`).
- `Chord Memory` (SysEx `chordNotes[0..7]` in Unison mode), `Tune Per Note` (`d[94..141]` IEEE-754 LE float + audio-rate pitch offset), and MIDI Program Change (`0xC0`) support.
- `Pro008Vcf3320` 2x internal oversampling and per-voice `DriftEngine` (`SynthCore`) analog component drift.
- `ABDShared::DiagnosticSignalProbe` wired into `Pro008PluginAdapter` and `setDiagnosticProbe` RPC.

## [0.1.0] - 2026-12-15

### Added
- Phase 0/1/2 foundation for `ABDPro008` (Behringer Pro-800 / Prophet-600 inspired 8-voice polysynth).
- `0% JUCE` native `ABDShared::PluginWrapper` integration (`CLAP`, `VST3`, `VST2`, `Standalone`, `ABDPro008_DrySmoke`, `ABDPro008_SysExTest`) in `dry/CMakeLists.txt`.
- Clean-room analytical C++20 DSP engine (`Source/Dsp/`): dual VCO (`Saw`/`Tri`/`Pulse`), Poly-Mod, CEM3320-style 4-pole VCF, dual ADSR envelopes, LFO, Unison, 14-bit MIDI CC, and Pro-800 SysEx codec (`v109`/`v110`/`v111`).
- WebUI on `UnitKit v2` + `@abdsynths/shared` (`WebUI/src/`): block-based parameter editor, patch history, `UnifiedBankModal` + `BanksWorkspaceService` (`<SuiteWorkspaceRoot>`), `GlobalSettingsModal`, `AboutDialog`, ES/EN i18n, and collapsible `@abdsynths/midi-keyb`.
- Shared WebP model thumbnail (`ABDShared/Assets/models/abd-pro008.webp` + `thumbs/abd-pro008.webp`) generated via `ABDShared/Scripts/assets/optimize_model_image.py`.
- Root project scripts and documentation (`build.bat`, `start.bat`, `.gitignore`, `README.md`, `CHANGELOG.md`, `HANDOFF.md`, `ROADMAP.md`).
