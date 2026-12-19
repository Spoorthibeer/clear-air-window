import { useState } from 'react';
import { ArrowRight, Bell, Clock, MapPin, Search, ShieldCheck } from 'lucide-react';
import BrandMark from './BrandMark';
import AtmosphereMotion from './AtmosphereMotion';

const QUICK_HUBS = ['Delhi NCR', 'Mumbai', 'Bengaluru', 'Hyderabad', 'Kolkata', 'Chennai'];

export default function LandingPage({ onOpenPlanner, onOpenCity, onSearchVenue }) {
  const [heroQuery, setHeroQuery] = useState('');

  const handleHeroSubmit = (e) => {
    e.preventDefault();
    const q = heroQuery.trim();
    if (q.length >= 2) {
      onSearchVenue(q);
    } else {
      onOpenPlanner();
    }
  };

  return (
    <div className="landing-backdrop">
      <AtmosphereMotion />

      <div className="landing-shell">
        <header className="landing-nav">
          <BrandMark />
          <div className="landing-nav-actions">
            <button type="button" className="btn btn-primary" onClick={onOpenPlanner}>
              Open Live Planner <ArrowRight size={15} />
            </button>
          </div>
        </header>

        <main className="landing-hero-center">
          <span className="sky-pill">Real-Time Air &amp; Wind Forecast · India</span>
          <h1 className="hero-headline">
            Find the cleanest hours to play and train outside.
          </h1>
          <p className="hero-lead">
            Compare live air quality for any stadium, park, or campus in India, see how trustworthy nearby readings
            are, and pick the safest window over the next 48 hours.
          </p>

          <form className="hero-search-form" onSubmit={handleHeroSubmit}>
            <div className="hero-input-wrap">
              <Search size={16} className="hero-search-icon" />
              <input
                type="text"
                placeholder="Search a ground or city (e.g. Wankhede Stadium, Jaipur)..."
                value={heroQuery}
                onChange={(e) => setHeroQuery(e.target.value)}
              />
            </div>
            <button type="submit" className="btn btn-primary hero-cta">
              {heroQuery.trim().length >= 2 ? 'Check Ground' : 'Open Planner'}
              <ArrowRight size={15} />
            </button>
          </form>

          <div className="hero-hubs-row">
            <span className="hubs-label">Quick open:</span>
            {QUICK_HUBS.map((city) => (
              <button key={city} type="button" className="hub-chip" onClick={() => onOpenCity(city)}>
                <MapPin size={12} /> {city}
              </button>
            ))}
          </div>

          <section className="simple-cards-row" aria-label="What this site helps you do">
            <div className="simple-card">
              <div className="simple-icon">
                <ShieldCheck size={18} />
              </div>
              <h3>Check real reliability</h3>
              <p>Shows how close and how fresh the nearest air data is, instead of hiding stale numbers.</p>
            </div>

            <div className="simple-card">
              <div className="simple-icon">
                <Clock size={18} />
              </div>
              <h3>Pick the clearest hours</h3>
              <p>Tracks wind and air clearing through the day to recommend the best 1–3 hour outdoor slot.</p>
            </div>

            <div className="simple-card">
              <div className="simple-icon">
                <Bell size={18} />
              </div>
              <h3>Get clear-air alerts</h3>
              <p>Subscribe by email to get notified only when your ground drops to a safe level.</p>
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
