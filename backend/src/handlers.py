"""AWS Lambda handlers for API Gateway HTTP API, EventBridge, and SNS."""

from __future__ import annotations

import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

from air_model import (
    ACTIVITY_PROFILES,
    StationReading,
    compare_grounds,
    evaluate_ground_confidence,
    find_best_practice_windows,
    parse_iso_utc,
)
from data_sources import (
    PRESET_GROUNDS,
    fetch_datagovin_stations,
    fetch_open_meteo_bundle,
    fetch_openaq_stations,
    fetch_waqi_stations,
    search_places,
)
from storage import Repository

try:
    import boto3
except ImportError:  # pragma: no cover
    boto3 = None


CONFIDENCE_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}
CACHE_FRESH_SECONDS = 600


def _json_response(status_code: int, body: Any) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
        },
        "body": json.dumps(body),
    }


def _parse_body(event: dict[str, Any]) -> dict[str, Any]:
    raw = event.get("body")
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def _station_dicts_to_objects(items: list[dict[str, Any]] | None) -> list[StationReading]:
    readings: list[StationReading] = []
    for item in items or []:
        obs = parse_iso_utc(item.get("observed_at")) or datetime.now(timezone.utc)
        readings.append(
            StationReading(
                station_id=str(item.get("station_id") or uuid.uuid4().hex[:8]),
                name=str(item.get("name") or "Custom Station"),
                lat=float(item["lat"]),
                lon=float(item["lon"]),
                naqi=int(item["naqi"]),
                observed_at=obs,
                source=str(item.get("source") or "Station Override"),
                pm2_5=item.get("pm2_5"),
                pm10=item.get("pm10"),
            )
        )
    return readings


def evaluate_single_ground(
    ground: dict[str, Any],
    repo: Repository,
    activity: str = "cricket_match",
    duration_hours: int = 2,
    force_refresh: bool = False,
    station_overrides: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate a ground using live telemetry + DynamoDB cache fallback."""
    ground_id = ground["ground_id"]
    lat = float(ground["lat"])
    lon = float(ground["lon"])

    bundle: dict[str, Any] | None = None
    stations: list[StationReading] = []
    served_from_cache = False
    upstream_errors: list[str] = []

    # Use DynamoDB snapshot cache if recent and not overridden/forced
    cached = repo.get_latest_snapshot(ground_id)
    if cached and not force_refresh and not station_overrides:
        fetched_dt = parse_iso_utc(cached.get("fetched_at"))
        if fetched_dt:
            age_sec = (datetime.now(timezone.utc) - fetched_dt).total_seconds()
            if age_sec <= CACHE_FRESH_SECONDS and cached.get("bundle"):
                bundle = cached["bundle"]
                stations = _station_dicts_to_objects(cached.get("raw_stations"))
                served_from_cache = True

    if bundle is None:
        try:
            bundle = fetch_open_meteo_bundle(lat, lon, forecast_hours=48)
        except Exception as exc:
            upstream_errors.append(f"Open-Meteo unavailable: {exc}")
            if cached and cached.get("bundle"):
                bundle = cached["bundle"]
                served_from_cache = True

    if station_overrides is not None:
        stations = _station_dicts_to_objects(station_overrides)
    elif not served_from_cache:
        # Fetch live CPCB / OpenAQ / data.gov.in monitors when API tokens are configured
        try:
            stations.extend(fetch_waqi_stations(lat, lon))
        except Exception as exc:
            upstream_errors.append(f"WAQI unavailable: {exc}")
        try:
            stations.extend(fetch_openaq_stations(lat, lon))
        except Exception as exc:
            upstream_errors.append(f"OpenAQ unavailable: {exc}")
        try:
            stations.extend(fetch_datagovin_stations(lat, lon))
        except Exception as exc:
            upstream_errors.append(f"data.gov.in unavailable: {exc}")

        if not stations and cached and cached.get("raw_stations"):
            stations = _station_dicts_to_objects(cached["raw_stations"])

    if bundle is None:
        return {
            **ground,
            "error": "Upstream telemetry unavailable and no cached snapshot exists.",
            "upstream_errors": upstream_errors,
            "assessment": {"estimated_naqi": None, "confidence_tier": "LOW", "nearby_stations": []},
            "forecast": {"best_window": None, "top_windows": [], "hourly": []},
        }

    weather = bundle.get("current_weather", {})
    assessment = evaluate_ground_confidence(
        ground_lat=lat,
        ground_lon=lon,
        stations=stations,
        model_naqi=bundle.get("current_model_naqi"),
        wind_speed_kmh=weather.get("wind_speed_kmh"),
        wind_from_deg=weather.get("wind_direction_deg"),
        boundary_layer_height_m=weather.get("boundary_layer_height_m"),
    )

    station_bias = 0.0
    if assessment["estimated_naqi"] is not None and bundle.get("current_model_naqi") is not None:
        station_bias = float(assessment["estimated_naqi"] - bundle["current_model_naqi"])
        # Clamp calibration bias so extreme noisy sensors don't distort 48h curve
        station_bias = max(-75.0, min(75.0, station_bias))

    forecast = find_best_practice_windows(
        hourly_series=bundle.get("hourly", []),
        duration_hours=duration_hours,
        activity=activity,
        daylight_only=True,
        station_bias_naqi=station_bias,
    )

    if not served_from_cache and station_overrides is None:
        raw_station_dicts = [
            {
                "station_id": s.station_id,
                "name": s.name,
                "lat": s.lat,
                "lon": s.lon,
                "naqi": s.naqi,
                "observed_at": s.observed_at.astimezone(timezone.utc).isoformat(),
                "source": s.source,
                "pm2_5": s.pm2_5,
                "pm10": s.pm10,
            }
            for s in stations
        ]
        repo.save_snapshot(
            ground_id,
            {
                "name": ground.get("name"),
                "lat": lat,
                "lon": lon,
                "fetched_at": bundle.get("fetched_at"),
                "estimated_naqi": assessment.get("estimated_naqi"),
                "confidence_tier": assessment.get("confidence_tier"),
                "bundle": bundle,
                "raw_stations": raw_station_dicts,
            },
        )

    return {
        **ground,
        "fetched_at": bundle.get("fetched_at"),
        "served_from_cache": served_from_cache,
        "storage_backend": repo.backend_mode,
        "current_pollutants": bundle.get("current_pollutants", {}),
        "current_weather": weather,
        "model_naqi": bundle.get("current_model_naqi"),
        "assessment": assessment,
        "forecast": forecast,
        "upstream_errors": upstream_errors,
    }


def _evaluate_alert_rules(repo: Repository, evaluated_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Check alert rules and send SNS notifications when safe windows appear."""
    sns_topic_arn = os.environ.get("SNS_TOPIC_ARN", "").strip()
    sns_client = boto3.client("sns") if (sns_topic_arn and boto3 is not None) else None

    triggered: list[dict[str, Any]] = []
    now = datetime.now(timezone.utc)
    for alert in repo.list_alerts():
        gid = alert.get("ground_id")
        target = evaluated_by_id.get(gid)
        if not target:
            target = evaluate_single_ground(
                {
                    "ground_id": gid,
                    "name": alert.get("ground_name", gid),
                    "lat": alert["lat"],
                    "lon": alert["lon"],
                },
                repo=repo,
            )
            evaluated_by_id[gid] = target

        assessment = target.get("assessment", {})
        est = assessment.get("estimated_naqi")
        tier = assessment.get("confidence_tier", "LOW")
        min_tier = alert.get("min_confidence", "MEDIUM")
        threshold = int(alert.get("threshold_naqi", 150))

        if est is None or est > threshold:
            continue
        if CONFIDENCE_RANK.get(tier, 0) < CONFIDENCE_RANK.get(min_tier, 2):
            continue

        last_sent = parse_iso_utc(alert.get("last_triggered_at"))
        if last_sent and (now - last_sent).total_seconds() < 4 * 3600:
            continue

        message = (
            f"Clear Air Window Alert: {target['name']} is currently at NAQI {est} "
            f"(+/- {assessment.get('uncertainty')}) with {tier} confidence "
            f"(below your threshold of {threshold}).\n"
            f"Provenance: {assessment.get('provenance')}.\n"
            f"Best upcoming window: {_format_window_line(target.get('forecast', {}).get('best_window'))}"
        )

        if sns_client:
            sns_client.publish(
                TopicArn=sns_topic_arn,
                Subject=f"Clear Air Window: {target['name']} at NAQI {est}",
                Message=message,
                MessageAttributes={
                    "alert_id": {"DataType": "String", "StringValue": alert["alert_id"]},
                    "ground_id": {"DataType": "String", "StringValue": gid},
                },
            )

        alert["last_triggered_at"] = now.isoformat()
        repo.save_alert(alert)
        triggered.append({"alert_id": alert["alert_id"], "ground_id": gid, "naqi": est, "tier": tier})

    return triggered


def _format_window_line(win: dict[str, Any] | None) -> str:
    if not win:
        return "No daylight window available yet."
    return f"{win['start_time']} to {win['end_label']} (avg NAQI {win['avg_naqi']}, {win['category']})"


def api_handler(event: dict[str, Any], context: Any = None, repo: Repository | None = None) -> dict[str, Any]:
    """HTTP API Gateway v2 router."""
    repo = repo or Repository()
    req_ctx = event.get("requestContext") or {}
    http_info = req_ctx.get("http") or {}
    method = (http_info.get("method") or event.get("httpMethod") or "GET").upper()
    raw_path = event.get("rawPath") or event.get("path") or "/"
    # Strip API Gateway stage prefix if present
    path = "/" + raw_path.strip("/")
    if path.startswith("/Prod/"):
        path = path[5:]
    query = event.get("queryStringParameters") or {}

    if method == "OPTIONS":
        return _json_response(200, {"ok": True})

    if method == "GET" and path == "/health":
        return _json_response(
            200,
            {
                "status": "ok",
                "service": "clear-air-window",
                "storage_backend": repo.backend_mode,
                "waqi_configured": bool(os.environ.get("WAQI_TOKEN", "").strip()),
                "openaq_configured": bool(os.environ.get("OPENAQ_API_KEY", "").strip()),
                "datagovin_configured": bool(os.environ.get("DATA_GOV_IN_API_KEY", "").strip()),
                "sns_configured": bool(os.environ.get("SNS_TOPIC_ARN", "").strip()),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    if method == "GET" and path == "/grounds":
        return _json_response(
            200,
            {
                "grounds": PRESET_GROUNDS,
                "activities": ACTIVITY_PROFILES,
            },
        )

    if method == "GET" and path == "/search":
        q = query.get("q", "")
        try:
            places = search_places(q)
            return _json_response(200, {"results": places})
        except Exception as exc:
            return _json_response(502, {"error": f"Geocoding lookup failed: {exc}"})

    if method == "POST" and path == "/compare":
        body = _parse_body(event)
        grounds = body.get("grounds") or []
        if not grounds:
            # Default to Delhi NCR cricket grounds for immediate first-load value
            grounds = [g for g in PRESET_GROUNDS if g["city"] == "Delhi NCR"][:3]
        grounds = grounds[:5]
        activity = str(body.get("activity") or "cricket_match")
        duration_hours = int(body.get("duration_hours") or 2)
        force_refresh = bool(body.get("force_refresh", False))
        overrides_by_id = body.get("station_overrides") or {}

        evaluated = []
        for idx, g in enumerate(grounds):
            gid = str(g.get("ground_id") or f"custom-{idx}")
            ground_obj = {
                "ground_id": gid,
                "name": str(g.get("name") or f"Ground {idx + 1}"),
                "city": g.get("city", "Custom"),
                "sport": g.get("sport", "Outdoor Practice"),
                "lat": float(g["lat"]),
                "lon": float(g["lon"]),
            }
            evaluated.append(
                evaluate_single_ground(
                    ground_obj,
                    repo=repo,
                    activity=activity,
                    duration_hours=duration_hours,
                    force_refresh=force_refresh,
                    station_overrides=overrides_by_id.get(gid),
                )
            )

        verdict = compare_grounds(evaluated)
        return _json_response(
            200,
            {
                "grounds": evaluated,
                "comparison": verdict,
                "activity": activity,
                "duration_hours": duration_hours,
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    if method == "GET" and path == "/forecast":
        try:
            lat = float(query["lat"])
            lon = float(query["lon"])
        except (KeyError, ValueError):
            return _json_response(400, {"error": "lat and lon query parameters are required."})
        gid = query.get("ground_id") or f"custom-{lat:.3f}-{lon:.3f}"
        name = query.get("name") or "Selected Ground"
        activity = query.get("activity") or "cricket_match"
        duration = int(query.get("duration_hours") or 2)
        result = evaluate_single_ground(
            {"ground_id": gid, "name": name, "lat": lat, "lon": lon},
            repo=repo,
            activity=activity,
            duration_hours=duration,
            force_refresh=query.get("refresh") == "true",
        )
        return _json_response(200, result)

    if method == "GET" and path == "/alerts":
        return _json_response(200, {"alerts": repo.list_alerts()})

    if method == "POST" and path == "/alerts":
        body = _parse_body(event)
        email = str(body.get("email") or "").strip()
        if "@" not in email or "." not in email:
            return _json_response(400, {"error": "Valid email address is required."})
        try:
            lat = float(body["lat"])
            lon = float(body["lon"])
        except (KeyError, ValueError, TypeError):
            return _json_response(400, {"error": "Valid lat and lon are required."})

        alert_id = uuid.uuid4().hex[:12]
        ground_id = str(body.get("ground_id") or f"custom-{lat:.3f}-{lon:.3f}")
        ground_name = str(body.get("ground_name") or "Watched Ground")
        threshold_naqi = max(50, min(400, int(body.get("threshold_naqi") or 150)))
        min_confidence = str(body.get("min_confidence") or "MEDIUM").upper()
        if min_confidence not in CONFIDENCE_RANK:
            min_confidence = "MEDIUM"

        sns_status = "stored-locally"
        sns_topic_arn = os.environ.get("SNS_TOPIC_ARN", "").strip()
        if sns_topic_arn and boto3 is not None:
            sns_client = boto3.client("sns")
            sub = sns_client.subscribe(
                TopicArn=sns_topic_arn,
                Protocol="email",
                Endpoint=email,
                Attributes={"FilterPolicy": json.dumps({"alert_id": [alert_id]})},
                ReturnSubscriptionArn=True,
            )
            sns_status = sub.get("SubscriptionArn", "pending confirmation")

        record = {
            "alert_id": alert_id,
            "ground_id": ground_id,
            "ground_name": ground_name,
            "lat": lat,
            "lon": lon,
            "email": email,
            "threshold_naqi": threshold_naqi,
            "min_confidence": min_confidence,
            "sns_status": sns_status,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        repo.save_alert(record)
        return _json_response(201, {"alert": record})

    if method == "DELETE" and path.startswith("/alerts/"):
        alert_id = path.split("/alerts/", 1)[1].strip("/")
        if not alert_id:
            return _json_response(400, {"error": "Missing alert_id"})
        deleted = repo.delete_alert(alert_id)
        return _json_response(200, {"deleted": deleted, "alert_id": alert_id})

    if method == "POST" and path == "/ingest":
        summary = ingest_handler({}, context, repo=repo)
        return _json_response(200, summary)

    return _json_response(404, {"error": f"Route not found: {method} {path}"})


def ingest_handler(event: dict[str, Any], context: Any = None, repo: Repository | None = None) -> dict[str, Any]:
    """EventBridge scheduled ingestion handler: caches preset grounds and evaluates alerts."""
    repo = repo or Repository()
    evaluated_by_id: dict[str, dict[str, Any]] = {}
    errors: list[str] = []

    def _fetch_one(ground: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        return ground["ground_id"], evaluate_single_ground(ground, repo=repo, force_refresh=True)

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(_fetch_one, ground) for ground in PRESET_GROUNDS]
        for fut in as_completed(futures):
            try:
                gid, res = fut.result()
                evaluated_by_id[gid] = res
            except Exception as exc:
                errors.append(str(exc))

    triggered_alerts = _evaluate_alert_rules(repo, evaluated_by_id)
    return {
        "refreshed_grounds": len(evaluated_by_id),
        "triggered_alerts": triggered_alerts,
        "errors": errors,
        "ran_at": datetime.now(timezone.utc).isoformat(),
    }
