# ABDPro008 — Roadmap y Especificación de Arquitectura

> **Arquitectura:** `0% JUCE` sobre `ABDShared::PluginWrapper` (`CLAP` / `VST3` / `VST2` / `Standalone`, C++20), motor DSP **clean-room analítico** (Opción A) y WebUI sobre `UnitKit v2` + `@abdsynths/shared`.
> **Contratos oficiales:** [`behringer_pro800.json`](../ABDShared/Contracts/behringer_pro800.json) · [`behringer_pro800_parameter_spec.json`](../ABDShared/Contracts/behringer_pro800_parameter_spec.json)

---

## Fases de Desarrollo

### Fase 0: Andamiaje `dry/` + WebUI (`0% JUCE`)
- [x] Alta en `pnpm-workspace.yaml`, `package.json`, `vite.config.js`, `vitest.config.js`.
- [x] `dry/CMakeLists.txt` con `abd_add_synth_plugin` (`CLAP`/`VST3`/`VST2`/`Standalone`) + `ABDPro008_DrySmoke`.

### Fase 1: Motor DSP Clean-Room Analítico + `PluginWrapper` + WebUI Base `UnitKit v2`
- [x] `Source/Dsp/`: 8 voces polifónicas, 2 VCO PolyBLEP + Hard Sync + Noise, Poly-Mod audio-rate, VCF 4-polos OTA CEM3320 (`Pro008Vcf3320.h`, oversampling 2×), 2× ADSR Lin/Exp Fast/Slow, LFO 6 formas + Vibrato + Unison + Glide + `DriftEngine` + 8 presets de fábrica.
- [x] `Source/Plugin/`: `Pro008ParamSpecs.h` (58 parámetros SSOT), `Pro008PluginAdapter` (`PluginEngineBase` + `DiagnosticSignalProbe` + transport BPM), `Pro008PluginRpc.cpp`.
- [x] `WebUI/src/`: `StandaloneSynthShell`, `SynthNavBar` + `AboutDialog`, `topLcdBar`, `UnitKit v2` (`mountKitBlockGroup` + `createBlockDrawer`), `11/11` `THEME_FAMILIES` L/D, `I18n` ES/EN, `GlobalSettingsModal` (`<SuiteWorkspaceRoot>`), `UnifiedBankModal` + `onOpenBackup`, `@abdsynths/midi-keyb` colapsable, `HistoryManager`, `NoticeService`, `FileDropRouter`.

### Fase 2: SysEx v109/v110/v111 + Banco de 400 slots + CC 14-bit
- [x] Codec 7→8 bits en C++20 (`Pro008SysExCodec`), importación/exportación `.syx`, Chord Memory, Tune Per Note y alineación completa de `behringer_pro800*.json`.

### Fase 3: Paridad WASM + Arpegiador + QA
- [x] `wasm/CMakeLists.txt` (`abd_add_wasm_plugin`) + `WebUI/src/wasm/pro008Worklet.js` + `Arpeggiator` (`SynthCore`) + `DiagnosticSignalProbe` + `pluginval` Strictness Level 10 + `ABDAudioLab` audit.
- [ ] Calibración fina con `ABDAudioLab` frente a Pro-800 físico (opcional con hardware conectado).

### Fase 4: Carcasa Visual Detallada Pro-800
- [x] Skin específico `pro800` / `pro800-light` sobre tokens semánticos `UnitKit v2` (`13/13` familias L/D).
- [x] Carcasa 2×4 (`PRO008_BLOCK_ROWS`), iconos nativos (`abdpro008.ico`/`.icns`/`.rc`), bancos `.syx` de fábrica y gestión ADR-011 (`UnifiedBankModal`).

### Fase 5: Integración Multi-Motor en `ABDMCX0X` (SSOT `ABDShared`)
- [x] Adaptador `ABDShared::Pro008Synth` (`ISoundEngine` C++20) enlazado por CMake al DSP de `ABDPro008` (Modelo A, 0% duplicación).
- [x] Panel WebUI canónico `Pro008EnginePanel` y bancos `.syx` promocionados a `ABDShared` y consumidos por `ABDPro008` y `ABDMCX0X` (`kPro008TypeIndex = 22`), con perfil `MidiLearn/behringer_pro800.json`.
