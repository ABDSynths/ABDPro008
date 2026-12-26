# Captura Automatizada — Behringer Pro-800 Real

Suite en `ABDPro008/Scripts/hw_capture/` para grabar un dataset offline completo (`WAV` 32-bit float @ 48 kHz + `manifest.json`) del **Behringer Pro-800** real y poder hacer comparativas contra `ABDPro008` sin tener el sinte conectado.

## Preparación del hardware (antes de grabar)
1. **Calentamiento:** enciende el Pro-800 **10–15 minutos** antes de empezar para estabilizar VCOs y filtro CEM3320.
2. **Conexiones:**
   - **USB MIDI** (o DIN MIDI) conectado al PC; verifica que el canal MIDI del Pro-800 coincida con `--midi-channel` (por defecto `1`) y que **CC Rx/Tx** esté activado en `SETTINGS`.
   - **Audio Out** del Pro-800 (cable TS mono) conectado a una entrada de línea de tu interfaz de audio.
   - Pon el potenciómetro físico `VOLUME` del Pro-800 en una posición fija reproducible (p. ej. al 80% / `CC 7 = 100` se envía desde el script).
   - **Desactiva efectos externos** en tu interfaz/DAW (monitorización directa en seco).

## Comandos paso a paso

> **Lanzador interactivo:** puedes ejecutar directamente [`capture_pro800.bat`](capture_pro800.bat) (con doble clic para abrir el menú guiado, o pasando argumentos CLI como `capture_pro800.bat --list-devices`).

### 1. Ver dispositivos MIDI y Audio disponibles
```powershell
python ABDPro008/Scripts/hw_capture/pro800_hw_capture.py --list-devices
```
Si el puerto MIDI se llama `PRO-800`, el script lo autodetecta. Anota el índice `[N]` de tu entrada de audio.

### 2. Calibrar ganancia (`--probe`)
```powershell
python ABDPro008/Scripts/hw_capture/pro800_hw_capture.py --probe --audio-in <INDICE_AUDIO>
```
Ajusta el previo de tu interfaz hasta que `Init Saw C3` marque un pico entre **`-12 dBFS` y `-6 dBFS`** (sin clipping).

### 3. Captura rápida (~1.4 min, 32 tomas clave) o batería completa (~7.4 min, 177 tomas)
- **Rápida (`quick`):**
```powershell
python ABDPro008/Scripts/hw_capture/pro800_hw_capture.py --suite quick --audio-in <INDICE_AUDIO>
```
- **Completa (`all`) — recomendada para tener todas las variaciones offline:**
```powershell
python ABDPro008/Scripts/hw_capture/pro800_hw_capture.py --suite all --audio-in <INDICE_AUDIO>
```
*(Si tu entrada está en el canal 2 de una interfaz estéreo, añade `--channel-offset 1`.)*

### 4. Reanudar si se interrumpe (`--resume`)
```powershell
python ABDPro008/Scripts/hw_capture/pro800_hw_capture.py --suite all --audio-in <INDICE_AUDIO> --out-dir ABDPro008/hw_captures/pro800_YYYYMMDD_HHMMSS --resume
```

## Qué incluye `--suite all`
- **baseline:** piso de ruido/DC, `Init Saw C3` y 8 notas C3 seguidas (dispersión real entre las 8 voces).
- **osc:** Saw/Tri/Pulse (C2/C3/C5), suma de 3 ondas, barrido de Pulse Width, Fine B, modos `Free/Semi/Oct`, Hard Sync, saturación de mezclador A/B, ruido puro.
- **filter:** barrido de Cutoff sobre ruido (12 pts), resonancia (9 pts), auto-oscilación pura (`Res=127`), Keytrack `Off/Half/Full`, overdrive OTA.
- **env:** Amp Attack (`Exp/Lin` × `Fast/Slow`), Decay, Sustain, Release (`Fast/Slow`), Filter Env Amount bipolar.
- **lfo / polymod:** LFO Rate `Slow/Fast`, 6 formas, destinos, Mod Delay, Vibrato, Filter Env → Freq A, Osc B → Freq A (FM) y Filter.
- **perf / musical:** Glide `Time/Rate`, Unison Detune, Pitch Bend, Velocity, y frase `Cmaj7 Pad` para A/B perceptual.

## Suites adicionales de calibración (campaña 2026-12-23)
- `--suite probe`: sondas cortas (incluye polaridad de env speed).
- `--suite lut_full` (805 tomas, 96 kHz float mono): barrido completo de las 17 zonas de cutoff y 33 puntos de Free, PW, mixer/ruido, keytrack, envelopes VCA y VCF, LFO, Poly-Mod, glide, unison, velocity, etc.
- `--suite sysex` (18 tomas): carga presets de fábrica del corpus SysEx (`DOCS/PRO-800_Presets_v1-4-4.syx`, solo Program Change; nunca escritura SysEx `0x78` ni reset `0x7D`).

Ejemplos (SIEMPRE con `--resume`, nunca borrar capturas previas):
```powershell
python Scripts/hw_capture/pro800_hw_capture.py --suite lut_full --audio-in 62 --midi-out "PRO 800" --out-dir hw_captures/pro800_lut_campaign_20261223 --sr 96000 --resume
python Scripts/hw_capture/pro800_hw_capture.py --suite sysex --audio-in 62 --midi-out "PRO 800" --out-dir hw_captures/pro800_sysex_corpus_20261223 --sr 96000 --resume
```

## Análisis y paridad
```powershell
python Scripts/hw_capture/analyze_lut_campaign.py      # -> hw_captures/reports/measured_luts.json + CURVE_GAP_REPORT.md
python Scripts/hw_capture/vst_parity.py                # -> hw_captures/reports/VST_PARITY_REPORT.md + CSV
python Scripts/hw_capture/pro800_laws.py --check       # fija valores clave de lfoFilterOct y detecta divergencia Python vs C++
python Scripts/hw_capture/probe_cc_resolution.py       # sonda de cuantización de CC (LUTs hardware)
python Scripts/hw_capture/probe_fixups.py              # tomas extra de glide unison y VCF release
python Scripts/hw_capture/probe_fixups2.py             # fixups2: glide Unison hold largo + Mod Delay (LFO1 fast 14-bit y VIB LFO2)
python Scripts/hw_capture/probe_fixups3.py             # fixups3: VCF env CV por auto-oscilación, Filter Env Amount bipolar, vibrato aislado, Poly-Mod OscB→FreqA con OscB audible
python Scripts/hw_capture/probe_fixups4.py             # fixups4: Poly-Mod OscB→FreqA/VCF con OscB Free u=0 ~32 Hz y controles
python Scripts/hw_capture/probe_fixups5.py             # fixups5: 3 barridos LFO corregidos a 14-bit reales (LFO amount, mod delay sobre vibrato, vib amount MW=127)
python Scripts/hw_capture/probe_fixups7.py             # fixups7: Poly-Mod FEnv→FreqA con Filter Env sostenido + 14 tomas Poly-Mod OscB por forma
python Scripts/hw_capture/probe_fixups8.py             # fixups8: semántica CC59 (LFO Targets) y switches CC74/75/76 con OscB a frecuencia distinta
python Scripts/hw_capture/probe_fixups9.py             # fixups9: corte real del VCF en el pie (sierra C1/C2, H1..H8 vs Cutoff=127) y cuantización CC15/CC87
```
Notas: `analyze_lut_campaign.py` fusiona las tomas correctivas de `hw_captures/pro800_fixups_20261223` (prefijos `lut_flt_rel_` y `glide_uni_`), `hw_captures/pro800_fixups2_20261224` (`glide_time_long_*`, `probe_y6_glide_uni_65535_vlong`, `lut_mod_delay_fast_*` control negativo, `mod_delay_vib3_*` Mod Delay real sobre VIB LFO2 con CC34=65535) y `hw_captures/pro800_fixups3_20261224` (`vcfcv_att/dec/rel_*` VCF env CV por auto-oscilación, `fenvsc_*` Filter Env Amount bipolar, `vibfree2_*` vibrato aislado MW=0, `pmoscb_on_*` Poly-Mod OscB→FreqA con OscB Saw Level=32768 Freq=16384) y `hw_captures/pro800_fixups4_20261224` (`pm4_fa_*` Poly-Mod OscB→FreqA, `pm4_fv_*` OscB→VCF con OscB Free u=0 ~32 Hz y level=16384, controles `pm4_fa_lvl0_65535` / `pm4_fv_lvl0_65535` y referencia `pm4_oscb_ref`) y `hw_captures/pro800_fixups5_20261224` (`lut_lfo_amt_*` LFO amount → Freq/Filter/PW a 14-bit reales, `lut_mod_delay_*` Mod Delay sobre VIB LFO2 con CC34=65535 14-bit, `lut_vib_amt_*` Vibrato Amount con MW=127 y target=Vibrato a 14-bit reales). El glide de `glide_time` se mide con tracker ACF (`acf_f0_track`). **Poly-Mod FEnv→FreqA = ±2880 c verificados** (span 5760 c, lineal, 720 c por paso de 1/8) con Filter Env sostenido al máximo (`pro800_fixups7_20261224`, `pm7_fenv_*`: CC26 u16 0/16384/49151/65535 → 49.34/113.33/605.59/1373.79 Hz, base ~260.3 Hz); ley C++ `pmEnvAmt * 2880.0f * fe * fVelMod`. No son 2348/2350 c. La tabla anterior de ~587 c/paso de `CURVE_GAP_REPORT.md` usaba una envolvente no sostenida (caída de la envolvente durante la captura) y queda solo como referencia histórica. `probe_fixups2.py`, `probe_fixups3.py` y `probe_fixups4.py` son resume-safe por id/wav del manifiesto. Fixups8 (`probe_fixups8.py`, 15 tomas) confirma que CC59 no enruta LFO audible y que solo CC74/75/76 enrutan Freq/Filter/PW; el AM de `lfo_rate_*`/`lfo_shape_*` de la campaña es LFO→Filter por el switch físico CC75 ON (estado persistente entre tomas), y `vst_parity.py` reconstruye ese estado por sesión (inicial Filter ON). `vst_parity.py` mapea CC→índice real de parámetro VST mediante el orden de `vst3 inspect` (build #816, 83 parámetros), decodifica el corpus SysEx y pasa la velocity real de cada receta con `--velocity` a `compare`. El decodificador SysEx fija `modWheelTarget` desde `d[84]` y no usa `d[73..74]` como Mod Wheel (son Mod Wheel Amount y Osc A mode); sin eso los presets con target=Vib recibían vibrato a fondo. La LUT de cutoff por auto-oscilación se descartó: con Res=127 la auto-oscilación queda ~0.7–0.9 oct por debajo del corte de paso; `cutoffHz` conserva el polinomio calibrado (paridad VST aisladas 62.9, SysEx 47.2). Nota histórica: la campaña `pro800_lut_campaign_20261223` se capturó antes de corregir `pro800_hw_recipes.py`; algunas recetas LFO enviaron valores >127 en CC de 7 bits y el hardware los enmascaró (&0x7F). Las recetas actuales usan `ccs_u16` para `lfo_freq` y `vib_speed`; los 3 barridos afectados se recapturaron limpios en `pro800_fixups5_20261224` (`probe_fixups5.py`, resume-safe). `analyze_lut_campaign.py` prefiere las tomas de fixups5 sobre las antiguas para `lut_lfo_amt_*` y `lut_vib_amt_*`, y guarda el Mod Delay de fixups5 como `mod_delay_vib5_*`. La sonda fixups9 (`probe_fixups9.py`, 49 tomas, 96 kHz mono, `pro800_fixups9_20261224`) mide el polo del VCF con sierra C1/C2 (Res=0, caída H1..H8 vs Cutoff=127): HW ~53 Hz en u=0 (no ~230 Hz), CC15 cuantizado a 16 niveles (`CC15>>3`) con CC87 interpolando; la corrección del pie u<0.15 se probó y no mejoró la paridad global (total 64.70→64.70; PWM I 72.2→68.8), por lo que `cutoffHz` no se cambió (ver hallazgo 17 de `CURVE_GAP_REPORT.md` y `VST_PARITY_REPORT_before_vcffoot_20261224.csv`).

LFO Shape Sin (calibración 2026-12-25): la forma real del seno HW medida por pitch modulation (fixups5 `lut_lfo_amt_freq_*`) es seno puro (h2/h1≈0.002–0.005, h3/h1≈0.001–0.005) y su amplitud coincide con `lfoFreqCents`; `sin(2πp)` ya era correcta. El mayor brillo del VST en `lfo_shape_sin`/`lfo_rate_fast` era profundidad LFO→VCF insuficiente: `lfoFilterOct` es una LUT monótona PCHIP de 9 knots (fixups5 filter + campaña `lfo_shape_sin`/`lfo_rate_fast`); se descartó `(0.875, 4.25)` por ruido de medida (el pico de corte bruto en `.875` supera al de `.75`), con `u=0.0/0.125/0.25/0.375/0.5/0.625/0.75/0.756/1.0` → `0.0/0.49/1.10/1.77/2.48/3.70/4.33/4.40/4.96` oct (4.33/4.40 en 0.75/0.756; 4.82 en 0.875), implementada en `pro800_laws.py` y `Source/Dsp/Pro008Curves.h`. Paridad completa 99 filas 0 errores: la campaña original no cubría LFO→VCF en u>(0.756,1.0], así que se incorporó a las tomas aisladas `lut_lfo_amt_filter_57343` (fixups5, LFO Amount 14-bit real u=0.875, filtro y resonancia fijos): comp 49.9, ESR 2.04 dB; medias: aisladas 64.14 (45 tomas), SysEx attack 72.58/sustain 69.01/tail 51.16, total 64.20; shape_sin/rate_fast quedan en u=0.756 exacto (58.4/55.1) y los SysEx con switch Filter en u=0.031/0.066. Sonda previa fixups5 filter u=0.875 42.6→49.7 (hallazgo 18 de `CURVE_GAP_REPORT.md`; paridad previa en `VST_PARITY_REPORT_before_lfoPchip_20261225.csv/.md`). Para validar el brillo en tomas con LFO→VCF se usa el centroide espectral por frames activos con igual peso por frame (magnitud, Hann 4096/hop 2048, misma ventana y rango): comparar p05/p50/p95 (o la distribución/trayectoria) entre HW y VST, junto con `bands5Db`/`spectralCorrelation`; `VST_PARITY_REPORT.md` incluye una sección con p05/p50/p95 para las tomas con LFO→VCF. El `spectralCentroidDeltaHz` del CLI no debe ser el criterio principal: es un único centroide del espectro de magnitud promedio de todos los frames en Hz absolutos, dominado por los frames brillantes y sensible al nivel/alineación/cola, y apenas cambia con la profundidad LFO→VCF (en `lut_lfo_shape_sin` el valle por frames mejora 770→657 Hz frente a HW 662 Hz mientras el Δ del CLI empeora 198.5→202.2 Hz; con la profundidad antigua simulada el Δ del CLI cambia solo +0.018 Hz, 246.274→246.292 Hz); úsese solo como control global secundario.

Paridad 2026-12-26 (compuerta de cola + orden VST actual): `vst_parity.py` lee `defaultNormalizedValue` y usa `POS_TO_VST` identidad para los 83 parámetros del VST actual (el orden anterior no coincidía y silenciaba el VST). Compuerta `sysex_tail`: si HW y VST están ambos a ≤10 dB del RMS del piso de silencio medido (`base_silence_floor`), el composite de la cola se neutraliza a 100 y las métricas quedan como diagnóstico (`tail_gated`, `tail_hw_above_floor_db`, `tail_vst_above_floor_db`, `composite_ungated`); 1/18 colas gated (`sysex_preset_013`: HW 0.03 dB, VST −31.54 dB sobre piso; comp 30.4→100.0). Paridad 99 filas 0 errores: `sub_gated` 3/99; medias aisladas 59.48 (45), SysEx attack 64.14/sustain 57.67/tail 59.26, total 59.96; `lut_lfo_amt_filter_57343` comp 53.0 (ESR 2.67 dB); `esr_score` acotado a 0–100 (ESR negativo ya no infla el composite).
