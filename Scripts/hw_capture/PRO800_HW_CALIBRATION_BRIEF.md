# Brief Maestro — Caracterización Completa, Extracción de LUTs/ADSR y Paridad Online/Offline (Behringer Pro-800 vs `ABDPro008.vst3`)

> **Propósito:** Este documento es una especificación autónoma para que otro LLM / agente ejecute de principio a fin la captura offline, extracción de leyes físicas / LUTs / curvas ADSR y comparación de paridad (offline + online) entre el **Behringer Pro-800** real conectado a este equipo y el emulador **ABDPro008**.
>
> **Criterio rector:** No basta con que las tomas "suenen parecido" ni con medir diferencias globales en dB. El objetivo es **capturar la ley de respuesta exacta de cada parámetro (0–65535 / 14-bit CC)**, la forma temporal completa de las envolventes (VCA y VCF en sus 4 modos `Exp/Lin × Fast/Slow`) y las no linealidades analógicas (CEM3340, CEM3320, OTA, saturación del mezclador, dispersión de 8 voces), de modo que **cualquier preset `.syx` real cargado en `ABDPro008` se comporte fielmente al hardware original**.

---

## 1. Hardware y Metrología Ya Verificados en Este Equipo

No pierdas tiempo redescubriendo el rig; ya está verificado y calibrado:

- **Sintetizador:** Behringer Pro-800 conectado por **USB-MIDI** y audio mono a la entrada 1 de la **Roland AIRA MX-1**.
- **Puertos MIDI:**
  - `mido` Output: `PRO 800 3` (canal MIDI **1**; usar selector parcial `"PRO 800"`).
  - `mido` Input: `PRO 800 1`.
  - **Estado MIDI verificado:** Notas y **CC Rx funcionan correctamente** en canal 1. Las consultas SysEx de solo lectura (`06 00`, `08 00`, `77 7E 03`) no devolvieron respuesta en 1.5 s; trabaja siempre por **MIDI CC (MSB+LSB 14-bit) y Program Change**.
- **Interfaz de Audio (`1-2 (MX-1)`, entrada 1):**
  - En `ABDAudioLab_Cli.exe`: `--device 0 --in-ch 1` (`[Windows Audio] 1-2 (MX-1)` a **`96000 Hz`**).
  - En Python (`sounddevice`): índice **`62`** (`1-2 (MX-1) (Windows WASAPI)`, **`--sr 96000`** obligatorio; `48000 Hz` falla con `PaErrorCode -9997` bajo WASAPI). *Si cambia la enumeración USB, verifica antes con `--list-devices`.*
- **Gain Staging y Afinación Base (verificados el 2026-12-23):**
  - Volumen físico del Pro-800 a las **3 en punto**. **NO modifiques la ganancia de la MX-1** salvo clipping inesperado:
    - Piso de ruido en reposo: **`-78.30 dBFS` RMS / `-63.58 dBFS` peak** (`dcOffset ≈ -1.9e-7`).
    - `Init Saw C3` (`CC 7 = 100`, 1 osc): `-15.85 dBFS` peak / `-21.04 dBFS` RMS (`SNR 57.26 dB`).
    - `Osc A + Osc B al 100%` (`CC 7 = 100`): `-8.56 dBFS` peak / `-15.79 dBFS` RMS (`0` clipping).
    - `Unison Detune = 64` (8 voces sumadas): **`-0.61 dBFS` peak** (`0` clipping).
  - Afinación tras *Auto-Tune*: `C2..C5` dentro de **`+3.45` a `+5.72 cents`**; dispersión entre las 8 voces de **`1.40 cents`** (`+3.31` a `+4.70 cents`).
- **Captura rápida ya realizada y validada (no borrar):**
  - Carpeta: `D:\desarrollos\ABDSynths\ABDPro008\hw_captures\pro800_20261223_212822\`
  - Manifiesto: `D:\desarrollos\ABDSynths\ABDPro008\hw_captures\pro800_20261223_212822\manifest.json` (`32` tomas @ `96000 Hz`, 32-bit float, `0` clipping, `0` tomas mudas).

---

## 2. Mapa Exacto de Herramientas, Binarios y Código Fuente

### Binarios y CLI de Metrología
- **CLI principal:** `D:\desarrollos\ABDSynths\ABDAudioLab\build\ABDAudioLab_Cli_artefacts\Release\ABDAudioLab_Cli.exe`
  - Subcomandos clave:
    - `devices list --format summary`
    - `calibrate noise --device 0 --in-ch 1 --dur-sec 1.5 --format json`
    - `record --device 0 --in-ch 1 --midi-out "PRO 800" --midi-ch 1 --midi-note <N> --out <wav>`
    - `vst3 inspect --plugin "D:\desarrollos\ABDSynths\ABDPro008\build-dry\Release\ABDPro008.vst3" --format json`
    - `vst3 render --plugin <vst3> --out <wav> [--midi-note N] [--param id=0..1]`
    - `compare --ref <hw.wav> --cand-vst3 "D:\desarrollos\ABDSynths\ABDPro008\build-dry\Release\ABDPro008.vst3" --align --normalize-gain --format json`
    - Modos DSP (`--mode <name> --wav <wav>`): `gain_snr`, `pitch`, `filter`, `self_osc`, `keytrack`, `envelope`, `modulation`, `knob_law`, `waveshaper`, `imd`, `linear_check`. (Consulta flags con `ABDAudioLab_Cli.exe --help <mode>`).
- **Scripts de ajuste y paridad en ABDAudioLab:**
  - `D:\desarrollos\ABDSynths\ABDAudioLab\tools\fit_greybox_laws.py`
  - `D:\desarrollos\ABDSynths\ABDAudioLab\tools\parity_calibrator_ci.py`

### Emulador VST3 y Documentación Pro-800
- **VST3 compilado:** `D:\desarrollos\ABDSynths\ABDPro008\build-dry\Release\ABDPro008.vst3` (UID `VST3-ABDPro008-7b71826f-c3883a00`, 83 parámetros de sinte + parámetros de rack).
- **Especificación de parámetros:** `D:\desarrollos\ABDSynths\ABDPro008\Source\Plugin\Pro008ParamSpecs.h`
- **Referencia SysEx y tabla CC (fw 1.4.6):** `D:\desarrollos\ABDSynths\ABDPro008\DOCS\PRO-800_SysEx_Reference.md`
- **Banco SysEx de fábrica:** `D:\desarrollos\ABDSynths\ABDPro008\DOCS\PRO-800_Presets_v1-4-4.syx`
- **Contrato de hardware:** `D:\desarrollos\ABDSynths\ABDShared\Contracts\behringer_pro800.json`
- **Suite de captura actual:**
  - `D:\desarrollos\ABDSynths\ABDPro008\Scripts\hw_capture\pro800_hw_capture.py`
  - `D:\desarrollos\ABDSynths\ABDPro008\Scripts\hw_capture\pro800_hw_io.py`
  - `D:\desarrollos\ABDSynths\ABDPro008\Scripts\hw_capture\pro800_hw_recipes.py`

### Archivos C++ donde viven las Curvas, LUTs y Leyes del DSP
1. `D:\desarrollos\ABDSynths\ABDPro008\Source\Dsp\Pro008Curves.h` — `mixerGain`, `pulseDuty`, `noiseGain`, `freeCents`, `oscFreqCents`, `fineBCents`, `cutoffHz`, `envAttackSec`, `envDecaySec`, `envReleaseSec`, `sustainLevel`, `lfoHz`, `vibHz`, `modDelaySec`, `glideSec`, `unisonDetuneCents`, `voiceTolerance`.
2. `D:\desarrollos\ABDSynths\ABDPro008\Source\Dsp\Pro008Osc.h` — `kTriAmp`, `kSqrAmp`, `kTriDlySec`, `kEdgeDlySec`, `triSkew`, `pwHighLaw`, `mixerHp1`, `mixerOtaTanh`, `renderOscA` (hard sync), `renderOscB`.
3. `D:\desarrollos\ABDSynths\ABDPro008\Source\Dsp\Pro008Voice.cpp` — sleds/RC (`rcCv_`, `vcaSmK_`, `aslewK_`, `fslewK_`, `rcNoise_`), `drift_`, `vel_`, `filterEnvAmount`, `polyMod`, VCA/VCF routing.
4. `D:\desarrollos\ABDSynths\ABDPro008\Source\Dsp\Pro008MidiMap.h` — mapeo CC 14-bit (`8–42` MSB + `80–117` LSB) y switches `48–79`.
5. `D:\desarrollos\ABDSynths\ABDPro008\Source\Dsp\Pro008SysExCodec.cpp` — conversión `0..65535` ↔ `0..127` (`u16To127`) y decodificación de bytes `d[0..172]`.
6. `D:\desarrollos\ABDSynths\ABDPro008\Source\Dsp\Pro008Env.h` → `D:\desarrollos\ABDSynths\ABDShared\Code\SynthCore\DualCurveAdsr.h` — forma de curva `Exp` vs `Lin` (`setAttackStart`, coeficientes RC).
7. `D:\desarrollos\ABDSynths\ABDPro008\Source\Dsp\Pro008Vcf3320.h` → `D:\desarrollos\ABDSynths\ABDShared\Code\DspCore\DspCem3320Vcf.h` — `Cem3320Profile::pro800()` (`warpF`, `warpN`, `kslope`, `fbHigh`, `fbLag`, `resonanceKHermite`, `stage1Sat`, `stage234Sat`).

---

## 3. FASE 0 — Correcciones y Validaciones Previas a la Captura Larga

Antes de lanzar la captura masiva de LUTs, inspecciona y corrige estos **5 puntos concretos** en `pro800_hw_io.py` y `pro800_hw_recipes.py` (creando una variante o ampliando la suite con `--suite lut_full` para no romper `--suite quick`/`all`):

1. **Valores stepped de `LFO Shape` (`CC 57`):**
   - `pro800_hw_recipes.py` enviaba `0..5`, pero `PRO-800_SysEx_Reference.md` §8 y `Pro008MidiMap.h` (`val / 22`) usan zonas escalonadas: `Pulse=0, Tri=22, Rand=44, Sin=66, Noise=88, SawUp=110`. Usa los centros de zona.
2. **Destinos de `LFO` (`CC 59` vs `CC 74/75/76`):**
   - En fw 1.4.6, `CC 59` selecciona target de oscilador (`AB=0, A=33, B=66, VCA=99`), mientras que los destinos `Freq` (`CC 74`), `Filter` (`CC 75`) y `PW` (`CC 76`) son switches `0 / 64` (o `127`). Valida qué combinación activa exactamente cada ruta en el hardware.
3. **`Keytrack` (`CC 60`) y `Osc Freq Mode` (`CC 68`/`CC 69`):**
   - `CC 60`: `Off=0, Half=43, Full=86` (o `127`).
   - En `Init Saw`, fija `CC 68 = 64` (`Oct`) y `CC 8 = 64` para evitar cuantización o deriva del modo `Free`, excepto cuando estés midiendo específicamente la curva de `Free`.
4. **Sonda empírica de polaridad `Env Speed` (`CC 62` y `CC 72`):**
   - Graba 2 tomas cortas de `amp_att = 80` con `CC 72 = 0` vs `CC 72 = 127` (y lo mismo para `CC 62` en filtro) y mide la duración real del ataque para confirmar sin ambigüedad qué valor corresponde a `Fast` y cuál a `Slow` en este firmware.
5. **Soporte 14-bit (`MSB + LSB`) en `pro800_hw_io.py`:**
   - Según `PRO-800_SysEx_Reference.md` §8 y `Pro008MidiMap.h`, cada continuo `8..42` tiene un LSB en `80..117` (`fineCcToCoarse`). Añade un helper `send_param_u16(port, ch0, coarse_cc, u16_0_65535)` que envíe primero `MSB = (u16 >> 9) & 0x7F` y luego `LSB = (u16 >> 2) & 0x7F` (o `val14 >> 7` y `val14 & 0x7F`) para muestrear puntos exactos entre detents (p. ej. zona muerta `0..10%`, codos de envolventes, umbral de auto-oscilación y `Free Freq`).
   - **Nota sobre `Unison`:** `perf_unison_detune_064` ya llegó a `-0.61 dBFS` peak; vigila `clipped == False` en las tomas de Unison y acuerdos densos. Si alguna toma de Unison clipeara, reduce `CC 7` a `85` exclusivamente para esa toma y registra el `CC 7` en el `manifest.json` para compensar la ganancia al comparar.

---

## 4. FASE 1 — Captura Offline Completa (Dataset Permanente de LUTs + SysEx)

Guarda la campaña en un directorio dedicado con `--resume` obligatorio (p. ej. `ABDPro008/hw_captures/pro800_lut_campaign_YYYYMMDD/`) a **`96000 Hz`, 32-bit float, 1 canal (`--audio-in 62 --sr 96000`)**. No envíes `CC 3` (`Master Tune`) en los resets.

### Matriz Exhaustiva de Medición (Parámetro → CC → Offset SysEx → Destino C++ → Ley/LUT a Extraer)

| Bloque | Parámetro / Fenómeno | CC (MSB/LSB) | Offset SysEx (`d`) | Función C++ objetivo | Rejilla recomendada | Métrica física a extraer |
|---|---|---|---|---|---|---|
| **OSC** | `Osc A Freq` (`Free`) | `CC 8 / 80` (`CC 68=0`) | `d[5..6]`, `d[74]` | `freeCents(u)` | 33 pts (`0..65535`) | F0 en Hz → desviación en **cents** respecto a C3 |
| **OSC** | `Osc A Freq` (`Semi` / `Oct`) | `CC 8` (`CC 68=32, 64`) | `d[5..6]`, `d[74]` | `oscFreqCents(m, u)` | 25 pts (`Semi`), 7 pts (`Oct`) | Fronteras de salto (detents/zonas) y cents |
| **OSC** | `Osc B Fine` | `CC 14 / 86` | `d[17..18]` | `fineBCents(u)` | 13 pts (`0..65535`) | Cents reales (verificar asimetría `-22c..+25.5c`) |
| **OSC** | `Pulse Width` (Osc A y B) | `CC 10/82`, `CC 13/85` | `d[9..10]`, `d[15..16]` | `pulseDuty(u)` / `pwHighLaw(u)` | 17 pts (`0..65535`) | Duty cycle real (%) y asimetría de bordes |
| **OSC** | Formas `Saw/Tri/Pulse` + combos | `CC 48..53` | `d[55..60]` | `kTriAmp`, `kSqrAmp`, `triSkew`, `kTriDlySec`, `kEdgeDlySec` | 3 ondas + combos × `C2,C3,C4,C5,C6` | RMS relativo, THD, H1..H16, fase/skew con el pitch |
| **OSC** | `Hard Sync` (Osc B → A) | `CC 54` + `CC 8` | `d[61]` | `renderOscA` | 9 ratios (`OscA` barrido sobre `OscB`) | Espectro armónico y amplitud del salto de fase |
| **MIX** | `Osc A/B Level` + `Noise` | `CC 9/81`, `12/84`, `37/113` | `d[7..8]`, `d[13..14]`, `d[88..89]` | `mixerGain`, `noiseGain`, `mixerOtaTanh`, `rcNoise_` | 17 pts (`0..65535`) + `A+B` hot | Zona muerta inferior, curva dB, THD/saturación OTA, espectro del ruido |
| **VCF** | `Cutoff` (auto-oscilación `Res=127`) | `CC 15 / 87` (`CC 16=127`) | `d[19..20]` | `cutoffHz(u)` + `warpF/N` | 33 pts (`0..65535`, ruido/osc off) | F0 exacta (Hz) de la senoide auto-oscilante |
| **VCF** | `Cutoff` (respuesta sobre ruido) | `CC 15 / 87` (`CC 16=0`, `Noise=110`) | `d[19..20]` | `Cem3320Vcf` | 17 pts | Polo -3dB/-12dB, pendiente (24 dB/oct), techo HF |
| **VCF** | `Resonance` (`K(r)` + bass drop) | `CC 16 / 88` | `d[21..22]` | `resonanceKHermite`, `fbHigh/fbLag` | 17 pts (con ruido y con Saw C2/C3) | Altura de pico Q, umbral exacto de auto-oscilación, caída de fundamental (dB) |
| **VCF** | `Keytrack` + `Keytrack Ref` | `CC 60`, `CC 78` | `d[67]`, `d[169]` | `filterKeyTrack` | `Off/Half/Full` × `C1,C2,C3,C4,C5` (auto-osc) | Semitonos/octava reales y nota pivote |
| **VCF** | `Filter Env Amount` (bipolar) | `CC 17 / 89` | `d[23..24]` | `Pro008Voice.cpp` | 13 pts (`0..65535`) con `Cutoff=48` | Excursión real de cutoff (en octavas/Hz) al pico del env |
| **VCF** | `Overdrive OTA` | `CC 9` × `CC 16` | — | `stage1Sat`, `stage234Sat` | Matriz `4 niveles × 4 resonancias` | Compresión, H2/H3 y recorte asimétrico |
| **ENV** | **VCA `Attack`** (4 modos) | `CC 25/101`, `CC 63`, `CC 72` | `d[39..40]`, `d[70]`, `d[165]` | `envAttackSec` + `DualCurveAdsr` | 15 pts × `Exp/Lin` × `Fast/Slow` | Tiempo `10–90%` (s) + **trayectoria normalizada `y(t)`** (forma de curva) |
| **ENV** | **VCA `Decay`** (4 modos) | `CC 24/100`, `CC 63`, `CC 72` | `d[37..38]` | `envDecaySec` + `DualCurveAdsr` | 15 pts × `Exp/Lin` × `Fast/Slow` (`Sus=0`) | Tiempo `90–10%` / `τ` + trayectoria `y(t)` |
| **ENV** | **VCA `Sustain`** | `CC 23 / 95` | `d[35..36]` | `sustainLevel(u)` | 15 pts (enfatizando `0..20%`) | Zona muerta inferior, pendiente lineal/dB |
| **ENV** | **VCA `Release`** (4 modos) | `CC 22 / 94`, `CC 63`, `CC 72` | `d[33..34]` | `envReleaseSec` + `DualCurveAdsr` | 13 pts × `Exp/Lin` × `Fast/Slow` | Tiempo `90–10%` tras `note_off` + trayectoria `y(t)` |
| **ENV** | **VCF `A/D/S/R`** (4 modos) | `CC 21..18` (`93..90`), `61`, `62` | `d[25..32]`, `d[68..69]` | `filtEnv_` + `DualCurveAdsr` | 9–13 pts × `Exp/Lin` × `Fast/Slow` (sobre `Cutoff` o auto-osc) | Verificar si las leyes VCF Env son idénticas a VCA Env o difieren en tiempos/curva |
| **LFO** | `LFO Rate` (`Slow` y `Fast`) | `CC 28/104`, `CC 58` | `d[45..46]`, `d[65]` | `lfoHz(u, fast)` | 15 pts `Slow` + 15 pts `Fast` | Frecuencia real (Hz) mediante demodulación de pitch/filtro |
| **LFO** | `LFO Shape` (6) & `Amount` | `CC 57`, `CC 29/105`, `59`, `74..76` | `d[64]`, `d[47..48]`, `d[66]` | `Pro008Engine` / `Voice` | 6 formas + 9 niveles de depth × `Freq/VCF/PW` | Forma temporal real y profundidad (cents / oct / % PW) |
| **LFO** | `Mod Delay` & `Vibrato` | `CC 33/109`, `34/110`, `35/111` | `d[76..81]` | `modDelaySec`, `vibHz` | 11 pts `Delay` + 9 pts `Vib Speed/Amt` | Tiempo de rampa/retardo (s), Hz de vibrato, cents |
| **PMOD** | `Poly-Mod` (`FEnv` y `Osc B`) | `CC 26/102`, `27/103`, `55`, `56` | `d[41..44]`, `d[62..63]` | `Pro008Voice.cpp` | 9 pts `FEnv→FreqA/VCF` + 9 pts `OscB→FreqA/VCF` | Excursión en semitonos/octavas e índice FM real |
| **PERF** | `Glide` (`Time` y `Rate`) | `CC 30/106`, `CC 79` | `d[49..50]`, `d[170]` | `glideSec(u)` | 11 pts `Time` + 9 pts `Rate` (`C2→C4`, `C3→C4`) | Duración real y forma (lineal en semitonos vs exponencial RC) |
| **PERF** | `Unison Detune` & `8 Voces` | `CC 65`, `CC 36/112`, `CC 77` | `d[82..83]`, `d[71]`, `d[168]` | `unisonDetuneCents`, `voiceTolerance` | 7 pts `Detune` + 16 disparos `C3` | Cents por voz, spread stereo/pan, tolerancias por voz |
| **PERF** | `Velocity` (`VCA`/`VCF`), `PB` | `CC 31/107`, `32/108`, `42/117` | `d[51..54]`, `d[171..172]` | `Pro008Voice.cpp` | 7 niveles vel (`16..127`) × VCA/VCF | Curva de ganancia (dB) y cutoff vs velocity *(atención a posible inversión VCF/VCA documentada en fw)* |

### Corpus de Validación con Presets SysEx Reales de Fábrica
Además de las tomas paramétricas aisladas, graba **16–20 presets reales** del banco de fábrica (`PRO-800_Presets_v1-4-4.syx`, seleccionables por `CC 0 = 0` + `Program Change N`), cubriendo todas las familias sonoras:
- Sugeridos (`PRO-800_SysEx_Reference.md` §9): `0 Organ I`, `1 Classical Brass`, `2 Strings`, `3 Poly Glide I`, `4 Metallic I`, `5 Triangle Waves`, `7 Mini Lead`, `13 Clav I`, `14 Perc EPiano`, `15 Flute`, `17 Sync I`, `27 Full Bass`, `53 PWM I`, `54 High Plucky`, `55 Descending Bell`, `57 Nasal Bass`, `77 Fat Octaves`, `91 Filter Funk`.
- **Frase MIDI determinista idéntica para todos:**
  1. Nota corta staccato `C3` (`vel=100`, `0.15 s`) + cola `0.6 s`
  2. Nota sostenida `C3` (`vel=100`, `1.8 s`) + release `1.2 s`
  3. Nota suave `C3` (`vel=45`, `0.8 s`) para validar velocity
  4. Acorde de 4 notas `Cmaj7` (`48, 55, 59, 64`, `vel=90`, `2.0 s` + release `1.2 s`)

---

## 5. FASE 2 — Extracción de LUTs/Curvas y Comparativa Offline vs `ABDPro008.vst3`

Una vez completada la captura offline (ya sin depender del hardware para analizar):

1. **Extracción de curvas medidas (`measured_luts.json`):**
   - Para cada parámetro barrido, genera pares `(u_norm, valor_fisico)` (y en ADSR, además de tiempos `10–90%` / `τ`, guarda la envolvente temporal normalizada para verificar la ley exponencial/lineal).
   - Usa `ABDAudioLab_Cli.exe` (`--mode pitch`, `envelope`, `filter`, `self_osc`, `keytrack`, `modulation`, `knob_law`, `gain_snr`) combinado con Python (`scipy`/`numpy`) donde haga falta alta precisión FFT o demodulación.
2. **Contraste de leyes contra el C++ actual (`CURVE_GAP_REPORT.md`):**
   - Evalúa las funciones actuales de `Pro008Curves.h`, `Pro008Osc.h`, `DspCem3320Vcf.h` y `DualCurveAdsr.h` en los mismos puntos `u`.
   - Utiliza `D:\desarrollos\ABDSynths\ABDAudioLab\tools\fit_greybox_laws.py` o ajuste polinómico/Hermite monótono para cuantificar el error (`R²`, error máximo absoluto y relativo). Decide para cada parámetro si conviene **ley analítica cerrada** o **LUT monótona / Hermite**.
3. **Comparación sistemática contra `ABDPro008.vst3` (`VST_PARITY_REPORT.md` + CSV):**
   - Renderiza con `ABDPro008.vst3` (vía `ABDAudioLab_Cli.exe vst3 render` o `compare --ref <hw.wav> --cand-vst3 ... --align --normalize-gain`) tanto las tomas aisladas como los **16–20 presets de fábrica** (cargando los mismos valores decodificados desde `PRO-800_Presets_v1-4-4.syx` o mapeando con `Pro008SysExCodec.cpp`).
   - Reutiliza las métricas de `parity_calibrator_ci.py` (espectro 24 bandas, correlación de envolvente, centroide espectral en octavas, ESR dB, RMS/peak delta, composite score).

---

## 6. FASE 3 — Validación Online Adaptativa (Hardware en Vivo vs VST3)

Con el Pro-800 conectado:
1. Para cualquier curva donde la comparación offline detecte un codo mal resuelto o error superior a tolerancia (`> 2%` en cutoff/ADSR/LFO, `> 2 cents` en pitch/fine/unison, `> 1.5 dB` en mixer/sustain/bass-drop), captura **puntos intermedios adaptativos (bisección)** en vivo.
2. Si se aplican cambios en C++ (y el usuario compila el VST3), vuelve a ejecutar el subconjunto crítico en vivo (`--ref` hardware vs `--cand-vst3` nuevo) para certificar la mejora.

---

## 7. Reglas Operativas, Seguridad y Entregables Esperados

- **Shell:** Windows PowerShell 5.1 (usa `;` en lugar de `&&`/`||`; para Python inline usa here-strings `@' ... '@ | python -`).
- **Seguridad SysEx:** **PROHIBIDO** enviar comandos SysEx de escritura (`0x78`) o factory reset (`0x7D`).
- **Preservación de datos:** No borres capturas previas en `ABDPro008\hw_captures\`. Usa siempre `--resume`.
- **Compilación / Tests C++:** Si modificas código C++ en `ABDPro008` o `ABDShared`, respeta las reglas de RT-safety (cero heap allocation en audio thread, cabeceras `< 300` líneas) y **no ejecutes compilaciones (`cmake --build`, `build.bat`) ni `ABDAudioLab_Tests.exe` por tu cuenta si el repo lo prohíbe** — pide al usuario que compile cuando sea necesario.

### Checklist de Entregables al Terminar
1. Script/recetas ampliadas (`pro800_hw_recipes.py` / `pro800_hw_io.py` corregidos + `--suite lut_full` y corpus SysEx).
2. Dataset offline completo en `ABDPro008\hw_captures\pro800_lut_campaign_<fecha>\` con `manifest.json` limpio (`0` clipping inesperado, `0` tomas mudas).
3. `measured_luts.json`: todas las curvas medidas `(u -> magnitud física)` + formas ADSR normalizadas.
4. `CURVE_GAP_REPORT.md`: tabla comparativa parámetro a parámetro entre el hardware real y `Pro008Curves.h` / `Pro008Osc.h` / `DspCem3320Vcf.h` / `DualCurveAdsr.h`, con snippets/LUTs C++ candidatos.
5. `VST_PARITY_REPORT.md` (y CSV): paridad 5D por bloque y sobre los 16–20 presets reales de fábrica `.syx` entre hardware y `ABDPro008.vst3`.
