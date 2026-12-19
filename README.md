# Clear Air Window

**Winter Smog Confidence & Safe Practice Window Planner for Indian Sports Grounds.**

Built for **Winter Hacks (WeMakeDevs × AWS Builder Center)**.

## Why This Exists
During North Indian winter smog (Dec–Jan), coaches, campus cricket captains, and runners face a daily problem: one ground sits next to an active CPCB monitor updated 15 minutes ago, while an alternate ground across town relies on a sensor 9 km away whose last reading was 4+ hours ago. Comparing raw AQI numbers hides that uncertainty.

**Clear Air Window** solves this directly:
1. **Official Indian CPCB NAQI Engine** — Computes sub-indices across `PM2.5`, `PM10`, `NO2`, `SO2`, `CO`, and `O3` and identifies the prominent pollutant.
2. **Spatial + Temporal Confidence & Uncertainty Model** — Weighs nearby monitoring stations using inverse-distance Gaussian decay, observation-age exponential decay, wind plume alignment, and **Planetary Boundary Layer Height (PBLH)** winter inversion stability. Outputs explicit uncertainty ranges (`164 ± 14`) and flags overlapping uncertainty traps when a "cleaner-looking" ground relies on stale/distant telemetry.
3. **48-Hour Dispersion-Aware Practice Window Finder** — Combines live ground calibration with Open-Meteo hourly air quality and meteorological dispersion (`wind_speed_10m`, `boundary_layer_height`, `relative_humidity_2m`) to pinpoint the safest 1–3 hour daylight window and detect winter fog risk.
4. **Serverless AWS Architecture (Free Tier)** — Defined cleanly in `template.yaml` via **AWS SAM**:
   - **Amazon EventBridge** (`rate(30 minutes)`) invokes `IngestFunction` to cache snapshots and evaluate alert rules.
   - **AWS Lambda (Python 3.13)** runs `ApiFunction` and `IngestFunction`.
   - **Amazon API Gateway (HTTP API)** serves `/health`, `/grounds`, `/search`, `/compare`, `/forecast`, `/alerts`.
   - **Amazon DynamoDB** stores ground snapshots (with 7-day TTL) and alert subscriptions.
   - **Amazon SNS** dispatches email alerts only when both NAQI threshold **and** confidence tier pass (preventing false alarms from stale monitors).
   - **Amazon S3 + CloudFront (OAC)** hosts the React + Leaflet frontend over HTTPS.

## Local Development
### Backend (Python 3.13)
```powershell
python -m unittest discover -s backend/tests -v
python backend/src/local_server.py
```

### Frontend (React + Vite + Leaflet)
```powershell
cd frontend
npm install
npm run dev
```

## Deploy to AWS Free Tier (SAM CLI)
1. Configure AWS credentials (`aws configure` or `~/.aws/credentials`).
2. Run `sam build` and `sam deploy --guided` (or run `./deploy.ps1`).
3. Optional free live station keys:
   - `WaqiToken` (free token from aqicn.org)
   - `OpenAqApiKey` (free key from explore.openaq.org)
   *(Without keys, live Open-Meteo regional CAMS + dispersion telemetry runs out of the box.)*
