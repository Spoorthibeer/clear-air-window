import { useState } from 'react';
import { CloudFog, Sunrise, Wind } from 'lucide-react';

function formatShortHour(isoStr) {
  if (!isoStr || isoStr.length < 16) return '';
  return isoStr.slice(11, 16);
}

function formatDayHour(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  const day = Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString('en-IN', { weekday: 'short' });
  return `${day} ${isoStr.slice(11, 16)}`;
}

export default function ForecastChart({ ground }) {
  const [hoverIdx, setHoverIdx] = useState(null);

  if (!ground || !ground.forecast?.hourly?.length) {
    return null;
  }

  const { hourly, best_window: bestWindow, top_windows: topWindows, activity_label: activityLabel, max_recommended_naqi: targetNaqi } =
    ground.forecast;

  const width = 920;
  const height = 240;
  const padL = 44;
  const padR = 76;
  const padT = 22;
  const padB = 34;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const maxNaqi = Math.max(300, targetNaqi + 40, ...hourly.map((h) => h.naqi || 0));
  const maxPblh = Math.max(1000, ...hourly.map((h) => h.boundary_layer_height_m || 0));
  const barStep = plotW / hourly.length;
  const barW = Math.max(4, barStep - 3);

  const yForNaqi = (val) => padT + plotH - (Math.min(maxNaqi, val) / maxNaqi) * plotH;
  const yForPblh = (val) => padT + plotH - (Math.min(maxPblh, val) / maxPblh) * plotH;

  // Locate best window span indices
  let bestStartIdx = -1;
  let bestEndIdx = -1;
  if (bestWindow) {
    bestStartIdx = hourly.findIndex((h) => h.time === bestWindow.start_time);
    if (bestStartIdx >= 0) {
      bestEndIdx = Math.min(hourly.length - 1, bestStartIdx + bestWindow.duration_hours - 1);
    }
  }

  const pblhPoints = hourly
    .map((h, i) => {
      if (h.boundary_layer_height_m == null) return null;
      const x = padL + i * barStep + barW / 2;
      const y = yForPblh(h.boundary_layer_height_m);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .filter(Boolean)
    .join(' ');

  const activeHour = hoverIdx != null ? hourly[hoverIdx] : hourly[bestStartIdx >= 0 ? bestStartIdx : 0];

  return (
    <div className="panel forecast-section">
      <div className="panel-header">
        <div>
          <h3>48-Hour Smog &amp; Dispersion Timeline — {ground.name}</h3>
          <div className="panel-subtitle">
            Activity profile: {activityLabel} (recommended NAQI &le; {targetNaqi}) · Blue band marks optimal window
          </div>
        </div>
        {activeHour && (
          <div className="mono" style={{ fontSize: '0.78rem', color: 'var(--ink-secondary)', textAlign: 'right' }}>
            <strong>{formatDayHour(activeHour.time)}</strong> · NAQI {activeHour.naqi} ({activeHour.category}) · Wind{' '}
            {Math.round(activeHour.wind_speed_kmh || 0)} km/h · Mixing {Math.round(activeHour.boundary_layer_height_m || 0)}m
          </div>
        )}
      </div>

      <div className="chart-wrap">
        <svg viewBox={`0 0 ${width} ${height}`} className="chart-svg" role="img" aria-label="48 hour NAQI and dispersion forecast">
          {/* Horizontal gridlines */}
          {[0, 100, 200, 300, 400]
            .filter((v) => v <= maxNaqi)
            .map((val) => {
              const y = yForNaqi(val);
              return (
                <g key={val}>
                  <line x1={padL} x2={width - padR} y1={y} y2={y} stroke="#E5E2D9" strokeWidth="1" />
                  <text x={padL - 8} y={y + 4} textAnchor="end" fontSize="10" fill="#707784" fontFamily="Lato, sans-serif">
                    {val}
                  </text>
                </g>
              );
            })}

          {/* Best practice window highlight band */}
          {bestStartIdx >= 0 && (
            <g>
              <rect
                x={padL + bestStartIdx * barStep - 2}
                y={padT}
                width={(bestEndIdx - bestStartIdx + 1) * barStep + 2}
                height={plotH}
                rx="4"
                fill="rgba(29, 99, 184, 0.12)"
                stroke="#1D63B8"
                strokeWidth="1"
                strokeDasharray="3 3"
              />
              <text
                x={padL + bestStartIdx * barStep + 4}
                y={padT + 12}
                fontSize="10"
                fontWeight="700"
                fill="#1D63B8"
                fontFamily="Lato, sans-serif"
              >
                BEST WINDOW
              </text>
            </g>
          )}

          {/* Target threshold dashed line */}
          <line
            x1={padL}
            x2={width - padR}
            y1={yForNaqi(targetNaqi)}
            y2={yForNaqi(targetNaqi)}
            stroke="#1D63B8"
            strokeWidth="1.5"
            strokeDasharray="5 4"
          />
          <text
            x={width - padR + 4}
            y={yForNaqi(targetNaqi) + 3}
            fontSize="10"
            fontWeight="600"
            fill="#1D63B8"
            fontFamily="Lato, sans-serif"
          >
            Target {targetNaqi}
          </text>

          {/* Hourly NAQI bars */}
          {hourly.map((h, i) => {
            const x = padL + i * barStep;
            const y = yForNaqi(h.naqi);
            const hBar = Math.max(2, padT + plotH - y);
            const isHovered = hoverIdx === i;
            return (
              <g key={h.time}>
                <rect
                  x={x}
                  y={y}
                  width={barW}
                  height={hBar}
                  rx="2"
                  fill={h.color}
                  opacity={isHovered ? 1 : 0.82}
                  stroke={isHovered ? '#171A1F' : 'none'}
                  strokeWidth="1.5"
                />
                {/* Invisible wider hit zone for smooth hover */}
                <rect
                  x={x}
                  y={padT}
                  width={barStep}
                  height={plotH}
                  fill="transparent"
                  onMouseEnter={() => setHoverIdx(i)}
                  onMouseLeave={() => setHoverIdx(null)}
                />
                {(i === 0 || h.hour_of_day === 6 || h.hour_of_day === 13 || h.hour_of_day === 20) && i % 2 === 0 && (
                  <text
                    x={x + barW / 2}
                    y={height - 10}
                    textAnchor="middle"
                    fontSize="10"
                    fill="#5A606D"
                    fontFamily="Lato, sans-serif"
                  >
                    {formatShortHour(h.time)}
                  </text>
                )}
              </g>
            );
          })}

          {/* Boundary Layer Height overlay line (shows winter inversion vs midday lift) */}
          {pblhPoints && (
            <polyline
              fill="none"
              stroke="#2563EB"
              strokeWidth="1.8"
              strokeOpacity="0.75"
              points={pblhPoints}
            />
          )}
        </svg>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, fontSize: '0.75rem', color: 'var(--ink-muted)', marginTop: 8 }}>
          <span>Bars: Calibrated Hourly NAQI</span>
          <span style={{ color: '#2563EB', fontWeight: 600 }}>Blue Line: Mixing Height (Boundary Layer — higher clears trapped smog)</span>
          <span style={{ color: '#1D63B8', fontWeight: 600 }}>Dashed Blue: {activityLabel} Safe Limit</span>
        </div>
      </div>

      {topWindows && topWindows.length > 0 && (
        <div className="windows-grid">
          {topWindows.map((win, idx) => (
            <div key={win.start_time} className={`window-card ${idx === 0 ? 'is-best' : ''}`}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                <span style={{ fontSize: '0.74rem', fontWeight: 700, color: idx === 0 ? 'var(--accent-blue)' : 'var(--ink-muted)' }}>
                  <Sunrise size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                  {idx === 0 ? 'TOP WINDOW' : `OPTION #${idx + 1}`}
                </span>
                <span className="mono" style={{ fontSize: '0.75rem', fontWeight: 700, color: win.color }}>
                  {win.category}
                </span>
              </div>
              <div className="mono" style={{ fontSize: '0.92rem', fontWeight: 700 }}>
                {formatDayHour(win.start_time)}–{win.end_label}
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--ink-secondary)', marginTop: 4 }}>
                Avg NAQI <strong className="mono">{win.avg_naqi}</strong> · Peak <span className="mono">{win.peak_naqi}</span>
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--ink-muted)', marginTop: 3 }}>
                <Wind size={11} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                Ventilation {win.avg_ventilation_index} m²/s
                {win.fog_warning && (
                  <span style={{ color: '#B45309', marginLeft: 6, fontWeight: 600 }}>
                    <CloudFog size={11} style={{ verticalAlign: 'middle', marginRight: 3 }} />
                    Fog Risk
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
