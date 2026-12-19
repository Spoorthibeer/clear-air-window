import { useState } from 'react';
import { Bell, X } from 'lucide-react';

export default function AlertModal({ ground, onClose, onSubmit }) {
  const [email, setEmail] = useState('');
  const [thresholdNaqi, setThresholdNaqi] = useState(150);
  const [minConfidence, setMinConfidence] = useState('MEDIUM');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (!ground) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await onSubmit({
        email,
        ground_id: ground.ground_id,
        ground_name: ground.name,
        lat: ground.lat,
        lon: ground.lon,
        threshold_naqi: Number(thresholdNaqi),
        min_confidence: minConfidence,
      });
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to subscribe alert.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Bell size={18} color="#1D63B8" />
            <h3>Schedule Amazon SNS Clear-Air Alert</h3>
          </div>
          <button type="button" className="btn btn-sm" onClick={onClose} aria-label="Close modal">
            <X size={14} />
          </button>
        </div>

        <p style={{ fontSize: '0.82rem', color: 'var(--ink-secondary)', margin: '8px 0 0' }}>
          EventBridge checks <strong>{ground.name}</strong> every 30 minutes and sends an SNS email only when NAQI drops
          below your limit <em>and</em> sensor confidence meets your bar (preventing false alerts from stale monitors).
        </p>

        {error && <div className="error-box" style={{ marginTop: 10 }}>{error}</div>}

        <form className="form-stack" onSubmit={handleSubmit}>
          <div className="control-group">
            <label htmlFor="alert-email">Captain / Team Email</label>
            <input
              id="alert-email"
              type="email"
              required
              placeholder="captain@college.edu.in"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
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
              value={thresholdNaqi}
              onChange={(e) => setThresholdNaqi(e.target.value)}
            />
          </div>

          <div className="control-group">
            <label htmlFor="alert-conf">Minimum Telemetry Confidence</label>
            <select
              id="alert-conf"
              value={minConfidence}
              onChange={(e) => setMinConfidence(e.target.value)}
            >
              <option value="HIGH">HIGH only (nearby &amp; fresh station required)</option>
              <option value="MEDIUM">MEDIUM or HIGH (recommended)</option>
              <option value="LOW">Any (including regional CAMS model)</option>
            </select>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 4 }}>
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Subscribing...' : 'Create SNS Alert'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
