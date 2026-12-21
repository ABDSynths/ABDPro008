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
