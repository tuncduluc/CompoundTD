"""Wave HP curve + composition table. Targets locked 2026-05-23 (Step 2.5)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import constants as C


class WaveCurveTests(unittest.TestCase):

    def test_run_is_twenty_waves(self):
        self.assertEqual(len(C.WAVES), 20)

    def test_w1_multiplier_is_unity(self):
        self.assertAlmostEqual(C.wave_hp_mult(1), 1.0, places=6)

    def test_early_curve_compounds_at_early_rate(self):
        # W5 Tank HP target per spec: 200 × 2.856 = 571.2
        self.assertAlmostEqual(C.wave_hp_mult(5), C.WAVE_HP_MULT_EARLY ** 4, places=6)
        self.assertAlmostEqual(200 * C.wave_hp_mult(5), 571.2, places=1)

    def test_threshold_multiplier_matches_step_2_curve(self):
        # W10 must match what shipped in Step 2 — late taper kicks in *past* W10.
        # Pure curve math; the 2000 reference is arbitrary (was pre-hotfix Boss HP).
        self.assertAlmostEqual(C.wave_hp_mult(C.LATE_GAME_THRESHOLD),
                               21209.0 / 2000.0, places=4)

    def test_late_curve_compounds_off_the_threshold_anchor(self):
        anchor = C.WAVE_HP_MULT_EARLY ** (C.LATE_GAME_THRESHOLD - 1)
        expected_w20 = anchor * (C.WAVE_HP_MULT_LATE ** (20 - C.LATE_GAME_THRESHOLD))
        self.assertAlmostEqual(C.wave_hp_mult(20), expected_w20, places=6)
        # Total multiplier at W20 lands at ~42.90× (1.30^9 × 1.15^10). 1% slack.
        self.assertAlmostEqual(C.wave_hp_mult(20), 42.90, delta=0.43)

    def test_curve_is_continuous_at_threshold(self):
        # Stepping from W10 to W11 must use the LATE rate, not EARLY.
        ratio = C.wave_hp_mult(C.LATE_GAME_THRESHOLD + 1) / C.wave_hp_mult(C.LATE_GAME_THRESHOLD)
        self.assertAlmostEqual(ratio, C.WAVE_HP_MULT_LATE, places=6)

    def test_boss_cadence_w5_10_13_15_17_19_20(self):
        expected_boss_waves = {5, 10, 13, 15, 17, 19, 20}
        actual = {
            i + 1 for i, wave in enumerate(C.WAVES)
            if any(etype == 'boss' for etype, _, _ in wave)
        }
        self.assertEqual(actual, expected_boss_waves)

    def test_final_wave_spawns_three_bosses(self):
        w20 = C.WAVES[19]
        boss_count = sum(count for etype, count, _ in w20 if etype == 'boss')
        self.assertEqual(boss_count, 3)


if __name__ == '__main__':
    unittest.main()
