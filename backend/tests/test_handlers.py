"""Integration tests for Lambda API & EventBridge/SNS alert handlers."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC_DIR))

import handlers  # noqa: E402
from storage import Repository  # noqa: E402


def _mock_open_meteo_bundle(lat: float, lon: float, forecast_hours: int = 48):
    hourly = []
    for h in range(6, 20):
        hourly.append(
            {
                "time": f"2026-12-19T{h:02d}:00",
                "pm2_5": 52.0 if 13 <= h <= 15 else 98.0,
                "pm10": 80.0 if 13 <= h <= 15 else 145.0,
                "no2": 28.0,
                "so2": 9.0,
                "o3": 42.0,
                "co": 850.0,
                "temperature_c": 19.0,
                "humidity_pct": 58.0,
                "wind_speed_kmh": 11.0,
                "wind_direction_deg": 300.0,
                "boundary_layer_height_m": 650.0,
            }
        )
    return {
        "fetched_at": "2026-12-19T06:00:00+00:00",
        "current_model_naqi": 135,
        "current_pollutants": {"pm2_5": 70.0, "pm10": 110.0},
        "current_weather": {
            "temperature_c": 17.5,
            "humidity_pct": 66.0,
            "wind_speed_kmh": 10.5,
            "wind_direction_deg": 295.0,
            "boundary_layer_height_m": 520.0,
        },
        "hourly": hourly,
    }


class TestHandlers(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.repo = Repository(local_path=Path(self.tmpdir.name) / "store.json")

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_health_and_grounds_routes(self):
        r1 = handlers.api_handler({"rawPath": "/health", "requestContext": {"http": {"method": "GET"}}}, repo=self.repo)
        self.assertEqual(r1["statusCode"], 200)
        self.assertEqual(json.loads(r1["body"])["status"], "ok")

        r2 = handlers.api_handler({"rawPath": "/grounds", "requestContext": {"http": {"method": "GET"}}}, repo=self.repo)
        self.assertEqual(r2["statusCode"], 200)
        self.assertGreaterEqual(len(json.loads(r2["body"])["grounds"]), 6)

    @patch("handlers.fetch_datagovin_stations", return_value=[])
    @patch("handlers.fetch_openaq_stations", return_value=[])
    @patch("handlers.fetch_waqi_stations", return_value=[])
    @patch("handlers.fetch_open_meteo_bundle", side_effect=_mock_open_meteo_bundle)
    def test_compare_and_cache_fallback(self, mock_meteo, _mock_waqi, _mock_openaq, _mock_datagovin):
        event = {
            "rawPath": "/compare",
            "requestContext": {"http": {"method": "POST"}},
            "body": json.dumps(
                {
                    "grounds": [
                        {"ground_id": "g1", "name": "North Ground", "lat": 28.69, "lon": 77.21},
                        {"ground_id": "g2", "name": "East Ground", "lat": 28.59, "lon": 77.34},
                    ],
                    "station_overrides": {
                        "g1": [
                            {
                                "station_id": "s1",
                                "name": "Campus CPCB",
                                "lat": 28.691,
                                "lon": 77.212,
                                "naqi": 140,
                                "observed_at": "2026-12-19T05:50:00+00:00",
                            }
                        ]
                    },
                }
            ),
        }
        resp = handlers.api_handler(event, repo=self.repo)
        self.assertEqual(resp["statusCode"], 200)
        payload = json.loads(resp["body"])
        self.assertEqual(len(payload["grounds"]), 2)
        self.assertIsNotNone(payload["comparison"]["recommended_ground_id"])

    def test_alerts_crud_and_confidence_gating(self):
        create_evt = {
            "rawPath": "/alerts",
            "requestContext": {"http": {"method": "POST"}},
            "body": json.dumps(
                {
                    "email": "captain@college.edu.in",
                    "ground_id": "du-north-polo",
                    "ground_name": "DU North Campus",
                    "lat": 28.6896,
                    "lon": 77.2116,
                    "threshold_naqi": 160,
                    "min_confidence": "HIGH",
                }
            ),
        }
        res = handlers.api_handler(create_evt, repo=self.repo)
        self.assertEqual(res["statusCode"], 201)
        alert_id = json.loads(res["body"])["alert"]["alert_id"]

        # LOW confidence at NAQI 140 must NOT trigger an alert requiring HIGH confidence
        low_conf_eval = {
            "du-north-polo": {
                "name": "DU North Campus",
                "assessment": {"estimated_naqi": 140, "confidence_tier": "LOW"},
                "forecast": {},
            }
        }
        triggered_low = handlers._evaluate_alert_rules(self.repo, low_conf_eval)
        self.assertEqual(len(triggered_low), 0)

        # HIGH confidence at NAQI 140 MUST trigger
        high_conf_eval = {
            "du-north-polo": {
                "name": "DU North Campus",
                "assessment": {"estimated_naqi": 140, "confidence_tier": "HIGH", "uncertainty": 12, "provenance": "CPCB"},
                "forecast": {},
            }
        }
        triggered_high = handlers._evaluate_alert_rules(self.repo, high_conf_eval)
        self.assertEqual(len(triggered_high), 1)
        self.assertEqual(triggered_high[0]["alert_id"], alert_id)

        # Delete alert
        del_evt = {"rawPath": f"/alerts/{alert_id}", "requestContext": {"http": {"method": "DELETE"}}}
        del_res = handlers.api_handler(del_evt, repo=self.repo)
        self.assertTrue(json.loads(del_res["body"])["deleted"])


if __name__ == "__main__":
    unittest.main()
