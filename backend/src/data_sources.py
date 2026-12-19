"""Live data adapters for Open-Meteo, Nominatim India, CPCB (data.gov.in), WAQI, and OpenAQ v3.

Uses Python standard library urllib so Lambda packages cleanly with zero
native dependencies on Windows or Linux.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

from air_model import StationReading, compute_naqi, haversine_km, parse_iso_utc

PRESET_GROUNDS: list[dict[str, Any]] = [
    {
        "ground_id": "du-north-polo",
        "name": "DU North Campus Polo Ground",
        "city": "Delhi NCR",
        "sport": "Cricket & Athletics",
        "lat": 28.6896,
        "lon": 77.2116,
    },
    {
        "ground_id": "jln-lodhi",
        "name": "JLN Practice Ground, Lodhi Road",
        "city": "Delhi NCR",
        "sport": "Football & Track",
        "lat": 28.5828,
        "lon": 77.2344,
    },
    {
        "ground_id": "noida-sec21",
        "name": "Noida Stadium, Sector 21A",
        "city": "Delhi NCR",
        "sport": "Cricket & Athletics",
        "lat": 28.5973,
        "lon": 77.3396,
    },
    {
        "ground_id": "dwarka-sec11",
        "name": "Dwarka Sector 11 Sports Complex",
        "city": "Delhi NCR",
        "sport": "Cricket & Tennis",
        "lat": 28.5882,
        "lon": 77.0496,
    },
    {
        "ground_id": "bom-wankhede",
        "name": "Wankhede Stadium, Churchgate",
        "city": "Mumbai",
        "sport": "Cricket",
        "lat": 18.9385,
        "lon": 72.8257,
    },
    {
        "ground_id": "bom-shivaji",
        "name": "Shivaji Park, Dadar",
        "city": "Mumbai",
        "sport": "Cricket & Athletics",
        "lat": 19.0273,
        "lon": 72.8384,
    },
    {
        "ground_id": "bom-iitb",
        "name": "IIT Bombay Gymkhana Ground, Powai",
        "city": "Mumbai",
        "sport": "Cricket & Football",
        "lat": 19.1334,
        "lon": 72.9133,
    },
    {
        "ground_id": "blr-chinnaswamy",
        "name": "M. Chinnaswamy Stadium",
        "city": "Bengaluru",
        "sport": "Cricket",
        "lat": 12.9788,
        "lon": 77.5996,
    },
    {
        "ground_id": "blr-iisc",
        "name": "IISc Gymkhana Ground",
        "city": "Bengaluru",
        "sport": "Cricket & Football",
        "lat": 13.0168,
        "lon": 77.5653,
    },
    {
        "ground_id": "blr-kanteerava",
        "name": "Kanteerava Outdoor Track",
        "city": "Bengaluru",
        "sport": "Track & Athletics",
        "lat": 12.9698,
        "lon": 77.5934,
    },
    {
        "ground_id": "che-chepauk",
        "name": "M.A. Chidambaram Stadium, Chepauk",
        "city": "Chennai",
        "sport": "Cricket",
        "lat": 13.0628,
        "lon": 80.2792,
    },
    {
        "ground_id": "che-iitm",
        "name": "IIT Madras Chemplast Ground",
        "city": "Chennai",
        "sport": "Cricket & Athletics",
        "lat": 12.9896,
        "lon": 80.2337,
    },
    {
        "ground_id": "kol-eden",
        "name": "Eden Gardens, Maidan",
        "city": "Kolkata",
        "sport": "Cricket",
        "lat": 22.5646,
        "lon": 88.3433,
    },
    {
        "ground_id": "kol-saltlake",
        "name": "Salt Lake Stadium Practice Grounds",
        "city": "Kolkata",
        "sport": "Football & Track",
        "lat": 22.5689,
        "lon": 88.4092,
    },
    {
        "ground_id": "hyd-uppal",
        "name": "Rajiv Gandhi Stadium, Uppal",
        "city": "Hyderabad",
        "sport": "Cricket",
        "lat": 17.4065,
        "lon": 78.5505,
    },
    {
        "ground_id": "hyd-gachibowli",
        "name": "Gachibowli Athletic Stadium",
        "city": "Hyderabad",
        "sport": "Track & Football",
        "lat": 17.4468,
        "lon": 78.3468,
    },
    {
        "ground_id": "lko-kd-babu",
        "name": "K.D. Singh Babu Stadium",
        "city": "Lucknow",
        "sport": "Cricket & Hockey",
        "lat": 26.8576,
        "lon": 80.9355,
    },
    {
        "ground_id": "lko-ekana",
        "name": "Ekana Cricket Stadium, Gomti Nagar",
        "city": "Lucknow",
        "sport": "Cricket",
        "lat": 26.8115,
        "lon": 81.0160,
    },
    {
        "ground_id": "chd-pec",
        "name": "PEC Campus Ground, Sector 12",
        "city": "Chandigarh",
        "sport": "Cricket & Football",
        "lat": 30.7673,
        "lon": 76.7869,
    },
    {
        "ground_id": "chd-sec16",
        "name": "Sector 16 Cricket Stadium",
        "city": "Chandigarh",
        "sport": "Cricket",
        "lat": 30.7495,
        "lon": 76.7745,
    },
    {
        "ground_id": "pune-balewadi",
        "name": "Balewadi Sports Complex",
        "city": "Pune",
        "sport": "Athletics & Football",
        "lat": 18.5759,
        "lon": 73.7615,
    },
    {
        "ground_id": "pune-mca",
        "name": "MCA Cricket Stadium, Gahunje",
        "city": "Pune",
        "sport": "Cricket",
        "lat": 18.6744,
        "lon": 73.7064,
    },
    {
        "ground_id": "ahm-motera",
        "name": "Narendra Modi Stadium, Motera",
        "city": "Ahmedabad",
        "sport": "Cricket",
        "lat": 23.0918,
        "lon": 72.5975,
    },
    {
        "ground_id": "jai-sms",
        "name": "Sawai Mansingh Stadium",
        "city": "Jaipur",
        "sport": "Cricket & Athletics",
        "lat": 26.8940,
        "lon": 75.8032,
    },
]


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 8.0) -> Any:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ClearAirWindow/1.0 (https://github.com/clear-air-window)",
            "Accept": "application/json",
            **(headers or {}),
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def fetch_open_meteo_bundle(lat: float, lon: float, forecast_hours: int = 48) -> dict[str, Any]:
    """Fetch merged hourly air quality and meteorological dispersion forecast."""
    aq_params = urllib.parse.urlencode(
        {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "hourly": "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide",
            "current": "pm2_5,pm10,nitrogen_dioxide,sulphur_dioxide,ozone,carbon_monoxide",
            "timezone": "Asia/Kolkata",
            "forecast_days": 3,
        }
    )
    wx_params = urllib.parse.urlencode(
        {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,boundary_layer_height",
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m",
            "timezone": "Asia/Kolkata",
            "forecast_days": 3,
        }
    )

    aq_data = _http_get_json(f"https://air-quality-api.open-meteo.com/v1/air-quality?{aq_params}")
    wx_data = _http_get_json(f"https://api.open-meteo.com/v1/forecast?{wx_params}")

    aq_hourly = aq_data.get("hourly", {})
    wx_hourly = wx_data.get("hourly", {})
    wx_by_time: dict[str, dict[str, Any]] = {}
    wx_times = wx_hourly.get("time", [])
    for idx, t in enumerate(wx_times):
        wx_by_time[t] = {
            "temperature_c": _safe_idx(wx_hourly.get("temperature_2m"), idx),
            "humidity_pct": _safe_idx(wx_hourly.get("relative_humidity_2m"), idx),
            "wind_speed_kmh": _safe_idx(wx_hourly.get("wind_speed_10m"), idx),
            "wind_direction_deg": _safe_idx(wx_hourly.get("wind_direction_10m"), idx),
            "boundary_layer_height_m": _safe_idx(wx_hourly.get("boundary_layer_height"), idx),
        }

    now_ist_hour = _current_ist_hour_prefix(aq_data.get("current", {}).get("time"))
    aq_times = aq_hourly.get("time", [])
    start_idx = 0
    if now_ist_hour:
        for i, t in enumerate(aq_times):
            if t >= now_ist_hour:
                start_idx = i
                break

    merged_hourly: list[dict[str, Any]] = []
    for idx in range(start_idx, min(len(aq_times), start_idx + forecast_hours)):
        t = aq_times[idx]
        wx = wx_by_time.get(t, {})
        merged_hourly.append(
            {
                "time": t,
                "pm2_5": _safe_idx(aq_hourly.get("pm2_5"), idx),
                "pm10": _safe_idx(aq_hourly.get("pm10"), idx),
                "no2": _safe_idx(aq_hourly.get("nitrogen_dioxide"), idx),
                "so2": _safe_idx(aq_hourly.get("sulphur_dioxide"), idx),
                "o3": _safe_idx(aq_hourly.get("ozone"), idx),
                "co": _safe_idx(aq_hourly.get("carbon_monoxide"), idx),
                **wx,
            }
        )

    current_aq = aq_data.get("current", {})
    current_wx = wx_data.get("current", {})
    current_model_naqi = compute_naqi(
        {
            "pm2_5": current_aq.get("pm2_5"),
            "pm10": current_aq.get("pm10"),
            "no2": current_aq.get("nitrogen_dioxide"),
            "so2": current_aq.get("sulphur_dioxide"),
            "o3": current_aq.get("ozone"),
            "co": current_aq.get("carbon_monoxide"),
        }
    )

    first_wx = merged_hourly[0] if merged_hourly else {}
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "current_model_naqi": current_model_naqi["naqi"],
        "current_pollutants": {
            "pm2_5": current_aq.get("pm2_5"),
            "pm10": current_aq.get("pm10"),
            "no2": current_aq.get("nitrogen_dioxide"),
            "so2": current_aq.get("sulphur_dioxide"),
            "o3": current_aq.get("ozone"),
            "co": current_aq.get("carbon_monoxide"),
        },
        "current_weather": {
            "temperature_c": current_wx.get("temperature_2m"),
            "humidity_pct": current_wx.get("relative_humidity_2m"),
            "wind_speed_kmh": current_wx.get("wind_speed_10m"),
            "wind_direction_deg": current_wx.get("wind_direction_10m"),
            "boundary_layer_height_m": first_wx.get("boundary_layer_height_m"),
        },
        "hourly": merged_hourly,
    }


def fetch_waqi_stations(lat: float, lon: float, token: str | None = None, radius_deg: float = 0.25) -> list[StationReading]:
    """Fetch live CPCB/WAQI stations in bounding box around (lat, lon)."""
    tok = token or os.environ.get("WAQI_TOKEN", "").strip()
    if not tok:
        return []

    lat1, lon1 = lat - radius_deg, lon - radius_deg
    lat2, lon2 = lat + radius_deg, lon + radius_deg
    url = f"https://api.waqi.info/v2/map/bounds?latlng={lat1:.4f},{lon1:.4f},{lat2:.4f},{lon2:.4f}&token={urllib.parse.quote(tok)}"
    payload = _http_get_json(url, timeout=6.0)
    if payload.get("status") != "ok":
        return []

    readings: list[StationReading] = []
    for item in payload.get("data", []):
        aqi_raw = item.get("aqi")
        if aqi_raw in (None, "-", ""):
            continue
        try:
            aqi_val = int(float(aqi_raw))
        except (TypeError, ValueError):
            continue

        station_meta = item.get("station") or {}
        obs_str = station_meta.get("time")
        obs_dt = parse_iso_utc(obs_str) or datetime.now(timezone.utc)
        readings.append(
            StationReading(
                station_id=f"waqi-{item.get('uid')}",
                name=station_meta.get("name", f"Station {item.get('uid')}"),
                lat=float(item["lat"]),
                lon=float(item["lon"]),
                naqi=max(0, min(500, aqi_val)),
                observed_at=obs_dt,
                source="WAQI / CPCB Feed",
            )
        )
    return readings


def fetch_openaq_stations(lat: float, lon: float, api_key: str | None = None, radius_m: int = 25000) -> list[StationReading]:
    """Fetch reference ground stations from OpenAQ v3 if OPENAQ_API_KEY is configured."""
    key = api_key or os.environ.get("OPENAQ_API_KEY", "").strip()
    if not key:
        return []

    params = urllib.parse.urlencode(
        {
            "coordinates": f"{lat:.4f},{lon:.4f}",
            "radius": str(min(25000, radius_m)),
            "limit": "12",
        }
    )
    url = f"https://api.openaq.org/v3/locations?{params}"
    payload = _http_get_json(url, headers={"X-API-Key": key}, timeout=6.0)
    results = payload.get("results", [])

    readings: list[StationReading] = []
    for loc in results:
        coords = loc.get("coordinates") or {}
        if coords.get("latitude") is None or coords.get("longitude") is None:
            continue

        loc_id = loc.get("id")
        latest_url = f"https://api.openaq.org/v3/locations/{loc_id}/latest"
        try:
            latest_payload = _http_get_json(latest_url, headers={"X-API-Key": key}, timeout=4.0)
        except Exception:
            continue

        sensor_map = {s["id"]: s.get("parameter", {}).get("name") for s in loc.get("sensors", [])}
        pollutants: dict[str, float] = {}
        newest_dt: datetime | None = None
        for meas in latest_payload.get("results", []):
            param_name = sensor_map.get(meas.get("sensorsId"))
            val = meas.get("value")
            if param_name and val is not None:
                norm_key = "pm2_5" if param_name == "pm25" else param_name
                if norm_key in ("pm2_5", "pm10", "no2", "so2", "o3", "co"):
                    pollutants[norm_key] = float(val)
            dt_str = (meas.get("datetime") or {}).get("utc")
            dt = parse_iso_utc(dt_str)
            if dt and (newest_dt is None or dt > newest_dt):
                newest_dt = dt

        naqi_res = compute_naqi(pollutants)
        if naqi_res["naqi"] is None or newest_dt is None:
            continue

        readings.append(
            StationReading(
                station_id=f"openaq-{loc_id}",
                name=loc.get("name") or f"OpenAQ #{loc_id}",
                lat=float(coords["latitude"]),
                lon=float(coords["longitude"]),
                naqi=naqi_res["naqi"],
                observed_at=newest_dt,
                source="OpenAQ v3 Reference Monitor",
                pm2_5=pollutants.get("pm2_5"),
                pm10=pollutants.get("pm10"),
                prominent_pollutant=naqi_res["prominent_pollutant"],
            )
        )
    return readings


def fetch_datagovin_stations(lat: float, lon: float, api_key: str | None = None, radius_km: float = 30.0) -> list[StationReading]:
    """Fetch official CPCB CAAQMS stations via data.gov.in if DATA_GOV_IN_API_KEY is configured."""
    key = api_key or os.environ.get("DATA_GOV_IN_API_KEY", "").strip()
    if not key:
        return []

    params = urllib.parse.urlencode(
        {
            "api-key": key,
            "format": "json",
            "limit": "1000",
        }
    )
    url = f"https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69?{params}"
    payload = _http_get_json(url, timeout=8.0)

    # Group pollutant rows by station name
    grouped: dict[str, dict[str, Any]] = {}
    for rec in payload.get("records", []):
        try:
            st_lat = float(rec["latitude"])
            st_lon = float(rec["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        if haversine_km(lat, lon, st_lat, st_lon) > radius_km:
            continue

        st_name = rec.get("station") or "CPCB Station"
        entry = grouped.setdefault(
            st_name,
            {
                "lat": st_lat,
                "lon": st_lon,
                "last_update": rec.get("last_update"),
                "pollutants": {},
            },
        )
        pid = str(rec.get("pollutant_id") or "").upper()
        try:
            avg_v = float(rec.get("avg_value"))
        except (TypeError, ValueError):
            continue

        mapping = {"PM2.5": "pm2_5", "PM10": "pm10", "NO2": "no2", "SO2": "so2", "OZONE": "o3", "O3": "o3", "CO": "co"}
        if pid in mapping:
            # data.gov.in CPCB sub-index avg_value is already CPCB sub-index/conc;
            # keep numeric mapping cleanly for CO/particulates.
            entry["pollutants"][mapping[pid]] = avg_v

    readings: list[StationReading] = []
    for st_name, info in grouped.items():
        naqi_res = compute_naqi(info["pollutants"])
        if naqi_res["naqi"] is None:
            continue
        # Parse IST timestamp "DD-MM-YYYY HH:MM:SS"
        obs_dt = datetime.now(timezone.utc)
        raw_ts = info.get("last_update")
        if raw_ts:
            try:
                naive = datetime.strptime(raw_ts, "%d-%m-%Y %H:%M:%S")
                # IST is UTC+05:30
                from datetime import timedelta

                obs_dt = naive.replace(tzinfo=timezone(timedelta(hours=5, minutes=30))).astimezone(timezone.utc)
            except ValueError:
                pass
        readings.append(
            StationReading(
                station_id=f"cpcb-{abs(hash(st_name)) % 1000000}",
                name=st_name,
                lat=info["lat"],
                lon=info["lon"],
                naqi=naqi_res["naqi"],
                observed_at=obs_dt,
                source="CPCB CAAQMS (data.gov.in)",
                pm2_5=info["pollutants"].get("pm2_5"),
                pm10=info["pollutants"].get("pm10"),
                prominent_pollutant=naqi_res["prominent_pollutant"],
            )
        )
    return readings


def search_places(query: str, count: int = 8) -> list[dict[str, Any]]:
    """Search any Indian stadium, ground, locality, campus, or city.

    Uses OpenStreetMap Nominatim (filtered to India) first so venues such as
    'Wankhede Stadium' or 'IIT Madras' resolve accurately, with Open-Meteo
    geocoding as fallback.
    """
    q = query.strip()
    if len(q) < 2:
        return []

    results: list[dict[str, Any]] = []

    # 1. Local quick-match against curated Indian stadiums/grounds
    q_low = q.lower()
    for g in PRESET_GROUNDS:
        hay = f"{g['name']} {g['city']} {g['sport']}".lower()
        if q_low in hay:
            results.append(
                {
                    "name": g["name"],
                    "admin1": g["city"],
                    "country": "India",
                    "category": g["sport"],
                    "lat": g["lat"],
                    "lon": g["lon"],
                }
            )

    # 2. OpenStreetMap Nominatim search across all of India (stadiums, areas, campuses, cities)
    try:
        nom_params = urllib.parse.urlencode(
            {
                "q": q,
                "countrycodes": "in",
                "format": "jsonv2",
                "addressdetails": "1",
                "limit": str(count),
            }
        )
        nom_data = _http_get_json(f"https://nominatim.openstreetmap.org/search?{nom_params}", timeout=6.0)
        for item in nom_data:
            lat = float(item["lat"])
            lon = float(item["lon"])
            addr = item.get("address") or {}
            short_name = item.get("name") or item.get("display_name", "").split(",")[0].strip()
            locality = addr.get("suburb") or addr.get("neighbourhood") or addr.get("city_district")
            city = addr.get("city") or addr.get("town") or addr.get("state_district") or addr.get("state") or ""
            state = addr.get("state") or ""
            area_parts = [p for p in [locality, city, state] if p and p.lower() != short_name.lower()]
            area_label = ", ".join(dict.fromkeys(area_parts)) or "India"

            # Deduplicate near-identical coordinates (e.g., stadium outline vs inner pitch)
            is_dup = any(
                haversine_km(lat, lon, r["lat"], r["lon"]) < 0.45 and r["name"].lower() == short_name.lower()
                for r in results
            )
            if not is_dup:
                results.append(
                    {
                        "name": short_name,
                        "admin1": area_label,
                        "country": "India",
                        "category": str(item.get("type") or item.get("category") or "area").replace("_", " "),
                        "lat": lat,
                        "lon": lon,
                    }
                )
    except Exception:
        pass

    # 3. Open-Meteo Geocoding fallback if needed
    if len(results) < 3:
        try:
            om_params = urllib.parse.urlencode({"name": q, "count": str(count), "language": "en", "format": "json"})
            data = _http_get_json(f"https://geocoding-api.open-meteo.com/v1/search?{om_params}", timeout=5.0)
            for item in data.get("results", []):
                if item.get("country_code") and item.get("country_code") != "IN":
                    continue
                lat = float(item["latitude"])
                lon = float(item["longitude"])
                name = item.get("name") or q
                if not any(haversine_km(lat, lon, r["lat"], r["lon"]) < 1.0 for r in results):
                    results.append(
                        {
                            "name": name,
                            "admin1": item.get("admin1") or "India",
                            "country": item.get("country") or "India",
                            "category": "city",
                            "lat": lat,
                            "lon": lon,
                        }
                    )
        except Exception:
            pass

    return results[:count]


def _safe_idx(arr: list[Any] | None, idx: int) -> Any:
    if not arr or idx >= len(arr):
        return None
    return arr[idx]


def _current_ist_hour_prefix(current_time_str: str | None) -> str | None:
    if not current_time_str or len(current_time_str) < 13:
        return None
    return current_time_str[:13] + ":00"
