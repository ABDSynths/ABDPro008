# HANDOFF — ABDPro008

**Version:** `0.3.1`  
**Current Phase:** Phases 0–5 + Audit Remediation complete (`ABDPro008` Standalone/CLAP/VST3/VST2/WASM + Pro-800 faceplate + `HW Scan` + `ensureWorkspaceGate` + `.syx` banks & `_covers` in `WORKING FOLDER` + `37/37` Vitest + full `build.bat`).

## Verified State
- **SSOT (`ABDShared`):** `ABDShared::Pro008Synth` (`ISoundEngine` C++20 adapter linking `ABDPro008/Source/Dsp`), canonical `Pro008EnginePanel` + `pro008SysexBankStore` + `/banks/pro008/` in `ABDShared`, and `pro800` / `pro800-light` theme family.
- **Standalone (`ABDPro008`):** WASM (`abdpro008_dsp.wasm`), native `dry/` (`CLAP`, `VST3`, `VST2`, `Standalone` with app icon), `ABDPro008_DrySmoke`, `ABDPro008_SysExTest`, Vitest (`4/4` files), `security_scan.mjs` (`0` violations), and `pluginval` Level 10.
- **Workstation (`ABDMCX0X`):** Integrated at `kPro008TypeIndex = 22` (`Pro008SoundEngineTests`, `McxPhase8MultiEngineTests`, `McxNativeSysexBankHydrator.test.ts`, WASM `mcx0x_dsp`, `WebUI/dist`, native `dry/`, and `MidiLearn/behringer_pro800.json`).

## Pending (Optional)
1. **Deep `ABDAudioLab` Calibration:** Full filter/envelope/Poly-Mod/LFO measurement & analytical curve tuning against `PRO8_Ref.vst3` and/or a physical Behringer Pro-800.
