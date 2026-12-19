import { ArrowRight, Bell, CheckCircle2, Clock, Compass, Trash2, Wind } from 'lucide-react';

function tierClass(tier) {
  if (tier === 'HIGH') return 'badge badge-high';
  if (tier === 'MEDIUM') return 'badge badge-medium';
  return 'badge badge-low';
}

function formatWindowTime(isoStr) {
  if (!isoStr) return '--';
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return isoStr.slice(11, 16);
  const day = d.toLocaleDateString('en-IN', { weekday: 'short' });
  const hm = isoStr.slice(11, 16);
  return `${day} ${hm}`;
}

export default function GroundCompareCard({
  ground,
  isSelected,
  isRecommended,
  canRemove,
  onSelect,
  onOpenForecast,
  onRemove,
  onOpenAlert,
}) {
  const a = ground.assessment || {};
  const wx = ground.current_weather || {};
  const bestWin = ground.forecast?.best_window;
  const primary = a.primary_station;

  return (
    <div
      className={`ground-card ${isSelected ? 'is-selected' : ''} ${isRecommended ? 'is-recommended' : ''}`}
      onClick={() => onSelect(ground.ground_id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') onSelect(ground.ground_id);
      }}
    >
      <div className="card-top">
        <div>
          <div className="card-title-row">
            <h4 className="card-title">{ground.name}</h4>
            {isRecommended && (
              <span className="badge badge-rec">
                <CheckCircle2 size={12} /> Safest Verified Pick
              </span>
            )}
            <span className={tierClass(a.confidence_tier)}>
              {a.confidence_tier || 'LOW'} CONFIDENCE ({Math.round((a.confidence_score || 0) * 100)}%)
            </span>
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--ink-muted)', marginTop: 3 }}>
            {ground.city} · {ground.sport} ·{' '}
            <span className="mono">
              {ground.lat.toFixed(3)}, {ground.lon.toFixed(3)}
            </span>
          </div>
        </div>

        <div className="naqi-block">
          <div className="naqi-score mono" style={{ color: a.color || 'var(--ink-primary)' }}>
            {a.estimated_naqi ?? '--'}
            {a.uncertainty != null && (
              <span className="naqi-uncertainty"> ± {a.uncertainty}</span>
            )}
          </div>
          <div className="naqi-cat" style={{ color: a.color || 'var(--ink-muted)' }}>
            {a.category || 'Unavailable'}
            {a.range_low != null && a.range_high != null ? ` (${a.range_low}–${a.range_high})` : ''}
          </div>
        </div>
      </div>

      <div className="confidence-box">
        <div className="confidence-row">
          <span style={{ fontWeight: 600, color: 'var(--ink-primary)' }}>
            Source: {a.provenance || 'Regional Model'}
          </span>
          {primary ? (
            <span className="mono" style={{ fontSize: '0.75rem' }}>
              {primary.name} · {primary.distance_km} km · {primary.age_label}
            </span>
          ) : (
            <span className="mono" style={{ fontSize: '0.75rem' }}>
              {ground.served_from_cache
                ? ground.storage_backend === 'dynamodb'
                  ? 'DynamoDB Cache'
                  : 'Local Snapshot Cache'
                : 'Live Open-Meteo Grid'}
            </span>
          )}
        </div>
        <div>{(a.confidence_reasons || []).join(' · ')}</div>
      </div>

      <div className="metrics-strip">
        <div className="metric-cell">
          <div className="metric-label">Wind</div>
          <div className="metric-val mono">
            <Wind size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
            {wx.wind_speed_kmh != null ? `${Math.round(wx.wind_speed_kmh)} km/h` : '--'}
          </div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Mixing Layer</div>
          <div className="metric-val mono">
            <Compass size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
            {wx.boundary_layer_height_m != null ? `${Math.round(wx.boundary_layer_height_m)} m` : '--'}
          </div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">Temp / RH</div>
          <div className="metric-val mono">
            {wx.temperature_c != null ? `${Math.round(wx.temperature_c)}°C` : '--'} /{' '}
            {wx.humidity_pct != null ? `${Math.round(wx.humidity_pct)}%` : '--'}
          </div>
        </div>
        <div className="metric-cell">
          <div className="metric-label">PM2.5</div>
          <div className="metric-val mono">
            {ground.current_pollutants?.pm2_5 != null
              ? `${Math.round(ground.current_pollutants.pm2_5)} µg/m³`
              : '--'}
          </div>
        </div>
      </div>

      {bestWin && (
        <div className="window-pill">
          <span>
            <Clock size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} />
            <strong>Best {bestWin.duration_hours}h Window:</strong>{' '}
            <span className="mono">
              {formatWindowTime(bestWin.start_time)}–{bestWin.end_label}
            </span>{' '}
            (Avg NAQI <strong className="mono">{bestWin.avg_naqi}</strong> · {bestWin.category})
          </span>
          <span style={{ fontWeight: 700, fontSize: '0.75rem' }}>
            {bestWin.meets_activity_target ? 'Meets Target' : 'Above Target'}
            {bestWin.fog_warning ? ' · Fog Caution' : ''}
          </span>
        </div>
      )}

      <div className="card-actions" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn btn-sm btn-primary" onClick={() => onOpenForecast(ground.ground_id)}>
            48h Forecast <ArrowRight size={13} />
          </button>
          <button type="button" className="btn btn-sm" onClick={() => onOpenAlert(ground)}>
            <Bell size={13} /> Alert Me
          </button>
        </div>
        {canRemove && (
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => onRemove(ground.ground_id)}
            title="Remove ground from comparison"
          >
            <Trash2 size={13} />
          </button>
        )}
      </div>
    </div>
  );
}
