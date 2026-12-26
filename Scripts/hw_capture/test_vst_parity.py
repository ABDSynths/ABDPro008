#!/usr/bin/env python3
"""Regresión offline de vst_parity: bands5Db.sub local vs CLI y compuertas."""

from __future__ import annotations

import json
import pathlib
import subprocess
import tempfile
import unittest

import numpy as np
import soundfile as sf

import vst_parity as V


class SubBandAndGatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        self.ref_wav = d / "floor.wav"
        self.cand_wav = d / "cand.wav"
        sr = 96000
        rng = np.random.default_rng(1234)
        floor = 2e-4 * rng.standard_normal(int(1.5 * sr))
        cand = 1e-3 * rng.standard_normal(int(0.9 * sr))
        t = np.arange(len(cand)) / sr
        cand += 0.02 * np.sin(2.0 * np.pi * 60.0 * t) + 0.01 * np.sin(2.0 * np.pi * 440.0 * t)
        sf.write(str(self.ref_wav), floor, sr, subtype="FLOAT")
        sf.write(str(self.cand_wav), cand, sr, subtype="FLOAT")

    def tearDown(self):
        self.tmp.cleanup()

    @unittest.skipUnless(V.CLI.is_file(), "ABDAudioLab_Cli no disponible")
    def test_local_sub_matches_cli(self):
        cmd = [str(V.CLI), "compare", "--ref", str(self.ref_wav), "--cand", str(self.cand_wav),
               "--no-align", "--format", "json", "--fail-on", "none"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        jd = json.loads(r.stdout[r.stdout.find("{"):])
        cli_sub = float(jd["hw"]["spectral"]["bands5Db"]["sub"])
        profile = V.floor_sub_profile(self.ref_wav)
        cand, sr = sf.read(str(self.cand_wav))
        local_sub = V.sub_above_floor(cand, sr, profile)
        self.assertIsNotNone(local_sub)
        self.assertAlmostEqual(local_sub, cli_sub, places=6)

    def test_sub_gate_threshold_does_not_change_outside_rows(self):
        self.assertTrue(V.sub_gate_active(V.SUB_GATE_FLOOR_DB))
        self.assertFalse(V.sub_gate_active(V.SUB_GATE_FLOOR_DB + 0.01))
        self.assertFalse(V.sub_gate_active(None))
        hw = {
            "spectral": {"bands5Db": {"sub": -20.0, "low": 1.0, "mid": 2.0, "high": 0.5, "air": 0.0},
                         "spectralCentroidDeltaHz": 10.0},
            "time": {"rmsDeltaDb": 0.5, "peakDeltaDb": 1.0},
            "alignment": {"correlationPeak": 0.8},
            "esrDb": 1.5,
        }
        base = V.score_from_compare(hw)
        outside = V.score_from_compare(hw, sub_gated=V.sub_gate_active(V.SUB_GATE_FLOOR_DB + 0.01))
        self.assertEqual(outside, base)
        inside = V.score_from_compare(hw, sub_gated=V.sub_gate_active(V.SUB_GATE_FLOOR_DB - 0.01))
        self.assertTrue(inside["sub_gated"])
        self.assertEqual(inside["sub_delta_db"], -20.0)
        self.assertAlmostEqual(inside["bands_mean_abs_db"], 0.7, places=2)
        for key in ("env_score", "level_score", "esr_score", "wave_corr", "rms_delta_db",
                    "peak_delta_db", "esr_db", "centroid_delta_hz", "spectral_correlation"):
            self.assertEqual(inside[key], base[key])

    def test_tail_gate_threshold_does_not_change_outside_rows(self):
        self.assertTrue(V.tail_gate_active(V.TAIL_GATE_FLOOR_DB, V.TAIL_GATE_FLOOR_DB))
        cases = [(V.TAIL_GATE_FLOOR_DB + 0.01, 0.0), (0.0, V.TAIL_GATE_FLOOR_DB + 0.01), (None, 0.0)]
        for hw_rel, vst_rel in cases:
            self.assertFalse(V.tail_gate_active(hw_rel, vst_rel))
            row = {"composite": 55.0}
            self.assertFalse(V.apply_tail_gate(row, hw_rel, vst_rel))
            self.assertEqual(row, {"composite": 55.0})
        row = {"composite": 55.0}
        self.assertTrue(V.apply_tail_gate(row, V.TAIL_GATE_FLOOR_DB, V.TAIL_GATE_FLOOR_DB))
        self.assertEqual(row, {"composite": 100.0, "composite_ungated": 55.0})
        scored = V.score_from_compare({
            "spectral": {"bands5Db": {"sub": 1.0, "low": 1.0, "mid": 1.0, "high": 1.0, "air": 1.0},
                         "spectralCentroidDeltaHz": 0.0},
            "time": {"rmsDeltaDb": 1.0, "peakDeltaDb": 1.0},
            "alignment": {"correlationPeak": 0.5},
            "esrDb": 2.0,
        })
        before = dict(scored)
        self.assertFalse(V.apply_tail_gate(scored, V.TAIL_GATE_FLOOR_DB + 0.01, 0.0))
        self.assertEqual(scored, before)
        self.assertTrue(V.apply_tail_gate(scored, 0.0, V.TAIL_GATE_FLOOR_DB))
        self.assertEqual(scored["composite"], 100.0)
        self.assertEqual(scored["composite_ungated"], before["composite"])
        for key, value in before.items():
            if key not in ("composite", "composite_ungated"):
                self.assertEqual(scored[key], value)


if __name__ == "__main__":
    unittest.main()
