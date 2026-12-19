"""Unit tests for CPCB NAQI math, confidence decay, comparison verdicts, and window finder."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

from air_model import (  # noqa: E402
    StationReading,
    compare_grounds,
    compute_naqi,
    compute_subindex,
    evaluate_ground_confidence,
    find_best_practice_windows,
)


class TestNAQICalculations(unittest.TestCase):
    def test_cpcb_pm25_breakpoints(self):
        self.assertEqual(compute_subindex("pm2_5", 30.0), 50)
        self.assertEqual(compute_subindex("pm2_5", 60.0), 100)
        self.assertEqual(compute_subindex("pm2_5", 90.0), 200)
        self.assertEqual(compute_subindex("pm2_5", 120.0), 300)
        self.assertEqual(compute_subindex("pm2_5", 250.0), 400)
        self.assertEqual(compute_subindex("pm2_5", 380.0), 500)

    def test_prominent_pollutant_and_co_conversion(self):
        res = compute_naqi({"pm2_5": 75.0, "pm10": 180.0, "co": 1500.0})
        # PM2.5 75 -> 150; PM10 180 -> 154; CO 1.5 mg/m3 -> 76
        self.assertEqual(res["prominent_pollutant"], "PM10")
        self.assertEqual(res["naqi"], 154)
        self.assertEqual(res["category"], "Moderate")


class TestConfidenceAndComparison(unittest.TestCase):
    def test_fresh_nearby_vs_distant_stale_station(self):
        now = datetime(2026, 12, 19, 6, 0, tzinfo=timezone.utc)

        # Ground A has a fresh monitor 0.8 km away updated 15 mins ago
        fresh_station = StationReading(
            station_id="st-a",
            name="DU North Campus CAAQMS",
            lat=28.694,
            lon=77.215,
            naqi=164,
            observed_at=now - timedelta(minutes=15),
            source="CPCB",
        )
        assess_a = evaluate_ground_confidence(
            ground_lat=28.6896,
            ground_lon=77.2116,
            stations=[fresh_station],
            model_naqi=170,
            boundary_layer_height_m=220,
            now_utc=now,
        )

        # Ground B has only a 9.5 km distant station from 5 hours ago reporting slightly lower NAQI
        stale_station = StationReading(
            station_id="st-b",
            name="Distant Industrial Monitor",
            lat=28.670,
            lon=77.420,
            naqi=148,
            observed_at=now - timedelta(hours=5),
            source="CPCB",
        )
        assess_b = evaluate_ground_confidence(
            ground_lat=28.5973,
            ground_lon=77.3396,
            stations=[stale_station],
            model_naqi=162,
            boundary_layer_height_m=220,
            now_utc=now,
        )

        self.assertEqual(assess_a["confidence_tier"], "HIGH")
        self.assertEqual(assess_b["confidence_tier"], "LOW")
        self.assertGreater(assess_b["uncertainty"], assess_a["uncertainty"])

        comp = compare_grounds(
            [
                {"ground_id": "ground-a", "name": "Ground A", "assessment": assess_a},
                {"ground_id": "ground-b", "name": "Ground B", "assessment": assess_b},
            ]
        )
        self.assertEqual(comp["recommended_ground_id"], "ground-a")
        self.assertTrue(comp["overlap_warning"])
        self.assertIn("unreliable", comp["verdict"])

    def test_best_practice_window_prefers_midday_dispersion(self):
        # Morning smog inversion (06:00-09:00) vs cleaner afternoon dispersion (13:00-16:00)
        hourly = []
        for h in range(6, 20):
            if 13 <= h <= 15:
                pm25, wind, pblh = 48.0, 14.0, 950.0
            else:
                pm25, wind, pblh = 115.0, 4.0, 180.0
            hourly.append(
                {
                    "time": f"2026-12-19T{h:02d}:00",
                    "pm2_5": pm25,
                    "pm10": pm25 * 1.4,
                    "no2": 30.0,
                    "so2": 10.0,
                    "o3": 35.0,
                    "co": 900.0,
                    "wind_speed_kmh": wind,
                    "wind_direction_deg": 290.0,
                    "boundary_layer_height_m": pblh,
                    "humidity_pct": 62.0,
                    "temperature_c": 18.0,
                }
            )

        result = find_best_practice_windows(hourly, duration_hours=2, activity="cricket_match")
        best = result["best_window"]
        self.assertIsNotNone(best)
        self.assertTrue(best["start_time"].startswith("2026-12-19T13") or best["start_time"].startswith("2026-12-19T14"))
        self.assertTrue(best["meets_activity_target"])


if __name__ == "__main__":
    unittest.main()
