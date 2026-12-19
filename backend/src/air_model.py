"""Core air quality index, sensor confidence, and practice window engine.

Implements official Indian CPCB National Air Quality Index (NAQI)
sub-index calculations, spatial-temporal confidence weighting for sparse or
stale ground stations, and 48-hour dispersion-aware outdoor window scoring.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

# Official CPCB NAQI breakpoints: (c_low, c_high, i_low, i_high)
NAQI_BREAKPOINTS: dict[str, list[tuple[float, float, int, int]]] = {
    "pm2_5": [
        (0.0, 30.0, 0, 50),
        (30.0, 60.0, 51, 100),
        (60.0, 90.0, 101, 200),
        (90.0, 120.0, 201, 300),
        (120.0, 250.0, 301, 400),
        (250.0, 380.0, 401, 500),
    ],
    "pm10": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 51, 100),
        (100.0, 250.0, 101, 200),
        (250.0, 350.0, 201, 300),
        (350.0, 430.0, 301, 400),
        (430.0, 510.0, 401, 500),
    ],
    "no2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 51, 100),
        (80.0, 180.0, 101, 200),
        (180.0, 280.0, 201, 300),
        (280.0, 400.0, 301, 400),
        (400.0, 520.0, 401, 500),
    ],
    "so2": [
        (0.0, 40.0, 0, 50),
        (40.0, 80.0, 51, 100),
        (80.0, 380.0, 101, 200),
        (380.0, 800.0, 201, 300),
        (800.0, 1600.0, 301, 400),
        (1600.0, 2400.0, 401, 500),
    ],
    "o3": [
        (0.0, 50.0, 0, 50),
        (50.0, 100.0, 51, 100),
        (100.0, 168.0, 101, 200),
        (168.0, 208.0, 201, 300),
        (208.0, 748.0, 301, 400),
        (748.0, 1000.0, 401, 500),
    ],
    # CO breakpoints are in mg/m^3
    "co_mg": [
        (0.0, 1.0, 0, 50),
        (1.0, 2.0, 51, 100),
        (2.0, 10.0, 101, 200),
        (10.0, 17.0, 201, 300),
        (17.0, 34.0, 301, 400),
        (34.0, 50.0, 401, 500),
    ],
}

POLLUTANT_LABELS = {
    "pm2_5": "PM2.5",
    "pm10": "PM10",
    "no2": "NO2",
    "so2": "SO2",
    "o3": "O3",
    "co_mg": "CO",
}

NAQI_CATEGORIES = [
    (50, "Good", "#1F7A52", "Clean air for full-intensity outdoor sessions."),
    (100, "Satisfactory", "#4D8B31", "Acceptable for most players; monitor sensitive athletes."),
    (200, "Moderate", "#C27D14", "Consider shorter high-intensity drills or midday timing."),
    (300, "Poor", "#C84B1E", "Avoid prolonged cardio; move intense training indoors."),
    (400, "Very Poor", "#A82424", "Respiratory risk during exertion; cancel intense outdoor play."),
    (500, "Severe", "#6B112B", "Hazardous winter smog; avoid outdoor exposure."),
]

ACTIVITY_PROFILES = {
    "cricket_match": {
        "label": "Cricket / Football Practice",
        "max_recommended_naqi": 180,
        "default_duration_hours": 2,
        "exertion_weight": 1.0,
    },
    "cardio_track": {
        "label": "Track / Heavy Cardio",
        "max_recommended_naqi": 130,
        "default_duration_hours": 1,
        "exertion_weight": 1.25,
    },
    "casual_walk": {
        "label": "Warmup / Casual Walk",
        "max_recommended_naqi": 220,
        "default_duration_hours": 1,
        "exertion_weight": 0.75,
    },
    "junior_sensitive": {
        "label": "Junior / Sensitive Group",
        "max_recommended_naqi": 110,
        "default_duration_hours": 1,
        "exertion_weight": 1.35,
    },
}


def compute_subindex(pollutant: str, value: float | None) -> int | None:
    """Compute CPCB sub-index for one pollutant concentration."""
    if value is None or math.isnan(value) or value < 0:
        return None
    table = NAQI_BREAKPOINTS.get(pollutant)
    if not table:
        return None
    for c_low, c_high, i_low, i_high in table:
        if value <= c_high:
            if c_high == c_low:
                return i_high
            sub = ((i_high - i_low) / (c_high - c_low)) * (value - c_low) + i_low
            return int(round(max(0, min(500, sub))))
    return 500


def naqi_category(naqi: int) -> tuple[str, str, str]:
    """Return (category_name, hex_color, guidance) for a NAQI score."""
    for upper, name, color, advice in NAQI_CATEGORIES:
        if naqi <= upper:
            return name, color, advice
    return NAQI_CATEGORIES[-1][1:]


def compute_naqi(pollutants: dict[str, float | None]) -> dict[str, Any]:
    """Calculate overall Indian NAQI and prominent pollutant.

    Accepts raw pollutant concentrations in ug/m^3 (with ``co`` in ug/m^3
    automatically converted to mg/m^3 when ``co_mg`` is absent).
    """
    normalized = dict(pollutants)
    if "co_mg" not in normalized and normalized.get("co") is not None:
        normalized["co_mg"] = float(normalized["co"]) / 1000.0

    subindices: dict[str, int] = {}
    for key in NAQI_BREAKPOINTS:
        val = normalized.get(key)
        if val is not None:
            sub = compute_subindex(key, float(val))
            if sub is not None:
                subindices[key] = sub

    if not subindices:
        return {
            "naqi": None,
            "category": "Unavailable",
            "color": "#6B7280",
            "guidance": "Insufficient pollutant telemetry.",
            "prominent_pollutant": None,
            "subindices": {},
        }

    prominent_key = max(subindices, key=lambda k: subindices[k])
    overall = subindices[prominent_key]
    category, color, guidance = naqi_category(overall)
    return {
        "naqi": overall,
        "category": category,
        "color": color,
        "guidance": guidance,
        "prominent_pollutant": POLLUTANT_LABELS.get(prominent_key, prominent_key.upper()),
        "subindices": {POLLUTANT_LABELS.get(k, k): v for k, v in subindices.items()},
    }


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two WGS84 coordinates in kilometers."""
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def initial_bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Bearing in degrees clockwise from north from point 1 to point 2."""
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def parse_iso_utc(value: str | datetime | None) -> datetime | None:
    """Parse an ISO-8601 timestamp string into an aware UTC datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        cleaned = value.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def format_age_label(age_hours: float) -> str:
    """Format observation age in a human-readable telemetry string."""
    if age_hours < 0:
        return "just now"
    minutes = int(round(age_hours * 60.0))
    if minutes < 2:
        return "just now"
    if minutes < 60:
        return f"{minutes}m ago"
    hours = age_hours
    if hours < 24:
        whole_h = int(hours)
        rem_m = int(round((hours - whole_h) * 60))
        return f"{whole_h}h {rem_m}m ago" if rem_m >= 5 else f"{whole_h}h ago"
    days = int(round(hours / 24.0))
    return f"{days}d ago"


@dataclass
class StationReading:
    station_id: str
    name: str
    lat: float
    lon: float
    naqi: int
    observed_at: datetime
    source: str
    pm2_5: float | None = None
    pm10: float | None = None
    prominent_pollutant: str | None = None


def evaluate_ground_confidence(
    ground_lat: float,
    ground_lon: float,
    stations: list[StationReading],
    model_naqi: int | None,
    wind_speed_kmh: float | None = None,
    wind_from_deg: float | None = None,
    boundary_layer_height_m: float | None = None,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    """Blend nearby station observations with spatial/temporal decay and uncertainty.

    Solves the core comparison problem: weighing a fresh nearby monitor against
    a distant or hours-old monitor under winter boundary-layer conditions.
    """
    now = now_utc or datetime.now(timezone.utc)

    # Atmospheric dispersion stability factor: shallow winter boundary layer (<300m)
    # traps local plumes, increasing spatial heterogeneity and staleness error.
    if boundary_layer_height_m is not None and boundary_layer_height_m < 300:
        correlation_km = 4.5
        staleness_tau_h = 2.5
        inversion_active = True
    else:
        correlation_km = 7.0
        staleness_tau_h = 4.0
        inversion_active = False

    weighted_entries: list[dict[str, Any]] = []
    for st in stations:
        dist_km = haversine_km(ground_lat, ground_lon, st.lat, st.lon)
        age_h = max(0.0, (now - st.observed_at.astimezone(timezone.utc)).total_seconds() / 3600.0)

        # Spatial Gaussian decay + temporal exponential decay
        w_dist = math.exp(-((dist_km / correlation_km) ** 2))
        w_time = math.exp(-(age_h / staleness_tau_h))

        # Wind-alignment adjustment: if wind blows from station toward ground,
        # station reading is slightly more representative.
        wind_note = "neutral"
        w_wind = 1.0
        if wind_speed_kmh is not None and wind_from_deg is not None and wind_speed_kmh >= 5.0 and dist_km > 0.3:
            bearing_station_to_ground = initial_bearing_deg(st.lat, st.lon, ground_lat, ground_lon)
            plume_travel_dir = (wind_from_deg + 180.0) % 360.0
            angle_diff = abs(((bearing_station_to_ground - plume_travel_dir + 180.0) % 360.0) - 180.0)
            if angle_diff <= 45.0:
                w_wind = 1.15
                wind_note = "upwind-aligned"
            elif angle_diff >= 135.0:
                w_wind = 0.88
                wind_note = "downwind-offset"

        weight = max(1e-4, w_dist * w_time * w_wind)
        weighted_entries.append(
            {
                "station": st,
                "distance_km": round(dist_km, 2),
                "age_hours": round(age_h, 2),
                "age_label": format_age_label(age_h),
                "w_dist": round(w_dist, 3),
                "w_time": round(w_time, 3),
                "w_wind": round(w_wind, 3),
                "wind_note": wind_note,
                "weight": weight,
            }
        )

    weighted_entries.sort(key=lambda e: e["distance_km"])

    if weighted_entries:
        total_w = sum(e["weight"] for e in weighted_entries)
        station_blend_naqi = sum(e["station"].naqi * e["weight"] for e in weighted_entries) / total_w

        # Anchor top station (nearest * freshest) for confidence scoring
        best_entry = max(weighted_entries, key=lambda e: e["w_dist"] * e["w_time"])
        nearest = weighted_entries[0]

        # Inter-station spread penalty
        if len(weighted_entries) > 1:
            variance = sum(
                e["weight"] * ((e["station"].naqi - station_blend_naqi) ** 2) for e in weighted_entries
            ) / total_w
            spread_std = math.sqrt(variance)
        else:
            spread_std = 14.0

        # Anchor confidence in [0, 1] combining spatial proximity and freshness
        raw_conf = 0.55 * best_entry["w_dist"] + 0.45 * best_entry["w_time"]
        # Mild bonus if multiple close stations agree
        if len(weighted_entries) >= 2 and spread_std < 20.0 and nearest["distance_km"] < 8.0:
            raw_conf = min(0.98, raw_conf + 0.08)
        if inversion_active and best_entry["age_hours"] > 2.0:
            raw_conf *= 0.85
        # Do not rate >=2.5h stale telemetry as HIGH confidence even if next door
        if best_entry["age_hours"] >= 2.5:
            raw_conf = min(raw_conf, 0.70)

        confidence_score = round(max(0.12, min(0.98, raw_conf)), 2)

        # Blend with regional CAMS model when station confidence is low
        if model_naqi is not None:
            station_trust = max(0.25, confidence_score)
            estimated_naqi = int(round(station_trust * station_blend_naqi + (1.0 - station_trust) * model_naqi))
        else:
            estimated_naqi = int(round(station_blend_naqi))

        # Uncertainty half-width (+/- NAQI)
        base_err = 10.0 + (1.0 - confidence_score) * 58.0 + min(28.0, 0.55 * spread_std)
        if inversion_active:
            base_err += 6.0
        uncertainty_plus_minus = int(round(max(8.0, min(95.0, base_err))))

        provenance = best_entry["station"].source
        primary_station = {
            "station_id": nearest["station"].station_id,
            "name": nearest["station"].name,
            "source": nearest["station"].source,
            "naqi": nearest["station"].naqi,
            "distance_km": nearest["distance_km"],
            "age_hours": nearest["age_hours"],
            "age_label": nearest["age_label"],
            "observed_at": nearest["station"].observed_at.astimezone(timezone.utc).isoformat(),
            "pm2_5": nearest["station"].pm2_5,
            "pm10": nearest["station"].pm10,
            "wind_note": nearest["wind_note"],
        }
        station_summaries = [
            {
                "station_id": e["station"].station_id,
                "name": e["station"].name,
                "source": e["station"].source,
                "lat": e["station"].lat,
                "lon": e["station"].lon,
                "naqi": e["station"].naqi,
                "distance_km": e["distance_km"],
                "age_hours": e["age_hours"],
                "age_label": e["age_label"],
                "observed_at": e["station"].observed_at.astimezone(timezone.utc).isoformat(),
                "freshness_weight": e["w_time"],
                "spatial_weight": e["w_dist"],
                "combined_weight": round(e["weight"] / total_w, 3),
                "wind_note": e["wind_note"],
            }
            for e in weighted_entries[:6]
        ]
    else:
        # Pure regional model fallback (Open-Meteo CAMS)
        estimated_naqi = int(model_naqi) if model_naqi is not None else None
        confidence_score = 0.42 if model_naqi is not None else 0.0
        uncertainty_plus_minus = 36 if model_naqi is not None else None
        provenance = "Open-Meteo CAMS Regional Grid"
        primary_station = None
        station_summaries = []

    if confidence_score >= 0.72:
        confidence_tier = "HIGH"
    elif confidence_score >= 0.45:
        confidence_tier = "MEDIUM"
    else:
        confidence_tier = "LOW"

    # Build human explanation for the confidence badge
    reasons: list[str] = []
    if primary_station:
        reasons.append(f"Nearest monitor {primary_station['distance_km']} km away ({primary_station['age_label']})")
        if primary_station["age_hours"] >= 2.5:
            reasons.append("reading is stale—smog may have shifted")
        if primary_station["distance_km"] >= 6.0:
            reasons.append("no local monitor within 6 km")
    else:
        reasons.append("No live ground station token/nearby sensor; using 11 km CAMS regional model")
    if inversion_active:
        reasons.append(f"shallow winter boundary layer ({int(round(boundary_layer_height_m or 0))}m) traps local smoke")

    cat_name, cat_color, cat_advice = naqi_category(estimated_naqi) if estimated_naqi is not None else (
        "Unavailable", "#6B7280", "No telemetry available"
    )

    low_bound = max(0, estimated_naqi - uncertainty_plus_minus) if (estimated_naqi is not None and uncertainty_plus_minus is not None) else None
    high_bound = min(500, estimated_naqi + uncertainty_plus_minus) if (estimated_naqi is not None and uncertainty_plus_minus is not None) else None

    return {
        "estimated_naqi": estimated_naqi,
        "uncertainty": uncertainty_plus_minus,
        "range_low": low_bound,
        "range_high": high_bound,
        "category": cat_name,
        "color": cat_color,
        "advice": cat_advice,
        "confidence_score": confidence_score,
        "confidence_tier": confidence_tier,
        "confidence_reasons": reasons,
        "inversion_active": inversion_active,
        "provenance": provenance,
        "primary_station": primary_station,
        "nearby_stations": station_summaries,
    }


def compare_grounds(evaluated_grounds: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare evaluated grounds fairly, flagging stale/distant overlap traps."""
    valid = [g for g in evaluated_grounds if g.get("assessment", {}).get("estimated_naqi") is not None]
    if not valid:
        return {"recommended_ground_id": None, "verdict": "Insufficient data to compare grounds.", "overlap_warning": False}

    # Lower optimistic bound isn't enough; rank by conservative upper risk + confidence penalty
    def risk_score(g: dict[str, Any]) -> float:
        a = g["assessment"]
        est = a["estimated_naqi"]
        unc = a.get("uncertainty") or 30
        tier_penalty = {"HIGH": 0.0, "MEDIUM": 12.0, "LOW": 28.0}.get(a["confidence_tier"], 20.0)
        return est + 0.35 * unc + tier_penalty

    ranked = sorted(valid, key=risk_score)
    best = ranked[0]
    best_a = best["assessment"]

    # Check if another ground has a lower raw point estimate than our risk-adjusted pick,
    # OR if the top two grounds have overlapping uncertainty intervals.
    overlap_warning = False
    verdict_parts = []

    raw_lowest = min(valid, key=lambda g: g["assessment"]["estimated_naqi"])
    if raw_lowest["ground_id"] != best["ground_id"]:
        raw_a = raw_lowest["assessment"]
        overlap_warning = True
        verdict_parts.append(
            f"{best['name']} is the safer verified pick (NAQI {best_a['estimated_naqi']} ± {best_a['uncertainty']}, "
            f"{best_a['confidence_tier']} confidence). {raw_lowest['name']} posts a lower raw estimate "
            f"({raw_a['estimated_naqi']} ± {raw_a['uncertainty']}), but its {raw_a['confidence_tier'].lower()}-confidence "
            f"telemetry makes it unreliable—its upper risk reaches {raw_a['range_high']}."
        )
    elif len(ranked) > 1:
        second = ranked[1]
        sec_a = second["assessment"]
        if best_a["range_high"] is not None and sec_a["range_low"] is not None and best_a["range_high"] >= sec_a["range_low"]:
            overlap_warning = True
            verdict_parts.append(
                f"{best['name']} leads (NAQI {best_a['estimated_naqi']} ± {best_a['uncertainty']}, "
                f"{best_a['confidence_tier']} confidence), though uncertainty bands overlap with "
                f"{second['name']} ({sec_a['estimated_naqi']} ± {sec_a['uncertainty']})."
            )
        else:
            verdict_parts.append(
                f"{best['name']} is clearly cleaner right now (NAQI {best_a['estimated_naqi']} ± {best_a['uncertainty']}, "
                f"{best_a['confidence_tier']} confidence) compared to {second['name']} "
                f"({sec_a['estimated_naqi']} ± {sec_a['uncertainty']})."
            )
    else:
        verdict_parts.append(
            f"{best['name']} is at NAQI {best_a['estimated_naqi']} ± {best_a['uncertainty']} "
            f"({best_a['confidence_tier']} confidence)."
        )

    return {
        "recommended_ground_id": best["ground_id"],
        "ranked_ground_ids": [g["ground_id"] for g in ranked],
        "overlap_warning": overlap_warning,
        "verdict": " ".join(verdict_parts),
    }


def compute_ventilation_index(wind_speed_kmh: float | None, boundary_layer_height_m: float | None) -> float | None:
    """Compute atmospheric ventilation index (m^2/s) = wind_speed(m/s) * PBLH(m)."""
    if wind_speed_kmh is None or boundary_layer_height_m is None:
        return None
    wind_ms = max(0.0, wind_speed_kmh) / 3.6
    return round(wind_ms * max(0.0, boundary_layer_height_m), 1)


def find_best_practice_windows(
    hourly_series: list[dict[str, Any]],
    duration_hours: int = 2,
    activity: str = "cricket_match",
    daylight_only: bool = True,
    station_bias_naqi: float = 0.0,
) -> dict[str, Any]:
    """Identify the cleanest contiguous practice windows in the next 48 hours.

    Calibrates hourly model NAQI gently toward verified local station offset
    (decaying over lead time) and ranks windows by NAQI + ventilation stability.
    """
    profile = ACTIVITY_PROFILES.get(activity, ACTIVITY_PROFILES["cricket_match"])
    dur = max(1, min(4, int(duration_hours)))

    enriched_hours: list[dict[str, Any]] = []
    for idx, row in enumerate(hourly_series):
        naqi_res = compute_naqi(
            {
                "pm2_5": row.get("pm2_5"),
                "pm10": row.get("pm10"),
                "no2": row.get("no2"),
                "so2": row.get("so2"),
                "o3": row.get("o3"),
                "co": row.get("co"),
            }
        )
        raw_naqi = naqi_res["naqi"]
        if raw_naqi is None:
            continue

        # Blend local station bias with exponential decay over 12 hours
        bias_weight = math.exp(-(idx / 12.0))
        calibrated_naqi = int(round(max(10, min(500, raw_naqi + station_bias_naqi * bias_weight))))
        cat_name, cat_color, _ = naqi_category(calibrated_naqi)

        vent = compute_ventilation_index(row.get("wind_speed_kmh"), row.get("boundary_layer_height_m"))
        time_str = row["time"]
        hour_of_day = int(time_str[11:13]) if len(time_str) >= 13 else 12

        enriched_hours.append(
            {
                "time": time_str,
                "hour_of_day": hour_of_day,
                "naqi": calibrated_naqi,
                "raw_model_naqi": raw_naqi,
                "category": cat_name,
                "color": cat_color,
                "prominent_pollutant": naqi_res["prominent_pollutant"],
                "pm2_5": row.get("pm2_5"),
                "pm10": row.get("pm10"),
                "wind_speed_kmh": row.get("wind_speed_kmh"),
                "wind_direction_deg": row.get("wind_direction_deg"),
                "boundary_layer_height_m": row.get("boundary_layer_height_m"),
                "humidity_pct": row.get("humidity_pct"),
                "temperature_c": row.get("temperature_c"),
                "ventilation_index": vent,
                "fog_risk": (row.get("humidity_pct") or 0) >= 85 and (row.get("wind_speed_kmh") or 99) < 8,
            }
        )

    candidates: list[dict[str, Any]] = []
    for i in range(0, max(0, len(enriched_hours) - dur + 1)):
        chunk = enriched_hours[i : i + dur]
        if daylight_only:
            # Practical outdoor window: 06:00 through 18:00 start hours
            if any(h["hour_of_day"] < 6 or h["hour_of_day"] > 18 for h in chunk):
                continue

        avg_naqi = sum(h["naqi"] for h in chunk) / dur
        peak_naqi = max(h["naqi"] for h in chunk)
        vents = [h["ventilation_index"] for h in chunk if h["ventilation_index"] is not None]
        avg_vent = sum(vents) / len(vents) if vents else 0.0
        fog_hours = sum(1 for h in chunk if h["fog_risk"])

        # Composite score: lower is better
        dispersion_bonus = min(18.0, avg_vent / 180.0)
        fog_penalty = fog_hours * 15.0
        composite_score = round((avg_naqi * 0.7 + peak_naqi * 0.3) * profile["exertion_weight"] - dispersion_bonus + fog_penalty, 1)

        start_t = chunk[0]["time"]
        end_hour = (chunk[-1]["hour_of_day"] + 1) % 24
        end_label = f"{end_hour:02d}:00"
        cat_name, cat_color, _ = naqi_category(int(round(avg_naqi)))

        candidates.append(
            {
                "start_time": start_t,
                "end_label": end_label,
                "duration_hours": dur,
                "avg_naqi": int(round(avg_naqi)),
                "peak_naqi": peak_naqi,
                "category": cat_name,
                "color": cat_color,
                "avg_ventilation_index": round(avg_vent, 1),
                "fog_warning": fog_hours > 0,
                "meets_activity_target": avg_naqi <= profile["max_recommended_naqi"],
                "score": composite_score,
            }
        )

    candidates.sort(key=lambda c: c["score"])
    return {
        "activity": activity,
        "activity_label": profile["label"],
        "max_recommended_naqi": profile["max_recommended_naqi"],
        "best_window": candidates[0] if candidates else None,
        "top_windows": candidates[:4],
        "hourly": enriched_hours,
    }
