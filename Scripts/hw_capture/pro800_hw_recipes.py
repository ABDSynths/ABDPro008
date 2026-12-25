#!/usr/bin/env python3
"""Recetas de captura automatizada para Behringer Pro-800 (fw 1.4.6).

Alineado con ABDPro008/Source/Dsp/Pro008MidiMap.h y
ABDShared/Contracts/behringer_pro800.json.
"""

CC = {
    "mod_wheel": 1, "volume": 7, "sustain": 64, "all_notes_off": 123,
    "osc_a_freq": 8, "osc_a_level": 9, "osc_a_pw": 10,
    "osc_b_freq": 11, "osc_b_level": 12, "osc_b_pw": 13, "osc_b_fine": 14,
    "cutoff": 15, "resonance": 16, "filter_env_amt": 17,
    "filter_rel": 18, "filter_sus": 19, "filter_dec": 20, "filter_att": 21,
    "amp_rel": 22, "amp_sus": 23, "amp_dec": 24, "amp_att": 25,
    "pm_filter_env": 26, "pm_osc_b": 27,
    "lfo_freq": 28, "lfo_amt": 29, "glide": 30,
    "amp_vel": 31, "filter_vel": 32, "mod_delay": 33,
    "vib_speed": 34, "vib_amt": 35, "unison_detune": 36, "noise": 37,
    "vca_at": 39, "vcf_at": 40, "lfo_at": 41, "pb_range": 42,
    "osc_a_saw": 48, "osc_a_tri": 49, "osc_a_rect": 50,
    "osc_b_saw": 51, "osc_b_tri": 52, "osc_b_rect": 53,
    "osc_a_sync": 54, "pm_dest_freq_a": 55, "pm_dest_filter": 56,
    "lfo_shape": 57, "lfo_range": 58, "lfo_dest": 59,
    "keytrack": 60, "filter_env_shape": 61, "filter_env_speed": 62,
    "amp_env_shape": 63, "unison": 65, "mw_amt": 67,
    "osc_a_freq_mode": 68, "osc_b_freq_mode": 69, "mw_target": 70,
    "amp_env_speed": 72, "arp_mode": 73, "voice_spread": 77, "glide_mode": 79,
    "keytrack_ref": 78,
}

# Estado base determinista (Init Saw limpio) enviado antes de cada toma.
INIT_PATCH_CCS = {
    CC["volume"]: 100, CC["mod_wheel"]: 0, CC["sustain"]: 0,
    CC["osc_a_freq"]: 64, CC["osc_a_level"]: 100, CC["osc_a_pw"]: 64,
    CC["osc_b_freq"]: 64, CC["osc_b_level"]: 0, CC["osc_b_pw"]: 64, CC["osc_b_fine"]: 64,
    CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0,
    CC["osc_b_saw"]: 127, CC["osc_b_tri"]: 0, CC["osc_b_rect"]: 0,
    CC["osc_a_sync"]: 0, CC["osc_a_freq_mode"]: 64, CC["osc_b_freq_mode"]: 64,
    CC["noise"]: 0, CC["glide"]: 0, CC["glide_mode"]: 0,
    CC["unison"]: 0, CC["unison_detune"]: 0, CC["voice_spread"]: 0,
    CC["cutoff"]: 127, CC["resonance"]: 0, CC["filter_env_amt"]: 64, CC["keytrack"]: 0,
    CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0,
    CC["filter_env_shape"]: 0, CC["filter_env_speed"]: 127,
    CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127, CC["amp_rel"]: 0,
    CC["amp_env_shape"]: 0, CC["amp_env_speed"]: 127,
    CC["pm_filter_env"]: 64, CC["pm_osc_b"]: 0, CC["pm_dest_freq_a"]: 0, CC["pm_dest_filter"]: 0,
    CC["lfo_freq"]: 64, CC["lfo_amt"]: 0, CC["lfo_shape"]: 22, CC["lfo_range"]: 127,
    74: 0, 75: 0, 76: 0,
    CC["lfo_dest"]: 0, CC["mod_delay"]: 0,
    CC["vib_speed"]: 64, CC["vib_amt"]: 0, CC["pb_range"]: 24,
    CC["amp_vel"]: 0, CC["filter_vel"]: 0, CC["vca_at"]: 0, CC["vcf_at"]: 0, CC["lfo_at"]: 0,
    CC["mw_amt"]: 0, CC["mw_target"]: 0, CC["arp_mode"]: 0,
}


# Stepped / zone-centre values for fw 1.4.6 (PRO-800_SysEx_Reference.md §8, Pro008MidiMap.h).
LFO_SHAPE_CC = {"pulse": 0, "tri": 22, "rand": 44, "sin": 66, "noise": 88, "saw": 110}
LFO_TARGET_OSC_CC = {"ab": 0, "a": 33, "b": 66, "vca": 99}
LFO_DEST_SWITCH_CC = {"freq": 74, "filter": 75, "pw": 76}
KEYTRACK_CC = {"off": 0, "half": 43, "full": 86}
KEYTRACK_REF_CC = {"c1": 0, "c2": 32, "c3": 64, "c4": 96}
OSC_FREQ_MODE_CC = {"free": 0, "semi": 32, "oct": 64}
SWITCH_ON = 64


def clean_init_ccs() -> dict[int, int]:
    return {k: v for k, v in INIT_PATCH_CCS.items() if isinstance(k, int)}


def _note_recipe(rid: str, group: str, ccs: dict, note: int = 60,
                 vel: int = 100, hold_s: float = 1.5, tail_s: float = 0.4,
                 pre_s: float = 0.1, notes: str = "", ccs_u16: dict | None = None) -> dict:
    events = [
        {"t": pre_s, "type": "note_on", "note": note, "velocity": vel},
        {"t": pre_s + hold_s, "type": "note_off", "note": note, "velocity": 0},
    ]
    rec = {
        "id": rid, "group": group, "ccs": ccs, "events": events,
        "duration_s": round(pre_s + hold_s + tail_s, 3), "notes": notes,
    }
    if ccs_u16:
        rec["ccs_u16"] = ccs_u16
    return rec


def _build_baseline() -> list[dict]:
    out = [
        {"id": "base_silence_floor", "group": "baseline",
         "ccs": {CC["osc_a_level"]: 0, CC["osc_b_level"]: 0, CC["noise"]: 0},
         "events": [], "duration_s": 2.0, "notes": "Piso de ruido y DC offset sin notas"},
        _note_recipe("base_init_saw_c3", "baseline", {}, note=60, hold_s=2.0, tail_s=0.4,
                     notes="Referencia Init Saw C3"),
    ]
    # 8 notas consecutivas C3 para capturar dispersión entre las 8 voces físicas.
    ev = []
    t = 0.1
    for i in range(8):
        ev.append({"t": round(t, 3), "type": "note_on", "note": 60, "velocity": 100})
        ev.append({"t": round(t + 0.45, 3), "type": "note_off", "note": 60, "velocity": 0})
        t += 0.6
    out.append({"id": "base_8voices_dispersion", "group": "baseline", "ccs": {},
                "events": ev, "duration_s": round(t + 0.3, 3),
                "notes": "8 disparos C3 para medir tolerancias por voz (pitch/cutoff/res)"})
    return out


def _build_osc() -> list[dict]:
    out = []
    for wname, saw, tri, rect in [("saw", 127, 0, 0), ("tri", 0, 127, 0), ("pulse50", 0, 0, 127)]:
        for nname, note in [("c2", 36), ("c3", 60), ("c5", 84)]:
            out.append(_note_recipe(
                f"osc_a_{wname}_{nname}", "osc",
                {CC["osc_a_saw"]: saw, CC["osc_a_tri"]: tri, CC["osc_a_rect"]: rect},
                note=note, hold_s=1.4, notes=f"Osc A {wname} @ {nname}",
            ))
    for pw in [0, 16, 32, 48, 64, 80, 96, 112, 127]:
        out.append(_note_recipe(
            f"osc_a_pw_{pw:03d}", "osc",
            {CC["osc_a_saw"]: 0, CC["osc_a_rect"]: 127, CC["osc_a_pw"]: pw},
            hold_s=1.2, notes=f"Barrido Pulse Width CC10={pw}",
        ))
    out.append(_note_recipe(
        "osc_a_combo_saw_tri_pulse", "osc",
        {CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 127, CC["osc_a_rect"]: 127},
        hold_s=1.4, notes="Suma simultánea Saw+Tri+Pulse en Osc A",
    ))
    for fine in [0, 32, 64, 96, 127]:
        out.append(_note_recipe(
            f"osc_b_fine_{fine:03d}", "osc",
            {CC["osc_a_level"]: 0, CC["osc_b_level"]: 100, CC["osc_b_fine"]: fine},
            hold_s=1.3, notes=f"Osc B Fine Tune CC14={fine}",
        ))
    for mode_lbl, mode_val in [("free", 0), ("semi", 32), ("oct", 64)]:
        for fval in [16, 48, 80, 112]:
            out.append(_note_recipe(
                f"osc_a_fmode_{mode_lbl}_{fval:03d}", "osc",
                {CC["osc_a_freq_mode"]: mode_val, CC["osc_a_freq"]: fval},
                hold_s=1.0, notes=f"Freq Mode {mode_lbl} Osc A CC8={fval}",
            ))
    for afreq in [64, 72, 84, 96, 112, 127]:
        out.append(_note_recipe(
            f"osc_sync_afreq_{afreq:03d}", "osc",
            {CC["osc_a_sync"]: 127, CC["osc_a_freq"]: afreq, CC["osc_b_level"]: 40},
            hold_s=1.3, notes=f"Hard Sync Osc A={afreq}",
        ))
    for lvl in [10, 32, 64, 96, 127]:
        out.append(_note_recipe(
            f"mix_osc_a_lvl_{lvl:03d}", "osc", {CC["osc_a_level"]: lvl},
            hold_s=1.2, notes=f"Saturación mezclador Osc A={lvl}",
        ))
    out.append(_note_recipe(
        "mix_ab_full_127", "osc", {CC["osc_a_level"]: 127, CC["osc_b_level"]: 127},
        hold_s=1.3, notes="Saturación mezclador Osc A=127 + Osc B=127",
    ))
    for nlvl in [32, 64, 96, 127]:
        out.append(_note_recipe(
            f"noise_only_{nlvl:03d}", "osc", {CC["osc_a_level"]: 0, CC["noise"]: nlvl},
            hold_s=1.5, notes=f"Ruido blanco puro CC37={nlvl}",
        ))
    return out


def _build_filter() -> list[dict]:
    out = []
    for cut in [0, 12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 127]:
        out.append(_note_recipe(
            f"vcf_noise_cut_{cut:03d}", "filter",
            {CC["osc_a_level"]: 0, CC["noise"]: 110, CC["cutoff"]: cut, CC["resonance"]: 0},
            hold_s=1.6, notes=f"Respuesta en frecuencia VCF sobre ruido, Cutoff={cut}",
        ))
    for res in [0, 24, 48, 64, 80, 96, 110, 120, 127]:
        out.append(_note_recipe(
            f"vcf_noise_res_{res:03d}", "filter",
            {CC["osc_a_level"]: 0, CC["noise"]: 100, CC["cutoff"]: 64, CC["resonance"]: res},
            hold_s=1.6, notes=f"Pico resonancia VCF, Cutoff=64 Res={res}",
        ))
    for cut in [32, 48, 64, 80, 96, 112]:
        out.append(_note_recipe(
            f"vcf_selfosc_cut_{cut:03d}", "filter",
            {CC["osc_a_level"]: 0, CC["noise"]: 0, CC["cutoff"]: cut, CC["resonance"]: 127},
            hold_s=1.5, notes=f"Auto-oscilación VCF Res=127 Cutoff={cut}",
        ))
    for kt_lbl, kt_val in [(k, KEYTRACK_CC[k]) for k in ("off", "half", "full")]:
        for nname, note in [("c2", 36), ("c4", 60), ("c5", 84)]:
            out.append(_note_recipe(
                f"vcf_keytrack_{kt_lbl}_{nname}", "filter",
                {CC["osc_a_level"]: 0, CC["cutoff"]: 56, CC["resonance"]: 127, CC["keytrack"]: kt_val},
                note=note, hold_s=1.2, notes=f"Keytrack {kt_lbl} en {nname} (auto-osc)",
            ))
    for lvl in [32, 64, 96, 127]:
        out.append(_note_recipe(
            f"vcf_overdrive_lvl_{lvl:03d}", "filter",
            {CC["osc_a_level"]: lvl, CC["cutoff"]: 64, CC["resonance"]: 80},
            hold_s=1.3, notes=f"Overdrive OTA VCF con Osc A={lvl}, Res=80",
        ))
    return out


def _build_env() -> list[dict]:
    out = []
    for shp_lbl, shp in [("exp", 0), ("lin", 127)]:
        for spd_lbl, spd in [("fast", 127), ("slow", 0)]:
            for att in [16, 48, 80, 110]:
                out.append(_note_recipe(
                    f"env_amp_att_{shp_lbl}_{spd_lbl}_{att:03d}", "env",
                    {CC["amp_env_shape"]: shp, CC["amp_env_speed"]: spd, CC["amp_att"]: att},
                    hold_s=2.8 if spd == 0 else 1.5, tail_s=0.3,
                    notes=f"Amp Attack {shp_lbl}/{spd_lbl} CC25={att}",
                ))
    for dec in [24, 56, 88, 115]:
        out.append(_note_recipe(
            f"env_amp_dec_{dec:03d}", "env",
            {CC["amp_dec"]: dec, CC["amp_sus"]: 20},
            hold_s=2.5, notes=f"Amp Decay CC24={dec} (Sustain=20)",
        ))
    for sus in [0, 32, 64, 96, 127]:
        out.append(_note_recipe(
            f"env_amp_sus_{sus:03d}", "env", {CC["amp_sus"]: sus},
            hold_s=1.4, notes=f"Amp Sustain CC23={sus}",
        ))
    for spd_lbl, spd in [("fast", 127), ("slow", 0)]:
        for rel in [24, 56, 88]:
            out.append(_note_recipe(
                f"env_amp_rel_{spd_lbl}_{rel:03d}", "env",
                {CC["amp_env_speed"]: spd, CC["amp_rel"]: rel},
                hold_s=0.5, tail_s=3.0 if spd == 0 else 1.6,
                notes=f"Amp Release {spd_lbl} CC22={rel}",
            ))
    for amt in [0, 32, 64, 96, 127]:
        out.append(_note_recipe(
            f"env_flt_amt_{amt:03d}", "env",
            {CC["cutoff"]: 48, CC["filter_env_amt"]: amt, CC["filter_dec"]: 56, CC["filter_sus"]: 0},
            hold_s=1.8, notes=f"Filter Env Amount bipolar CC17={amt}",
        ))
    return out


def _build_lfo_and_polymod() -> list[dict]:
    out = []
    for rng_lbl, rng in [("slow", 0), ("fast", 127)]:
        for freq in [0, 32, 64, 96, 127]:
            out.append(_note_recipe(
                f"lfo_rate_{rng_lbl}_{freq:03d}", "lfo",
                {CC["lfo_range"]: rng, CC["lfo_freq"]: freq, CC["lfo_amt"]: 64,
                 LFO_DEST_SWITCH_CC["freq"]: SWITCH_ON, CC["lfo_shape"]: LFO_SHAPE_CC["sin"]},
                hold_s=3.5 if rng == 0 else 1.8, notes=f"LFO Rate {rng_lbl} CC28={freq} -> Freq (CC74=64)",
            ))
    for shp_idx, shp_lbl in [(LFO_SHAPE_CC[k], k) for k in ("pulse", "tri", "rand", "sin", "noise", "saw")]:
        out.append(_note_recipe(
            f"lfo_shape_{shp_lbl}", "lfo",
            {CC["lfo_shape"]: shp_idx, CC["lfo_freq"]: 48, CC["lfo_amt"]: 72,
             CC["lfo_dest"]: LFO_TARGET_OSC_CC["a"], LFO_DEST_SWITCH_CC["freq"]: SWITCH_ON},
            hold_s=2.2, notes=f"LFO Shape {shp_lbl} (CC57={shp_idx})",
        ))
    for d_lbl, ccs_d in [("freqA", {CC["lfo_dest"]: LFO_TARGET_OSC_CC["a"], LFO_DEST_SWITCH_CC["freq"]: SWITCH_ON}),
                         ("freqB", {CC["lfo_dest"]: LFO_TARGET_OSC_CC["b"], LFO_DEST_SWITCH_CC["freq"]: SWITCH_ON}),
                         ("filter", {LFO_DEST_SWITCH_CC["filter"]: SWITCH_ON}),
                         ("pwA", {LFO_DEST_SWITCH_CC["pw"]: SWITCH_ON}),
                         ("vca", {CC["lfo_dest"]: LFO_TARGET_OSC_CC["vca"]})]:
        ccs = {CC["lfo_amt"]: 80, CC["lfo_freq"]: 56, **ccs_d}
        if d_lbl == "freqB":
            ccs.update({CC["osc_a_level"]: 0, CC["osc_b_level"]: 100})
        if d_lbl == "pwA":
            ccs.update({CC["osc_a_saw"]: 0, CC["osc_a_rect"]: 127})
        out.append(_note_recipe(f"lfo_dest_{d_lbl}", "lfo", ccs, hold_s=2.0, notes=f"LFO Dest {d_lbl}"))
    for dly in [0, 48, 96]:
        out.append(_note_recipe(
            f"lfo_mod_delay_{dly:03d}", "lfo",
            {CC["lfo_amt"]: 72, CC["lfo_freq"]: 64, CC["lfo_dest"]: LFO_TARGET_OSC_CC["vca"], CC["mod_delay"]: dly},
            hold_s=3.0, notes=f"Mod Delay CC33={dly}",
        ))
    out.append(_note_recipe(
        "vib_speed64_amt80", "lfo", {CC["vib_speed"]: 64, CC["vib_amt"]: 80},
        hold_s=2.2, notes="Vibrato Speed=64 Amount=80",
    ))
    for pm_fe in [0, 32, 96, 127]:
        out.append(_note_recipe(
            f"pm_fenv_to_freqA_{pm_fe:03d}", "polymod",
            {CC["pm_dest_freq_a"]: 127, CC["pm_filter_env"]: pm_fe, CC["filter_dec"]: 48, CC["filter_sus"]: 0},
            hold_s=1.8, notes=f"Poly-Mod Filter Env -> Freq A (CC26={pm_fe})",
        ))
    for pm_b in [24, 64, 96, 127]:
        out.append(_note_recipe(
            f"pm_oscb_to_freqA_{pm_b:03d}", "polymod",
            {CC["pm_dest_freq_a"]: 127, CC["pm_osc_b"]: pm_b, CC["osc_b_freq"]: 40},
            hold_s=1.5, notes=f"Poly-Mod Osc B -> Freq A FM (CC27={pm_b})",
        ))
    out.append(_note_recipe(
        "pm_oscb_to_filter_96", "polymod",
        {CC["pm_dest_filter"]: 127, CC["pm_osc_b"]: 96, CC["cutoff"]: 64, CC["osc_b_freq"]: 40},
        hold_s=1.5, notes="Poly-Mod Osc B -> Filter (CC27=96)",
    ))
    return out


def _build_perf_and_musical() -> list[dict]:
    out = []
    for gm_lbl, gm in [("time", 0), ("rate", 127)]:
        out.append({
            "id": f"perf_glide_{gm_lbl}_64", "group": "perf",
            "ccs": {CC["glide_mode"]: gm, CC["glide"]: 64},
            "events": [
                {"t": 0.1, "type": "note_on", "note": 48, "velocity": 100},
                {"t": 0.8, "type": "note_on", "note": 72, "velocity": 100},
                {"t": 0.85, "type": "note_off", "note": 48, "velocity": 0},
                {"t": 2.4, "type": "note_off", "note": 72, "velocity": 0},
            ],
            "duration_s": 2.8, "notes": f"Glide legato C2->C4 modo {gm_lbl}",
        })
    for det in [0, 32, 64, 96, 127]:
        out.append(_note_recipe(
            f"perf_unison_detune_{det:03d}", "perf",
            {CC["unison"]: 127, CC["unison_detune"]: det},
            hold_s=1.8, notes=f"Unison Detune CC36={det}",
        ))
    out.append({
        "id": "perf_pitchbend_sweep", "group": "perf", "ccs": {CC["pb_range"]: 127},
        "events": [
            {"t": 0.1, "type": "note_on", "note": 60, "velocity": 100},
            {"t": 0.6, "type": "pitchwheel", "pitch": 8191},
            {"t": 1.1, "type": "pitchwheel", "pitch": -8192},
            {"t": 1.6, "type": "pitchwheel", "pitch": 0},
            {"t": 2.0, "type": "note_off", "note": 60, "velocity": 0},
        ],
        "duration_s": 2.4, "notes": "Pitch Bend máximo ±12 st",
    })
    for vel in [24, 64, 100, 127]:
        out.append(_note_recipe(
            f"perf_vel_amp_flt_{vel:03d}", "perf",
            {CC["amp_vel"]: 96, CC["filter_vel"]: 96, CC["cutoff"]: 48, CC["filter_env_amt"]: 100},
            vel=vel, hold_s=1.2, notes=f"Velocity={vel} a Amp y Filter",
        ))
    # Frases musicales A/B
    out.append({
        "id": "mus_cmaj7_pad", "group": "musical",
        "ccs": {CC["osc_a_saw"]: 127, CC["osc_b_rect"]: 127, CC["osc_b_level"]: 90,
                CC["osc_b_fine"]: 70, CC["cutoff"]: 68, CC["resonance"]: 24,
                CC["amp_att"]: 45, CC["amp_rel"]: 55, CC["voice_spread"]: 127},
        "events": [
            {"t": 0.1, "type": "note_on", "note": 48, "velocity": 95},
            {"t": 0.11, "type": "note_on", "note": 55, "velocity": 95},
            {"t": 0.12, "type": "note_on", "note": 59, "velocity": 95},
            {"t": 0.13, "type": "note_on", "note": 64, "velocity": 95},
            {"t": 2.6, "type": "note_off", "note": 48, "velocity": 0},
            {"t": 2.61, "type": "note_off", "note": 55, "velocity": 0},
            {"t": 2.62, "type": "note_off", "note": 59, "velocity": 0},
            {"t": 2.63, "type": "note_off", "note": 64, "velocity": 0},
        ],
        "duration_s": 4.2, "notes": "Acorde Cmaj7 Pad estéreo para A/B perceptual",
    })
    return out


QUICK_IDS = {
    "base_silence_floor", "base_init_saw_c3", "base_8voices_dispersion",
    "osc_a_saw_c3", "osc_a_tri_c3", "osc_a_pulse50_c3", "osc_a_pw_032", "osc_a_pw_096",
    "osc_sync_afreq_096", "mix_ab_full_127", "noise_only_096",
    "vcf_noise_cut_036", "vcf_noise_cut_060", "vcf_noise_cut_084",
    "vcf_noise_res_064", "vcf_noise_res_096", "vcf_selfosc_cut_064",
    "vcf_keytrack_half_c2", "vcf_keytrack_full_c5", "vcf_overdrive_lvl_127",
    "env_amp_att_exp_fast_048", "env_amp_dec_056", "env_amp_rel_fast_056", "env_flt_amt_096",
    "lfo_rate_slow_064", "lfo_rate_fast_064", "lfo_shape_sin", "vib_speed64_amt80",
    "pm_oscb_to_freqA_064", "perf_glide_time_64", "perf_unison_detune_064", "mus_cmaj7_pad",
}


# ---------------------------------------------------------------------------
# FASE 0 — Sonda empírica de polaridad Env Speed (CC 62 filtro / CC 72 VCA)
# ---------------------------------------------------------------------------
def _build_env_probe() -> list[dict]:
    out = []
    for val, lbl in ((0, "cc000"), (127, "cc127")):
        out.append(_note_recipe(
            f"probe_amp_speed_{lbl}", "probe",
            {CC["amp_env_shape"]: 127, CC["amp_env_speed"]: val, CC["amp_att"]: 80,
             CC["amp_dec"]: 0, CC["amp_sus"]: 127, CC["amp_rel"]: 0},
            hold_s=3.0, tail_s=0.3, notes=f"Sonda polaridad VCA Env Speed CC72={val}, amp_att=80 Lin",
        ))
        out.append(_note_recipe(
            f"probe_flt_speed_{lbl}", "probe",
            {CC["filter_env_shape"]: 127, CC["filter_env_speed"]: val, CC["filter_att"]: 80,
             CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0,
             CC["filter_env_amt"]: 127, CC["cutoff"]: 32, CC["resonance"]: 96},
            hold_s=3.0, tail_s=0.3, notes=f"Sonda polaridad VCF Env Speed CC62={val}, filter_att=80 Lin",
        ))
    return out


# ---------------------------------------------------------------------------
# FASE 1 — Suite LUT completa (matriz exhaustiva del brief)
# ---------------------------------------------------------------------------
def _u16_grid(n: int) -> list[int]:
    return [int(round(i * 65535 / (n - 1))) for i in range(n)]


def _u_grid(n: int) -> list[float]:
    return [i / (n - 1) for i in range(n)]


def _lut_baseline() -> list[dict]:
    return _build_baseline()


def _lut_osc() -> list[dict]:
    out = []
    # Osc A Freq Free: 33 pts CC8/80, CC68=0
    for u16 in _u16_grid(33):
        out.append(_note_recipe(
            f"lut_osc_free_{u16:05d}", "lut_osc",
            {CC["osc_a_freq_mode"]: OSC_FREQ_MODE_CC["free"]}, ccs_u16={CC["osc_a_freq"]: u16},
            hold_s=0.8, tail_s=0.2, notes=f"Osc A Free u16={u16}",
        ))
    # Osc A Freq Semi: 25 pts CC8/80, CC68=32
    for u16 in _u16_grid(25):
        out.append(_note_recipe(
            f"lut_osc_semi_{u16:05d}", "lut_osc",
            {CC["osc_a_freq_mode"]: OSC_FREQ_MODE_CC["semi"]}, ccs_u16={CC["osc_a_freq"]: u16},
            hold_s=0.7, tail_s=0.2, notes=f"Osc A Semi u16={u16}",
        ))
    # Osc A Freq Oct: 7 pts CC8/80, CC68=64
    for u16 in _u16_grid(7):
        out.append(_note_recipe(
            f"lut_osc_oct_{u16:05d}", "lut_osc",
            {CC["osc_a_freq_mode"]: OSC_FREQ_MODE_CC["oct"]}, ccs_u16={CC["osc_a_freq"]: u16},
            hold_s=0.7, tail_s=0.2, notes=f"Osc A Oct u16={u16}",
        ))
    # Osc B Fine: 13 pts CC14/86
    for u16 in _u16_grid(13):
        out.append(_note_recipe(
            f"lut_oscb_fine_{u16:05d}", "lut_osc",
            {CC["osc_a_level"]: 0, CC["osc_b_level"]: 100}, ccs_u16={CC["osc_b_fine"]: u16},
            hold_s=0.8, tail_s=0.2, notes=f"Osc B Fine u16={u16}",
        ))
    # Pulse width A y B: 17 pts cada uno
    for u16 in _u16_grid(17):
        out.append(_note_recipe(
            f"lut_pw_a_{u16:05d}", "lut_osc",
            {CC["osc_a_saw"]: 0, CC["osc_a_rect"]: 127}, ccs_u16={CC["osc_a_pw"]: u16},
            hold_s=0.8, tail_s=0.2, notes=f"Pulse Width A u16={u16}",
        ))
        out.append(_note_recipe(
            f"lut_pw_b_{u16:05d}", "lut_osc",
            {CC["osc_a_level"]: 0, CC["osc_b_level"]: 100, CC["osc_b_saw"]: 0, CC["osc_b_rect"]: 127},
            ccs_u16={CC["osc_b_pw"]: u16}, hold_s=0.8, tail_s=0.2, notes=f"Pulse Width B u16={u16}",
        ))
    # Formas + combos x notas
    for wname, saw, tri, rect in [("saw", 127, 0, 0), ("tri", 0, 127, 0), ("rect", 0, 0, 127)]:
        for nname, note in [("c2", 36), ("c3", 48), ("c4", 60), ("c5", 72), ("c6", 84)]:
            out.append(_note_recipe(
                f"lut_wave_{wname}_{nname}", "lut_osc",
                {CC["osc_a_saw"]: saw, CC["osc_a_tri"]: tri, CC["osc_a_rect"]: rect},
                note=note, hold_s=0.9, tail_s=0.2, notes=f"Forma {wname} @ {nname}",
            ))
    for cname, saw, tri, rect in [("sawtri", 127, 127, 0), ("sawrect", 127, 0, 127),
                                  ("trirect", 0, 127, 127), ("all3", 127, 127, 127)]:
        for nname, note in [("c4", 60), ("c6", 84)]:
            out.append(_note_recipe(
                f"lut_wave_combo_{cname}_{nname}", "lut_osc",
                {CC["osc_a_saw"]: saw, CC["osc_a_tri"]: tri, CC["osc_a_rect"]: rect},
                note=note, hold_s=0.9, tail_s=0.2, notes=f"Combo {cname} @ {nname}",
            ))
    # Hard Sync: 9 ratios (Osc A en Semi sobre Osc B)
    for k in (0, 2, 3, 4, 5, 7, 9, 11, 12):
        val = min(127, int(round(64 + k * 128 / 24)))  # 7-bit CC8: k=12 satura a 127 (evita 128)
        out.append(_note_recipe(
            f"lut_sync_k{k:02d}_v{val:03d}", "lut_osc",
            {CC["osc_a_sync"]: SWITCH_ON, CC["osc_b_level"]: 0,
             CC["osc_a_freq_mode"]: OSC_FREQ_MODE_CC["semi"], CC["osc_a_freq"]: val},
            hold_s=0.9, tail_s=0.2, notes=f"Hard Sync OscA +{k} semitonos sobre OscB (CC8={val})",
        ))
    return out


def _lut_mixer() -> list[dict]:
    out = []
    for u16 in _u16_grid(17):
        out.append(_note_recipe(
            f"lut_mix_a_{u16:05d}", "lut_mix", {}, ccs_u16={CC["osc_a_level"]: u16},
            hold_s=0.9, tail_s=0.2, notes=f"Osc A Level u16={u16}",
        ))
        out.append(_note_recipe(
            f"lut_mix_b_{u16:05d}", "lut_mix",
            {CC["osc_a_level"]: 0, CC["osc_b_saw"]: 127, CC["osc_b_rect"]: 0, CC["osc_b_level"]: 127},
            ccs_u16={CC["osc_b_level"]: u16}, hold_s=0.9, tail_s=0.2, notes=f"Osc B Level u16={u16}",
        ))
        out.append(_note_recipe(
            f"lut_mix_noise_{u16:05d}", "lut_mix", {CC["osc_a_level"]: 0},
            ccs_u16={CC["noise"]: u16}, hold_s=1.0, tail_s=0.2, notes=f"Noise Amount u16={u16}",
        ))
    out.append(_note_recipe(
        "lut_mix_ab_hot", "lut_mix", {}, ccs_u16={CC["osc_a_level"]: 65535, CC["osc_b_level"]: 65535},
        hold_s=1.0, tail_s=0.2, notes="Mezclador A+B al máximo (saturación OTA)",
    ))
    out.append(_note_recipe(
        "lut_mix_abn_hot", "lut_mix", {}, ccs_u16={CC["osc_a_level"]: 65535, CC["osc_b_level"]: 65535, CC["noise"]: 65535},
        hold_s=1.0, tail_s=0.2, notes="Mezclador A+B+Noise al máximo",
    ))
    return out


def _lut_filter() -> list[dict]:
    out = []
    # Cutoff auto-oscilación (Res=max, sin ruido/osc)
    for u16 in _u16_grid(33):
        out.append(_note_recipe(
            f"lut_vcf_selfosc_{u16:05d}", "lut_vcf",
            {CC["osc_a_level"]: 0, CC["noise"]: 0, CC["resonance"]: 127},
            ccs_u16={CC["cutoff"]: u16, CC["resonance"]: 65535},
            hold_s=1.3, tail_s=0.2, notes=f"Auto-oscilación VCF cutoff u16={u16}",
        ))
    # Cutoff sobre ruido (Res=0)
    for u16 in _u16_grid(17):
        out.append(_note_recipe(
            f"lut_vcf_noisecut_{u16:05d}", "lut_vcf",
            {CC["osc_a_level"]: 0},
            ccs_u16={CC["cutoff"]: u16, CC["resonance"]: 0, CC["noise"]: 56760},
            hold_s=1.2, tail_s=0.2, notes=f"VCF cutoff sobre ruido u16={u16}",
        ))
    # Resonancia con ruido y con Saw C3
    for u16 in _u16_grid(17):
        out.append(_note_recipe(
            f"lut_vcf_resnoise_{u16:05d}", "lut_vcf", {CC["osc_a_level"]: 0},
            ccs_u16={CC["cutoff"]: 32768, CC["resonance"]: u16, CC["noise"]: 51600},
            hold_s=1.2, tail_s=0.2, notes=f"Resonancia VCF sobre ruido u16={u16}",
        ))
        out.append(_note_recipe(
            f"lut_vcf_ressaw_{u16:05d}", "lut_vcf", {},
            ccs_u16={CC["cutoff"]: 16384, CC["resonance"]: u16},
            hold_s=1.2, tail_s=0.2, notes=f"Resonancia VCF sobre Saw C3 u16={u16}",
        ))
    # Keytrack Off/Half/Full x C1..C5 (auto-osc)
    for kt_lbl in ("off", "half", "full"):
        for nname, note in [("c1", 24), ("c2", 36), ("c3", 48), ("c4", 60), ("c5", 72)]:
            out.append(_note_recipe(
                f"lut_keytrack_{kt_lbl}_{nname}", "lut_vcf",
                {CC["osc_a_level"]: 0, CC["noise"]: 0, CC["keytrack"]: KEYTRACK_CC[kt_lbl]},
                ccs_u16={CC["cutoff"]: 20480, CC["resonance"]: 65535},
                note=note, hold_s=1.1, tail_s=0.2, notes=f"Keytrack {kt_lbl} en {nname} (auto-osc)",
            ))
    for ref_lbl in ("c1", "c2", "c3", "c4"):
        out.append(_note_recipe(
            f"lut_keytrack_ref_{ref_lbl}", "lut_vcf",
            {CC["osc_a_level"]: 0, CC["noise"]: 0, CC["keytrack"]: KEYTRACK_CC["full"],
             CC["keytrack_ref"]: KEYTRACK_REF_CC[ref_lbl]},
            ccs_u16={CC["cutoff"]: 20480, CC["resonance"]: 65535},
            note=60, hold_s=1.1, tail_s=0.2, notes=f"Keytrack Ref {ref_lbl} en C4 (auto-osc)",
        ))
    # Filter Env Amount bipolar: 13 pts
    for u16 in _u16_grid(13):
        out.append(_note_recipe(
            f"lut_fenv_amt_{u16:05d}", "lut_vcf",
            {CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0},
            ccs_u16={CC["cutoff"]: 24576, CC["filter_env_amt"]: u16, CC["filter_att"]: 0,
                     CC["filter_dec"]: 32768, CC["filter_sus"]: 0, CC["filter_rel"]: 0},
            hold_s=1.4, tail_s=0.4, notes=f"Filter Env Amount u16={u16}, cutoff=24576",
        ))
    # Overdrive OTA: 4 niveles OscA x 4 resonancias
    for lvl in (16384, 32768, 49152, 65535):
        for res in (0, 26214, 45875, 65535):
            out.append(_note_recipe(
                f"lut_overdrive_a{lvl:05d}_r{res:05d}", "lut_vcf", {},
                ccs_u16={CC["osc_a_level"]: lvl, CC["cutoff"]: 32768, CC["resonance"]: res},
                hold_s=1.1, tail_s=0.2, notes=f"Overdrive OTA OscA={lvl} Res={res}",
            ))
    return out


def _speed_max_dur(fn, u_list) -> float:
    return max(max(fn(u, False), fn(u, True)) for u in u_list)


def _lut_env() -> list[dict]:
    from pro800_laws import env_attack_sec, env_decay_sec, env_release_sec
    out = []
    a_grid = _u_grid(15)
    for shp_lbl, shp in (("exp", 0), ("lin", 127)):
        for spd_lbl, spd in (("fast", 0), ("slow", 127)):
            for u16 in _u16_grid(15):
                u = u16 / 65535
                hold = max(0.55, _speed_max_dur(env_attack_sec, [u]) * 1.20 + 0.15)
                out.append(_note_recipe(
                    f"lut_amp_att_{shp_lbl}_{spd_lbl}_{u16:05d}", "lut_env",
                    {CC["amp_env_shape"]: shp, CC["amp_env_speed"]: spd, CC["amp_sus"]: 127,
                     CC["amp_dec"]: 0, CC["amp_rel"]: 0},
                    ccs_u16={CC["amp_att"]: u16}, hold_s=round(hold, 3), tail_s=0.25,
                    pre_s=0.08, notes=f"VCA Attack {shp_lbl}/{spd_lbl} u16={u16}",
                ))
    for shp_lbl, shp in (("exp", 0), ("lin", 127)):
        for spd_lbl, spd in (("fast", 0), ("slow", 127)):
            for u16 in _u16_grid(15):
                u = u16 / 65535
                hold = max(0.55, _speed_max_dur(env_decay_sec, [u]) * 1.20 + 0.15)
                out.append(_note_recipe(
                    f"lut_amp_dec_{shp_lbl}_{spd_lbl}_{u16:05d}", "lut_env",
                    {CC["amp_env_shape"]: shp, CC["amp_env_speed"]: spd, CC["amp_att"]: 0,
                     CC["amp_sus"]: 0, CC["amp_rel"]: 0},
                    ccs_u16={CC["amp_dec"]: u16}, hold_s=round(hold, 3), tail_s=0.2,
                    pre_s=0.08, notes=f"VCA Decay {shp_lbl}/{spd_lbl} u16={u16} (Sus=0)",
                ))
    sus_grid = [0, 0.01, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.16, 0.22, 0.32, 0.46, 0.62, 0.81, 1.0]
    for u in sus_grid:
        u16 = int(round(u * 65535))
        out.append(_note_recipe(
            f"lut_amp_sus_{u16:05d}", "lut_env",
            {CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_rel"]: 0},
            ccs_u16={CC["amp_sus"]: u16}, hold_s=0.9, tail_s=0.2, pre_s=0.08,
            notes=f"VCA Sustain u16={u16}",
        ))
    for shp_lbl, shp in (("exp", 0), ("lin", 127)):
        for spd_lbl, spd in (("fast", 0), ("slow", 127)):
            for u16 in _u16_grid(13):
                u = u16 / 65535
                rel = min(16.0, _speed_max_dur(env_release_sec, [u]) * 1.20 + 0.25)
                out.append(_note_recipe(
                    f"lut_amp_rel_{shp_lbl}_{spd_lbl}_{u16:05d}", "lut_env",
                    {CC["amp_env_shape"]: shp, CC["amp_env_speed"]: spd, CC["amp_att"]: 0,
                     CC["amp_dec"]: 0, CC["amp_sus"]: 127},
                    ccs_u16={CC["amp_rel"]: u16}, hold_s=0.5, tail_s=round(rel, 3), pre_s=0.08,
                    notes=f"VCA Release {shp_lbl}/{spd_lbl} u16={u16}",
                ))
    # VCF A/D/S/R (4 modos) sobre Saw C3 con cutoff bajo y res alta
    fenv_base = {CC["cutoff"]: 18, CC["resonance"]: 100, CC["filter_env_amt"]: 127,
                 CC["osc_a_level"]: 100, CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127, CC["amp_rel"]: 0}
    for shp_lbl, shp in (("exp", 0), ("lin", 127)):
        for spd_lbl, spd in (("fast", 0), ("slow", 127)):
            for u16 in _u16_grid(9):
                u = u16 / 65535
                hold = max(0.6, _speed_max_dur(env_attack_sec, [u]) * 1.20 + 0.15)
                ccs = {**fenv_base, CC["filter_env_shape"]: shp, CC["filter_env_speed"]: spd, CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0}
                out.append(_note_recipe(
                    f"lut_flt_att_{shp_lbl}_{spd_lbl}_{u16:05d}", "lut_env", ccs,
                    ccs_u16={CC["filter_att"]: u16}, hold_s=round(hold, 3), tail_s=0.25, pre_s=0.08,
                    notes=f"VCF Attack {shp_lbl}/{spd_lbl} u16={u16}",
                ))
                hold = max(0.6, _speed_max_dur(env_decay_sec, [u]) * 1.20 + 0.15)
                ccs = {**fenv_base, CC["filter_env_shape"]: shp, CC["filter_env_speed"]: spd, CC["filter_att"]: 0, CC["filter_sus"]: 0, CC["filter_rel"]: 0}
                out.append(_note_recipe(
                    f"lut_flt_dec_{shp_lbl}_{spd_lbl}_{u16:05d}", "lut_env", ccs,
                    ccs_u16={CC["filter_dec"]: u16}, hold_s=round(hold, 3), tail_s=0.2, pre_s=0.08,
                    notes=f"VCF Decay {shp_lbl}/{spd_lbl} u16={u16} (Sus=0)",
                ))
                rel = min(16.0, _speed_max_dur(env_release_sec, [u]) * 1.20 + 0.25)
                ccs = {**fenv_base, CC["filter_env_shape"]: shp, CC["filter_env_speed"]: spd, CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127}
                out.append(_note_recipe(
                    f"lut_flt_rel_{shp_lbl}_{spd_lbl}_{u16:05d}", "lut_env", ccs,
                    ccs_u16={CC["filter_rel"]: u16}, hold_s=0.5, tail_s=round(rel, 3), pre_s=0.08,
                    notes=f"VCF Release {shp_lbl}/{spd_lbl} u16={u16}",
                ))
    for u16 in _u16_grid(9):
        ccs = {**fenv_base, CC["filter_env_shape"]: 0, CC["filter_env_speed"]: 127, CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_rel"]: 0}
        out.append(_note_recipe(
            f"lut_flt_sus_{u16:05d}", "lut_env", ccs, ccs_u16={CC["filter_sus"]: u16},
            hold_s=0.9, tail_s=0.2, pre_s=0.08, notes=f"VCF Sustain u16={u16}",
        ))
    return out


def _lut_lfo() -> list[dict]:
    from pro800_laws import lfo_hz, vib_hz, mod_delay_sec
    out = []
    base = {CC["lfo_amt"]: 96, CC["lfo_shape"]: LFO_SHAPE_CC["sin"], CC["lfo_dest"]: LFO_TARGET_OSC_CC["vca"]}
    for rng_lbl, rng in (("slow", 0), ("fast", 127)):
        fast = rng == 127
        for u16 in _u16_grid(15):
            f = max(0.01, lfo_hz(u16 / 65535, fast))
            dur = max(2.8, min(24.0, 2.2 / f)) + 0.3
            out.append(_note_recipe(
                f"lut_lfo_rate_{rng_lbl}_{u16:05d}", "lut_lfo",
                {**base, CC["lfo_range"]: rng}, ccs_u16={CC["lfo_freq"]: u16},
                hold_s=round(dur - 0.4, 3), tail_s=0.15, pre_s=0.1,
                notes=f"LFO Rate {rng_lbl} u16={u16} (ley: {f:.3f} Hz) -> VCA",
            ))
    for shp_lbl, shp_val in LFO_SHAPE_CC.items():
        out.append(_note_recipe(
            f"lut_lfo_shape_{shp_lbl}", "lut_lfo",
            {**base, CC["lfo_shape"]: shp_val}, ccs_u16={CC["lfo_freq"]: 26214},
            hold_s=2.8, tail_s=0.2, notes=f"LFO Shape {shp_lbl} CC57={shp_val} -> VCA",
        ))
    dests = {
        "freq": {LFO_DEST_SWITCH_CC["freq"]: SWITCH_ON},
        "filter": {LFO_DEST_SWITCH_CC["filter"]: SWITCH_ON},
        "pw": {LFO_DEST_SWITCH_CC["pw"]: SWITCH_ON, CC["osc_a_saw"]: 0, CC["osc_a_rect"]: 127},
    }
    for d_lbl, d_cc in dests.items():
        for u16 in _u16_grid(9):
            ccs = {CC["lfo_shape"]: LFO_SHAPE_CC["sin"], **d_cc}
            if d_lbl == "filter":
                ccs.update({CC["cutoff"]: 48, CC["resonance"]: 96})
            out.append(_note_recipe(
                f"lut_lfo_amt_{d_lbl}_{u16:05d}", "lut_lfo", ccs,
                ccs_u16={CC["lfo_amt"]: u16, CC["lfo_freq"]: 22937}, hold_s=2.4, tail_s=0.15,
                notes=f"LFO Amount {d_lbl} u16={u16}",
            ))
    for u16 in _u16_grid(11):
        d = mod_delay_sec(u16 / 65535)
        dur = min(13.0, d * 1.6 + 2.0)
        out.append(_note_recipe(
            f"lut_mod_delay_{u16:05d}", "lut_lfo",
            {CC["lfo_amt"]: 96, CC["lfo_shape"]: LFO_SHAPE_CC["sin"],
             CC["lfo_dest"]: LFO_TARGET_OSC_CC["vca"]},
            ccs_u16={CC["mod_delay"]: u16, CC["lfo_freq"]: 32768}, hold_s=round(dur - 0.4, 3), tail_s=0.15, pre_s=0.1,
            notes=f"Mod Delay u16={u16} (ley: {d:.3f} s)",
        ))
    vib_base = {CC["mod_wheel"]: 127, CC["mw_target"]: 64, CC["mw_amt"]: 96, CC["vib_amt"]: 96}
    for u16 in _u16_grid(9):
        f = vib_hz(u16 / 65535)
        dur = max(2.4, min(10.0, 3.0 / max(f, 0.2))) + 0.3
        out.append(_note_recipe(
            f"lut_vib_speed_{u16:05d}", "lut_lfo", vib_base, ccs_u16={CC["vib_speed"]: u16},
            hold_s=round(dur - 0.4, 3), tail_s=0.15, pre_s=0.1,
            notes=f"Vibrato Speed u16={u16} (ley: {f:.2f} Hz)",
        ))
    for u16 in _u16_grid(9):
        out.append(_note_recipe(
            f"lut_vib_amt_{u16:05d}", "lut_lfo", {**vib_base},
            ccs_u16={CC["vib_amt"]: u16, CC["vib_speed"]: 32768}, hold_s=2.2, tail_s=0.15, pre_s=0.1,
            notes=f"Vibrato Amount u16={u16}",
        ))
    return out


def _lut_polymod_and_perf() -> list[dict]:
    from pro800_laws import glide_sec
    out = []
    # Poly-Mod FEnv -> Freq A / Filter (9 pts CC26)
    for u16 in _u16_grid(9):
        out.append(_note_recipe(
            f"lut_pm_fenv_freqa_{u16:05d}", "lut_pmod",
            {CC["pm_dest_freq_a"]: SWITCH_ON, CC["filter_att"]: 0, CC["filter_sus"]: 0,
             CC["filter_rel"]: 0, CC["filter_env_shape"]: 127, CC["filter_env_speed"]: 127},
            ccs_u16={CC["pm_filter_env"]: u16, CC["filter_dec"]: 32768},
            hold_s=1.2, tail_s=0.2, notes=f"PolyMod FEnv->FreqA u16={u16}",
        ))
        out.append(_note_recipe(
            f"lut_pm_fenv_vcf_{u16:05d}", "lut_pmod",
            {CC["pm_dest_filter"]: SWITCH_ON, CC["filter_att"]: 0, CC["filter_sus"]: 0,
             CC["filter_rel"]: 0, CC["filter_env_shape"]: 127, CC["filter_env_speed"]: 127,
             CC["cutoff"]: 48, CC["resonance"]: 96},
            ccs_u16={CC["pm_filter_env"]: u16, CC["filter_dec"]: 32768},
            hold_s=1.2, tail_s=0.2, notes=f"PolyMod FEnv->VCF u16={u16}",
        ))
        # Osc B -> Freq A / Filter (9 pts CC27), Osc B muteado (level 0), freq baja
        out.append(_note_recipe(
            f"lut_pm_oscb_freqa_{u16:05d}", "lut_pmod",
            {CC["pm_dest_freq_a"]: SWITCH_ON, CC["osc_b_level"]: 0, CC["osc_b_freq"]: 40},
            ccs_u16={CC["pm_osc_b"]: u16}, hold_s=1.1, tail_s=0.2,
            notes=f"PolyMod OscB->FreqA u16={u16}",
        ))
        out.append(_note_recipe(
            f"lut_pm_oscb_vcf_{u16:05d}", "lut_pmod",
            {CC["pm_dest_filter"]: SWITCH_ON, CC["osc_b_level"]: 0, CC["osc_b_freq"]: 40,
             CC["cutoff"]: 48, CC["resonance"]: 96},
            ccs_u16={CC["pm_osc_b"]: u16}, hold_s=1.2, tail_s=0.2,
            notes=f"PolyMod OscB->VCF u16={u16}",
        ))
    # Glide Time (11 pts) y Rate (9 pts), legato C2 -> C4
    for mode_lbl, mode_val, n_pts in (("time", 0, 11), ("rate", 64, 9)):
        for u16 in _u16_grid(n_pts):
            g = min(10.0, glide_sec(u16 / 65535))
            hold = max(1.2, min(11.0, g * 1.4 + 0.8))
            out.append({
                "id": f"lut_glide_{mode_lbl}_{u16:05d}", "group": "lut_perf",
                "ccs": {CC["glide_mode"]: mode_val}, "ccs_u16": {CC["glide"]: u16},
                "events": [
                    {"t": 0.1, "type": "note_on", "note": 48, "velocity": 100},
                    {"t": 0.7, "type": "note_on", "note": 72, "velocity": 100},
                    {"t": 0.72, "type": "note_off", "note": 48, "velocity": 0},
                    {"t": round(0.7 + hold, 3), "type": "note_off", "note": 72, "velocity": 0},
                ],
                "duration_s": round(0.1 + 0.6 + hold + 0.25, 3),
                "notes": f"Glide {mode_lbl} legato C2->C4 u16={u16} (ley: {g:.3f} s)",
            })
    # Unison Detune 7 pts (CC7=90 para margen de clipping)
    for u16 in _u16_grid(7):
        out.append(_note_recipe(
            f"lut_unison_detune_{u16:05d}", "lut_perf",
            {CC["unison"]: SWITCH_ON, CC["unison_detune"]: 0},
            ccs_u16={CC["unison_detune"]: u16}, hold_s=2.0, tail_s=0.25,
            notes=f"Unison Detune u16={u16} (CC7=90)",
        ) | {"volume": 90})
    # Velocity: 7 niveles x VCA / VCF
    for vel in (16, 32, 50, 70, 90, 110, 127):
        out.append(_note_recipe(
            f"lut_vel_vca_{vel:03d}", "lut_perf",
            {CC["amp_vel"]: 127, CC["filter_vel"]: 0},
            ccs_u16={CC["amp_vel"]: 65535}, vel=vel, hold_s=0.9, tail_s=0.2,
            notes=f"Velocity VCA={vel}",
        ))
        out.append(_note_recipe(
            f"lut_vel_vcf_{vel:03d}", "lut_perf",
            {CC["amp_vel"]: 0, CC["filter_vel"]: 127, CC["cutoff"]: 32, CC["resonance"]: 80,
             CC["filter_env_amt"]: 64},
            ccs_u16={CC["filter_vel"]: 65535}, vel=vel, hold_s=0.9, tail_s=0.2,
            notes=f"Velocity VCF={vel}",
        ))
    return out


# Corpus SysEx: 18 presets de fábrica (PRO-800_Presets_v1-4-4.syx) + frase determinista.
SYSEX_PRESET_IDS = (0, 1, 2, 3, 4, 5, 7, 13, 14, 15, 17, 27, 53, 54, 55, 57, 77, 91)


def _build_sysex_corpus() -> list[dict]:
    out = []
    for prog in SYSEX_PRESET_IDS:
        out.append({
            "id": f"sysex_preset_{prog:03d}", "group": "sysex", "ccs": {}, "ccs_u16": {},
            "pre_events": [{"type": "cc", "cc": 0, "value": 0},
                           {"type": "program_change", "program": prog}],
            "events": [
                {"t": 0.20, "type": "note_on", "note": 60, "velocity": 100},
                {"t": 0.35, "type": "note_off", "note": 60, "velocity": 0},
                {"t": 1.05, "type": "note_on", "note": 60, "velocity": 100},
                {"t": 2.85, "type": "note_off", "note": 60, "velocity": 0},
                {"t": 4.15, "type": "note_on", "note": 60, "velocity": 45},
                {"t": 4.95, "type": "note_off", "note": 60, "velocity": 0},
                {"t": 5.85, "type": "note_on", "note": 48, "velocity": 90},
                {"t": 5.86, "type": "note_on", "note": 55, "velocity": 90},
                {"t": 5.87, "type": "note_on", "note": 59, "velocity": 90},
                {"t": 5.88, "type": "note_on", "note": 64, "velocity": 90},
                {"t": 7.85, "type": "note_off", "note": 48, "velocity": 0},
                {"t": 7.86, "type": "note_off", "note": 55, "velocity": 0},
                {"t": 7.87, "type": "note_off", "note": 59, "velocity": 0},
                {"t": 7.88, "type": "note_off", "note": 64, "velocity": 0},
            ],
            "duration_s": 9.6, "settle_override_s": 0.35,
            "notes": f"Preset fábrica {prog} (banco A) frase determinista",
        })
    return out


def build_recipes(suite: str = "all") -> list[dict]:
    if suite == "probe":
        return _build_env_probe()
    if suite == "lut_full":
        return (_lut_baseline() + _lut_osc() + _lut_mixer() + _lut_filter()
                + _lut_env() + _lut_lfo() + _lut_polymod_and_perf())
    if suite == "sysex":
        return _build_sysex_corpus()
    all_recipes = (
        _build_baseline() + _build_osc() + _build_filter()
        + _build_env() + _build_lfo_and_polymod() + _build_perf_and_musical()
    )
    if suite == "all":
        return all_recipes
    if suite == "quick":
        return [r for r in all_recipes if r["id"] in QUICK_IDS]
    return [r for r in all_recipes if r["group"] == suite]
