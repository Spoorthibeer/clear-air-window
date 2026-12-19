import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  BarChart3,
  Bell,
  Database,
  Map,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
  Trash2,
} from 'lucide-react';
import { api } from './api/client';
import BrandMark from './components/BrandMark';
import AtmosphereMotion from './components/AtmosphereMotion';
import LandingPage from './components/LandingPage';
import GroundMap from './components/GroundMap';
import GroundCompareCard from './components/GroundCompareCard';
import ForecastChart from './components/ForecastChart';

const ACTIVITIES = [
  { id: 'cricket_match', label: 'Cricket / Football (≤ 180 NAQI)' },
  { id: 'cardio_track', label: 'Track / Heavy Cardio (≤ 130 NAQI)' },
  { id: 'casual_walk', label: 'Warmup / Casual Walk (≤ 220 NAQI)' },
  { id: 'junior_sensitive', label: 'Junior / Sensitive Group (≤ 110 NAQI)' },
];

function approxDistanceKm(lat1, lon1, lat2, lon2) {
  const r = 6371;
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) * Math.cos((lat2 * Math.PI) / 180) * Math.sin(dLon / 2) ** 2;
  return 2 * r * Math.asin(Math.min(1, Math.sqrt(a)));
}

function parseRouteFromHash() {
  const h = window.location.hash;
  if (h === '#planner/forecast') return { view: 'planner', page: 'forecast' };
  if (h === '#planner/alerts') return { view: 'planner', page: 'alerts' };
  if (h.startsWith('#planner')) return { view: 'planner', page: 'compare' };
  return { view: 'landing', page: 'compare' };
}

export default function App() {
  const initialRoute = parseRouteFromHash();
  const [view, setView] = useState(initialRoute.view);
  const [plannerPage, setPlannerPage] = useState(initialRoute.page);

  const [presetGrounds, setPresetGrounds] = useState([]);
  const [selectedCity, setSelectedCity] = useState('Delhi NCR');
  const [activeGroundConfigs, setActiveGroundConfigs] = useState([]);
  const [evaluatedGrounds, setEvaluatedGrounds] = useState([]);
  const [comparison, setComparison] = useState(null);
  const [selectedGroundId, setSelectedGroundId] = useState(null);

  const [activity, setActivity] = useState('cricket_match');
  const [durationHours, setDurationHours] = useState(2);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [health, setHealth] = useState(null);
  const [alerts, setAlerts] = useState([]);

  // Alerts page form state
  const [alertEmail, setAlertEmail] = useState('');
  const [alertThreshold, setAlertThreshold] = useState(150);
  const [alertConfidence, setAlertConfidence] = useState('MEDIUM');
  const [alertSubmitting, setAlertSubmitting] = useState(false);
  const [alertFormMsg, setAlertFormMsg] = useState('');
  const [alertFormErr, setAlertFormErr] = useState('');

  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [searchTouched, setSearchTouched] = useState(false);

  const cities = useMemo(() => {
    const set = new Set(presetGrounds.map((g) => g.city));
    return Array.from(set);
  }, [presetGrounds]);

  const runComparison = useCallback(async (groundConfigs, act, dur, forceRefresh = false) => {
    if (!groundConfigs || groundConfigs.length === 0) return;
    setLoading(true);
    setError('');
    try {
      const data = await api.compareGrounds({
        grounds: groundConfigs,
        activity: act,
        duration_hours: dur,
        force_refresh: forceRefresh,
      });
      setEvaluatedGrounds(data.grounds || []);
      setComparison(data.comparison || null);
      setSelectedGroundId((prev) => {
        const exists = (data.grounds || []).some((g) => g.ground_id === prev);
        if (exists) return prev;
        return data.comparison?.recommended_ground_id || data.grounds?.[0]?.ground_id || null;
      });
    } catch (err) {
      setError(err.message || 'Failed to load air quality comparison.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function init() {
      try {
        const [healthRes, groundsRes, alertsRes] = await Promise.all([
          api.getHealth().catch(() => null),
          api.getGrounds(),
          api.getAlerts().catch(() => ({ alerts: [] })),
        ]);
        if (cancelled) return;
        setHealth(healthRes);
        const presets = groundsRes.grounds || [];
        setPresetGrounds(presets);
        setAlerts(alertsRes.alerts || []);

        const initial = presets.filter((g) => g.city === 'Delhi NCR').slice(0, 3);
        setActiveGroundConfigs(initial);
        await runComparison(initial, 'cricket_match', 2);
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'Unable to connect to Clear Air Window API.');
          setLoading(false);
        }
      }
    }
    init();
    return () => {
      cancelled = true;
    };
  }, [runComparison]);

  useEffect(() => {
    const onHash = () => {
      const next = parseRouteFromHash();
      setView(next.view);
      setPlannerPage(next.page);
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);

  useEffect(() => {
    const q = searchQuery.trim();
    if (q.length < 2) {
      setSearchResults([]);
      setSearchTouched(false);
      return;
    }
    const timer = setTimeout(async () => {
      setSearching(true);
      setSearchTouched(true);
      try {
        const res = await api.searchPlaces(q);
        setSearchResults(res.results || []);
      } catch {
        setSearchResults([]);
      } finally {
        setSearching(false);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const navigatePlanner = (page = 'compare') => {
    const hash = page === 'compare' ? '#planner' : `#planner/${page}`;
    window.location.hash = hash;
    setView('planner');
    setPlannerPage(page);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const openOverview = () => {
    window.location.hash = '';
    setView('landing');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleCityChange = (city) => {
    if (city === '__custom__') return;
    setSelectedCity(city);
    const cityGrounds = presetGrounds.filter((g) => g.city === city).slice(0, 4);
    setActiveGroundConfigs(cityGrounds);
    setSelectedGroundId(cityGrounds[0]?.ground_id || null);
    runComparison(cityGrounds, activity, durationHours);
  };

  const handleActivityChange = (nextAct) => {
    setActivity(nextAct);
    runComparison(activeGroundConfigs, nextAct, durationHours);
  };

  const handleDurationChange = (nextDur) => {
    const dur = Number(nextDur);
    setDurationHours(dur);
    runComparison(activeGroundConfigs, activity, dur);
  };

  const selectSearchedPlace = (place) => {
    const newGround = {
      ground_id: `geo-${place.lat.toFixed(4)}-${place.lon.toFixed(4)}`,
      name: place.name,
      city: place.admin1 || place.country || 'India',
      sport: place.category ? String(place.category).replace(/^\w/, (c) => c.toUpperCase()) : 'Outdoor Venue',
      lat: Number(place.lat),
      lon: Number(place.lon),
    };

    const isNearActive = activeGroundConfigs.some(
      (g) => approxDistanceKm(g.lat, g.lon, newGround.lat, newGround.lon) <= 60
    );

    let nextList;
    if (isNearActive) {
      const existing = activeGroundConfigs.find(
        (g) => g.ground_id === newGround.ground_id || approxDistanceKm(g.lat, g.lon, newGround.lat, newGround.lon) < 0.3
      );
      if (existing) {
        setSelectedGroundId(existing.ground_id);
        setSearchQuery('');
        setSearchResults([]);
        setSearchTouched(false);
        return;
      }
      nextList = [newGround, ...activeGroundConfigs.slice(0, 3)];
    } else {
      const nearbyPresets = presetGrounds
        .filter((p) => {
          const d = approxDistanceKm(p.lat, p.lon, newGround.lat, newGround.lon);
          return d >= 0.4 && d <= 45;
        })
        .slice(0, 2);

      nextList = [newGround, ...nearbyPresets];
      const matchingCity = nearbyPresets[0]?.city;
      setSelectedCity(matchingCity || '__custom__');
    }

    setActiveGroundConfigs(nextList);
    setSelectedGroundId(newGround.ground_id);
    setSearchQuery('');
    setSearchResults([]);
    setSearchTouched(false);
    runComparison(nextList, activity, durationHours);
  };

  const handleSearchKeyDown = async (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    if (searchResults.length > 0) {
      selectSearchedPlace(searchResults[0]);
      return;
    }
    const q = searchQuery.trim();
    if (q.length < 2) return;
    setSearching(true);
    try {
      const res = await api.searchPlaces(q);
      const list = res.results || [];
      if (list.length > 0) {
        selectSearchedPlace(list[0]);
      } else {
        setSearchResults([]);
        setSearchTouched(true);
      }
    } catch {
      // Ignore transient lookup error
    } finally {
      setSearching(false);
    }
  };

  const handleAddMapPin = useCallback(
    (lat, lon) => {
      const id = `pin-${lat.toFixed(3)}-${lon.toFixed(3)}`;
      const pinGround = {
        ground_id: id,
        name: `Pinned Spot (${lat.toFixed(3)}, ${lon.toFixed(3)})`,
        city: 'Custom Map Pin',
        sport: 'Outdoor Ground',
        lat,
        lon,
      };
      const isNearActive = activeGroundConfigs.some(
        (g) => approxDistanceKm(g.lat, g.lon, lat, lon) <= 80
      );
      const nextList = isNearActive ? [pinGround, ...activeGroundConfigs.slice(0, 3)] : [pinGround];
      if (!isNearActive) setSelectedCity('__custom__');
      setActiveGroundConfigs(nextList);
      setSelectedGroundId(id);
      runComparison(nextList, activity, durationHours);
    },
    [activeGroundConfigs, activity, durationHours, runComparison]
  );

  const handleRemoveGround = (groundId) => {
    if (activeGroundConfigs.length <= 1) return;
    const nextList = activeGroundConfigs.filter((g) => g.ground_id !== groundId);
    setActiveGroundConfigs(nextList);
    runComparison(nextList, activity, durationHours);
  };

  const handleOpenForecastFor = (groundId) => {
    setSelectedGroundId(groundId);
    navigatePlanner('forecast');
  };

  const handleOpenAlertsFor = (ground) => {
    if (ground?.ground_id) {
      setSelectedGroundId(ground.ground_id);
    }
    setAlertFormMsg('');
    setAlertFormErr('');
    navigatePlanner('alerts');
  };

  const handleCreateAlert = async (e) => {
    e.preventDefault();
    if (!selectedGround) return;
    setAlertFormErr('');
    setAlertFormMsg('');
    setAlertSubmitting(true);
    try {
      const res = await api.createAlert({
        email: alertEmail,
        ground_id: selectedGround.ground_id,
        ground_name: selectedGround.name,
        lat: selectedGround.lat,
        lon: selectedGround.lon,
        threshold_naqi: Number(alertThreshold),
        min_confidence: alertConfidence,
      });
      if (res.alert) {
        setAlerts((prev) => [res.alert, ...prev]);
        setAlertEmail('');
        setAlertFormMsg(`Alert rule saved for ${selectedGround.name}.`);
      }
    } catch (err) {
      setAlertFormErr(err.message || 'Failed to subscribe alert.');
    } finally {
      setAlertSubmitting(false);
    }
  };

  const handleDeleteAlert = async (alertId) => {
    await api.deleteAlert(alertId);
    setAlerts((prev) => prev.filter((a) => a.alert_id !== alertId));
  };

  const handleOpenCityFromLanding = (city) => {
    navigatePlanner('compare');
    handleCityChange(city);
  };

  const handleSearchFromLanding = async (query) => {
    navigatePlanner('compare');
    try {
      const res = await api.searchPlaces(query);
      const list = res.results || [];
      if (list.length > 0) {
        selectSearchedPlace(list[0]);
      } else {
        setSearchQuery(query);
        setSearchTouched(true);
      }
    } catch {
      setSearchQuery(query);
    }
  };

  const selectedGround = useMemo(
    () => evaluatedGrounds.find((g) => g.ground_id === selectedGroundId) || evaluatedGrounds[0] || null,
    [evaluatedGrounds, selectedGroundId]
  );

  const hasLiveStations = Boolean(health?.waqi_configured || health?.openaq_configured || health?.datagovin_configured);

  if (view === 'landing') {
    return (
      <LandingPage
        onOpenPlanner={() => navigatePlanner('compare')}
        onOpenCity={handleOpenCityFromLanding}
        onSearchVenue={handleSearchFromLanding}
      />
    );
  }

  return (
    <div className="planner-backdrop">
      <AtmosphereMotion compact />
      <div className="app-shell">
        <header className="topbar">
          <BrandMark onClick={openOverview} />

          <div className="topbar-meta">
            <button type="button" className="btn btn-sm" onClick={openOverview}>
              <ArrowLeft size={13} /> Home
            </button>
            <span className="aws-pill" title="Backend storage and live telemetry sources">
              <span className="status-dot" />
              <Database size={13} />
              {health?.storage_backend === 'dynamodb' ? 'AWS DynamoDB + EventBridge' : 'Local Dev Store'}
              {hasLiveStations ? ' · Live CPCB + Open-Meteo' : ' · Live Open-Meteo'}
            </span>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => runComparison(activeGroundConfigs, activity, durationHours, true)}
              disabled={loading}
            >
              <RefreshCw size={13} />
              {loading ? 'Refreshing...' : 'Refresh Live'}
            </button>
          </div>
        </header>

        {/* Multi-page navigation tabs */}
        <nav className="planner-nav-tabs" aria-label="Planner sections">
          <div className="tab-group">
            <button
              type="button"
              className={`tab-btn ${plannerPage === 'compare' ? 'is-active' : ''}`}
              onClick={() => navigatePlanner('compare')}
            >
              <Map size={15} /> 1. Map &amp; Compare
            </button>
            <button
              type="button"
              className={`tab-btn ${plannerPage === 'forecast' ? 'is-active' : ''}`}
              onClick={() => navigatePlanner('forecast')}
            >
              <BarChart3 size={15} /> 2. 48h Forecast &amp; Windows
            </button>
            <button
              type="button"
              className={`tab-btn ${plannerPage === 'alerts' ? 'is-active' : ''}`}
              onClick={() => navigatePlanner('alerts')}
            >
              <Bell size={15} /> 3. Email Alerts ({alerts.length})
            </button>
          </div>

          {selectedGround && (
            <span className="mono" style={{ fontSize: '0.78rem', color: 'var(--ink-secondary)' }}>
              Focused: <strong>{selectedGround.name}</strong>
            </span>
          )}
        </nav>

        {error && <div className="error-box">{error}</div>}

        {/* PAGE 1: Map & Ground Comparison */}
        {plannerPage === 'compare' && (
          <>
            <section className="controls-bar" aria-label="Comparison controls">
              <div className="control-group control-city">
                <label htmlFor="city-select">City / Stadium Hub</label>
                <select id="city-select" value={selectedCity} onChange={(e) => handleCityChange(e.target.value)}>
                  {selectedCity === '__custom__' && (
                    <option value="__custom__">Searched / Custom Area</option>
                  )}
                  {cities.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div className="control-group control-activity">
                <label htmlFor="activity-select">Session Intensity</label>
                <select id="activity-select" value={activity} onChange={(e) => handleActivityChange(e.target.value)}>
                  {ACTIVITIES.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="control-group control-duration">
                <label htmlFor="duration-select">Window Length</label>
                <select id="duration-select" value={durationHours} onChange={(e) => handleDurationChange(e.target.value)}>
                  <option value={1}>1 Hour</option>
                  <option value={2}>2 Hours</option>
                  <option value={3}>3 Hours</option>
                </select>
              </div>

              <div className="control-group control-search">
                <label htmlFor="place-search">Search Any Ground, Stadium or Area in India</label>
                <div style={{ position: 'relative' }}>
                  <input
                    id="place-search"
                    type="text"
                    style={{ paddingRight: 30 }}
                    placeholder="e.g. Wankhede Stadium, Eden Gardens, Indiranagar..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={handleSearchKeyDown}
                  />
                  <Search
                    size={14}
                    style={{ position: 'absolute', right: 10, top: 11, color: 'var(--ink-muted)', pointerEvents: 'none' }}
                  />
                </div>
                {(searching || searchResults.length > 0 || (searchTouched && searchQuery.trim().length >= 2)) && (
                  <div className="search-dropdown">
                    {searching && <div className="search-item">Searching Indian grounds &amp; areas...</div>}
                    {!searching && searchResults.length === 0 && (
                      <div className="search-item" style={{ color: 'var(--ink-muted)' }}>
                        No matching place found in India. Try clicking directly on the map.
                      </div>
                    )}
                    {!searching &&
                      searchResults.map((place, idx) => (
                        <button
                          key={`${place.lat}-${place.lon}-${idx}`}
                          type="button"
                          className="search-item"
                          onClick={() => selectSearchedPlace(place)}
                        >
                          <span>
                            <MapPin size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} />
                            <strong>{place.name}</strong>
                            {place.admin1 ? ` · ${place.admin1}` : ''}
                          </span>
                          <span className="mono" style={{ fontSize: '0.74rem', color: 'var(--accent-blue)', fontWeight: 600 }}>
                            Load Live
                          </span>
                        </button>
                      ))}
                  </div>
                )}
              </div>
            </section>

            {comparison && (
              <section className={`verdict-banner ${comparison.overlap_warning ? 'has-overlap' : ''}`}>
                <div className="verdict-text">
                  {comparison.overlap_warning ? (
                    <AlertTriangle size={20} color="#B45309" style={{ flexShrink: 0, marginTop: 2 }} />
                  ) : (
                    <ShieldCheck size={20} color="#1D63B8" style={{ flexShrink: 0, marginTop: 2 }} />
                  )}
                  <div>
                    <h2>Live Confidence-Adjusted Verdict</h2>
                    <p>{comparison.verdict}</p>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => navigatePlanner('forecast')}
                >
                  Open 48h Forecast <ArrowRight size={13} />
                </button>
              </section>
            )}

            <main className="workspace-grid">
              <div>
                <GroundMap
                  grounds={evaluatedGrounds}
                  selectedGroundId={selectedGround?.ground_id}
                  onSelectGround={setSelectedGroundId}
                  onAddMapPin={handleAddMapPin}
                />
              </div>

              <div className="cards-stack">
                {evaluatedGrounds.map((g) => (
                  <GroundCompareCard
                    key={g.ground_id}
                    ground={g}
                    isSelected={g.ground_id === selectedGround?.ground_id}
                    isRecommended={g.ground_id === comparison?.recommended_ground_id}
                    canRemove={evaluatedGrounds.length > 1}
                    onSelect={setSelectedGroundId}
                    onOpenForecast={handleOpenForecastFor}
                    onRemove={handleRemoveGround}
                    onOpenAlert={handleOpenAlertsFor}
                  />
                ))}
              </div>
            </main>

            <div className="page-footer-nav">
              <button type="button" className="btn" onClick={openOverview}>
                <ArrowLeft size={14} /> Back to Home
              </button>
              <button type="button" className="btn btn-primary" onClick={() => navigatePlanner('forecast')}>
                Next: 48h Forecast &amp; Windows <ArrowRight size={14} />
              </button>
            </div>
          </>
        )}

        {/* PAGE 2: 48h Forecast & Best Windows */}
        {plannerPage === 'forecast' && (
          <>
            <div className="page-header-bar">
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
                <button type="button" className="btn btn-sm" onClick={() => navigatePlanner('compare')}>
                  <ArrowLeft size={13} /> Back to Map &amp; Compare
                </button>
                <span style={{ fontSize: '0.84rem', color: 'var(--ink-secondary)' }}>
                  Inspecting ground:
                </span>
                <select
                  aria-label="Select ground for 48h forecast"
                  style={{ width: 'auto', minWidth: 230 }}
                  value={selectedGround?.ground_id || ''}
                  onChange={(e) => setSelectedGroundId(e.target.value)}
                >
                  {evaluatedGrounds.map((g) => (
                    <option key={g.ground_id} value={g.ground_id}>
                      {g.name} ({g.assessment?.estimated_naqi ?? '--'} NAQI)
                    </option>
                  ))}
                </select>
              </div>

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <select
                  aria-label="Session intensity"
                  style={{ width: 'auto' }}
                  value={activity}
                  onChange={(e) => handleActivityChange(e.target.value)}
                >
                  {ACTIVITIES.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.label}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Window length"
                  style={{ width: 'auto' }}
                  value={durationHours}
                  onChange={(e) => handleDurationChange(e.target.value)}
                >
                  <option value={1}>1 Hour</option>
                  <option value={2}>2 Hours</option>
                  <option value={3}>3 Hours</option>
                </select>
                <button type="button" className="btn btn-primary btn-sm" onClick={() => navigatePlanner('alerts')}>
                  Set Email Alert <ArrowRight size={13} />
                </button>
              </div>
            </div>

            <ForecastChart ground={selectedGround} />

            <div className="page-footer-nav">
              <button type="button" className="btn" onClick={() => navigatePlanner('compare')}>
                <ArrowLeft size={14} /> Previous: Map &amp; Compare
              </button>
              <button type="button" className="btn btn-primary" onClick={() => navigatePlanner('alerts')}>
                Next: Email Alerts <ArrowRight size={14} />
              </button>
            </div>
          </>
        )}

        {/* PAGE 3: Email Alerts */}
        {plannerPage === 'alerts' && (
          <>
            <div className="page-header-bar">
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <button type="button" className="btn btn-sm" onClick={() => navigatePlanner('forecast')}>
                  <ArrowLeft size={13} /> Back to 48h Forecast
                </button>
                <span style={{ fontSize: '0.88rem', fontWeight: 600 }}>
                  EventBridge + Amazon SNS Automated Alerts
                </span>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => navigatePlanner('compare')}>
                <Map size={13} /> Map &amp; Compare
              </button>
            </div>

            <div className="alerts-page-grid">
              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Create Clear-Air Email Alert</h3>
                    <div className="panel-subtitle">
                      Polled every 30 min · Fires only when NAQI &amp; confidence pass
                    </div>
                  </div>
                </div>
                <div className="alerts-panel-body">
                  {alertFormErr && <div className="error-box">{alertFormErr}</div>}
                  {alertFormMsg && (
                    <div
                      style={{
                        background: 'var(--accent-blue-soft)',
                        color: 'var(--accent-blue-dark)',
                        padding: '10px 12px',
                        borderRadius: 8,
                        fontSize: '0.84rem',
                        marginBottom: 12,
                      }}
                    >
                      {alertFormMsg}
                    </div>
                  )}

                  <form className="form-stack" style={{ marginTop: 0 }} onSubmit={handleCreateAlert}>
                    <div className="control-group">
                      <label htmlFor="alert-ground-select">Watched Ground</label>
                      <select
                        id="alert-ground-select"
                        value={selectedGround?.ground_id || ''}
                        onChange={(e) => setSelectedGroundId(e.target.value)}
                      >
                        {evaluatedGrounds.map((g) => (
                          <option key={g.ground_id} value={g.ground_id}>
                            {g.name} ({g.city})
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="control-group">
                      <label htmlFor="alert-email">Captain / Team Email</label>
                      <input
                        id="alert-email"
                        type="email"
                        required
                        placeholder="captain@college.edu.in"
                        value={alertEmail}
                        onChange={(e) => setAlertEmail(e.target.value)}
                      />
                    </div>

                    <div className="control-group">
                      <label htmlFor="alert-threshold">Notify When NAQI Is At Or Below</label>
                      <input
                        id="alert-threshold"
                        type="number"
                        min={50}
                        max={400}
                        step={10}
                        value={alertThreshold}
                        onChange={(e) => setAlertThreshold(e.target.value)}
                      />
                    </div>

                    <div className="control-group">
                      <label htmlFor="alert-conf">Minimum Telemetry Confidence</label>
                      <select
                        id="alert-conf"
                        value={alertConfidence}
                        onChange={(e) => setAlertConfidence(e.target.value)}
                      >
                        <option value="HIGH">HIGH only (nearby &amp; fresh station required)</option>
                        <option value="MEDIUM">MEDIUM or HIGH (recommended)</option>
                        <option value="LOW">Any (including regional Open-Meteo grid)</option>
                      </select>
                    </div>

                    <button type="submit" className="btn btn-primary" disabled={alertSubmitting || !selectedGround}>
                      {alertSubmitting ? 'Subscribing...' : 'Create SNS Alert'}
                    </button>
                  </form>
                </div>
              </section>

              <section className="panel">
                <div className="panel-header">
                  <div>
                    <h3>Active Alert Rules ({alerts.length})</h3>
                    <div className="panel-subtitle">Managed via DynamoDB &amp; Amazon SNS</div>
                  </div>
                </div>
                <div className="alerts-panel-body">
                  {alerts.length === 0 ? (
                    <p style={{ fontSize: '0.86rem', color: 'var(--ink-muted)', margin: 0 }}>
                      No active alert subscriptions yet. Add an email rule on the left to be notified when your chosen
                      ground reaches safe outdoor air quality.
                    </p>
                  ) : (
                    <div className="alert-list-vertical">
                      {alerts.map((al) => (
                        <div key={al.alert_id} className="alert-row-card">
                          <div>
                            <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>{al.ground_name}</div>
                            <div style={{ fontSize: '0.8rem', color: 'var(--ink-secondary)', marginTop: 2 }}>
                              NAQI &le; <span className="mono">{al.threshold_naqi}</span> · {al.min_confidence}+ conf →{' '}
                              <span className="mono">{al.email}</span>
                            </div>
                          </div>
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => handleDeleteAlert(al.alert_id)}
                            title="Remove alert"
                          >
                            <Trash2 size={13} /> Remove
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </section>
            </div>

            <div className="page-footer-nav">
              <button type="button" className="btn" onClick={() => navigatePlanner('forecast')}>
                <ArrowLeft size={14} /> Previous: 48h Forecast
              </button>
              <button type="button" className="btn btn-primary" onClick={() => navigatePlanner('compare')}>
                Back to Map &amp; Compare <ArrowRight size={14} />
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
