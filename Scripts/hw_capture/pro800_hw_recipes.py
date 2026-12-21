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
}

# Estado base determinista (Init Saw limpio) enviado antes de cada toma.
INIT_PATCH_CCS = {
    CC["volume"]: 100, CC["mod_wheel"]: 0, CC["sustain"]: 0,
    CC["osc_a_freq"]: 64, CC["osc_a_level"]: 100, CC["osc_a_pw"]: 64,
    CC["osc_b_freq"]: 64, CC["osc_b_level"]: 0, CC["osc_b_pw"]: 64, CC["osc_b_fine"]: 64,
    CC["osc_a_saw"]: 127, CC["osc_a_tri"]: 0, CC["osc_a_rect"]: 0,
    CC["osc_b_saw"]: 127, CC["osc_b_tri"]: 0, CC["osc_b_rect"]: 0,
    CC["osc_a_sync"]: 0, CC["osc_a_freq_mode"]: 0, CC["osc_b_freq_mode"]: 0,
    CC["noise"]: 0, CC["glide"]: 0, CC["glide_mode"]: 0,
    CC["unison"]: 0, CC["unison_detune"]: 0, CC["voice_spread"]: 0,
    CC["cutoff"]: 127, CC["resonance"]: 0, CC["filter_env_amt"]: 64, CC["keytrack"]: 0,
    CC["filter_att"]: 0, CC["filter_dec"]: 0, CC["filter_sus"]: 127, CC["filter_rel"]: 0,
    CC["filter_env_shape"]: 0, CC["filter_env_speed"]: 127,
    CC["amp_att"]: 0, CC["amp_dec"]: 0, CC["amp_sus"]: 127, CC["amp_rel"]: 0,
    CC["amp_env_shape"]: 0, CC["amp_env_speed"]: 127,
    CC["pm_filter_env"]: 64, CC["pm_osc_b"]: 0, CC["pm_dest_freq_a"]: 0, CC["pm_dest_filter"]: 0,
    CC["lfo_freq"]: 64, CC["lfo_amt"]: 0, CC["lfo_shape"]: 1, CC["lfo_range"]: 127, "lfo_dest_zero": 0,
    CC["lfo_dest"]: 0, CC["mod_delay"]: 0, "pb_center": 0,
    CC["vib_speed"]: 64, CC["vib_amt"]: 0, CC["pb_range"]: 24,
    CC["amp_vel"]: 0, CC["filter_vel"]: 0, CC["vca_at"]: 0, CC["vcf_at"]: 0, CC["lfo_at"]: 0,
    CC["mw_amt"]: 0, CC["mw_target"]: 0, CC["arp_mode"]: 0,
}


def clean_init_ccs() -> dict[int, int]:
    return {k: v for k, v in INIT_PATCH_CCS.items() if isinstance(k, int)}


def _note_recipe(rid: str, group: str, ccs: dict[int, int], note: int = 60,
                 vel: int = 100, hold_s: float = 1.5, tail_s: float = 0.4,
                 pre_s: float = 0.1, notes: str = "") -> dict:
    events = [
        {"t": pre_s, "type": "note_on", "note": note, "velocity": vel},
        {"t": pre_s + hold_s, "type": "note_off", "note": note, "velocity": 0},
    ]
    return {
        "id": rid, "group": group, "ccs": ccs, "events": events,
        "duration_s": round(pre_s + hold_s + tail_s, 3), "notes": notes,
    }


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
    for kt_lbl, kt_val in [("off", 0), ("half", 64), ("full", 127)]:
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
                {CC["lfo_range"]: rng, CC["lfo_freq"]: freq, CC["lfo_amt"]: 64, CC["lfo_dest"]: 9, CC["lfo_shape"]: 1},
                hold_s=3.5 if rng == 0 else 1.8, notes=f"LFO Rate {rng_lbl} CC28={freq} -> Freq A",
            ))
    for shp_idx, shp_lbl in [(0, "pulse"), (1, "tri"), (2, "rand"), (3, "sin"), (4, "noise"), (5, "saw")]:
        out.append(_note_recipe(
            f"lfo_shape_{shp_idx}_{shp_lbl}", "lfo",
            {CC["lfo_shape"]: shp_idx, CC["lfo_freq"]: 48, CC["lfo_amt"]: 72, CC["lfo_dest"]: 9},
            hold_s=2.2, notes=f"LFO Shape {shp_lbl} (CC57={shp_idx})",
        ))
    for d_lbl, d_mask in [("freqA", 9), ("freqB", 17), ("filter", 2), ("pwA", 12)]:
        ccs = {CC["lfo_amt"]: 80, CC["lfo_freq"]: 56, CC["lfo_dest"]: d_mask}
        if d_lbl == "freqB":
            ccs.update({CC["osc_a_level"]: 0, CC["osc_b_level"]: 100})
        if d_lbl == "pwA":
            ccs.update({CC["osc_a_saw"]: 0, CC["osc_a_rect"]: 127})
        out.append(_note_recipe(f"lfo_dest_{d_lbl}", "lfo", ccs, hold_s=2.0, notes=f"LFO Dest {d_lbl}"))
    for dly in [0, 48, 96]:
        out.append(_note_recipe(
            f"lfo_mod_delay_{dly:03d}", "lfo",
            {CC["lfo_amt"]: 72, CC["lfo_freq"]: 64, CC["lfo_dest"]: 9, CC["mod_delay"]: dly},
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
    "lfo_rate_slow_064", "lfo_rate_fast_064", "lfo_shape_3_sin", "vib_speed64_amt80",
    "pm_oscb_to_freqA_064", "perf_glide_time_64", "perf_unison_detune_064", "mus_cmaj7_pad",
}


def build_recipes(suite: str = "all") -> list[dict]:
    all_recipes = (
        _build_baseline() + _build_osc() + _build_filter()
        + _build_env() + _build_lfo_and_polymod() + _build_perf_and_musical()
    )
    if suite == "all":
        return all_recipes
    if suite == "quick":
        return [r for r in all_recipes if r["id"] in QUICK_IDS]
    return [r for r in all_recipes if r["group"] == suite]
