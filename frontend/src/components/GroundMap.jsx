import { useEffect, useRef } from 'react';
import L from 'leaflet';

function createPinIcon(label, bgColor, isSelected) {
  const ring = isSelected ? 'box-shadow: 0 0 0 3px #1D63B8, 0 3px 8px rgba(15,30,51,0.28);' : 'box-shadow: 0 2px 6px rgba(15,30,51,0.24);';
  return L.divIcon({
    className: 'custom-ground-pin',
    html: `<div style="display:inline-block;width:max-content;background:${bgColor};color:#fff;font-family:'Lato',sans-serif;font-size:11px;font-weight:700;padding:4px 8px;border-radius:7px;border:2px solid #fff;white-space:nowrap;transform:translate(-50%,-50%);${ring}">${label}</div>`,
    iconSize: null,
    iconAnchor: [0, 0],
  });
}

function createStationIcon(naqi, color, isStale) {
  const borderStyle = isStale ? '2px dashed #171A1F' : '2px solid #ffffff';
  const opacity = isStale ? '0.68' : '1';
  return L.divIcon({
    className: 'custom-station-pin',
    html: `<div style="width:24px;height:24px;border-radius:50%;background:${color};color:#fff;opacity:${opacity};border:${borderStyle};font-family:'Lato',sans-serif;font-size:10px;font-weight:700;display:grid;place-items:center;transform:translate(-50%,-50%);box-shadow:0 1px 4px rgba(0,0,0,0.25);">${naqi}</div>`,
    iconSize: [0, 0],
    iconAnchor: [0, 0],
  });
}

function naqiColor(naqi) {
  if (naqi == null) return '#6B7280';
  if (naqi <= 50) return '#1F7A52';
  if (naqi <= 100) return '#4D8B31';
  if (naqi <= 200) return '#C27D14';
  if (naqi <= 300) return '#C84B1E';
  if (naqi <= 400) return '#A82424';
  return '#6B112B';
}

export default function GroundMap({ grounds, selectedGroundId, onSelectGround, onAddMapPin }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerGroupRef = useRef(null);
  const onAddMapPinRef = useRef(onAddMapPin);

  useEffect(() => {
    onAddMapPinRef.current = onAddMapPin;
  }, [onAddMapPin]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [28.62, 77.22],
      zoom: 11,
      zoomControl: true,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);

    const group = L.layerGroup().addTo(map);
    map.on('click', (e) => {
      if (onAddMapPinRef.current) {
        onAddMapPinRef.current(e.latlng.lat, e.latlng.lng);
      }
    });

    mapRef.current = map;
    layerGroupRef.current = group;

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();
    const bounds = [];

    grounds.forEach((g) => {
      const a = g.assessment || {};
      const est = a.estimated_naqi;
      const color = a.color || naqiColor(est);
      const isSelected = g.ground_id === selectedGroundId;
      const label = est != null ? `${est} NAQI` : '--';

      // 6 km spatial correlation radius around selected ground
      if (isSelected) {
        L.circle([g.lat, g.lon], {
          radius: 6000,
          color: '#1D63B8',
          weight: 1.2,
          dashArray: '4 4',
          fillColor: '#1D63B8',
          fillOpacity: 0.06,
        }).addTo(group);
      }

      const marker = L.marker([g.lat, g.lon], {
        icon: createPinIcon(label, color, isSelected),
        zIndexOffset: isSelected ? 600 : 300,
      }).addTo(group);

      marker.bindTooltip(
        `<strong>${g.name}</strong><br/>NAQI: ${est ?? 'N/A'} ± ${a.uncertainty ?? '?'} (${a.confidence_tier || 'LOW'})`,
        { direction: 'top', offset: [0, -10] }
      );
      marker.on('click', (evt) => {
        L.DomEvent.stopPropagation(evt);
        onSelectGround(g.ground_id);
      });

      bounds.push([g.lat, g.lon]);

      // Plot nearby stations and link nearest one
      const stations = a.nearby_stations || [];
      stations.forEach((st, idx) => {
        const isStale = (st.age_hours ?? 0) >= 2.5;
        const stColor = naqiColor(st.naqi);
        const stMarker = L.marker([st.lat, st.lon], {
          icon: createStationIcon(st.naqi, stColor, isStale),
          zIndexOffset: 100,
        }).addTo(group);

        stMarker.bindTooltip(
          `<strong>${st.name}</strong><br/>Station NAQI: ${st.naqi} · ${st.distance_km} km · ${st.age_label}<br/>Source: ${st.source}`,
          { direction: 'top' }
        );

        if (idx === 0) {
          L.polyline(
            [
              [g.lat, g.lon],
              [st.lat, st.lon],
            ],
            {
              color: isStale ? '#B45309' : '#1D63B8',
              weight: 1.8,
              dashArray: isStale ? '5 6' : '3 4',
              opacity: 0.75,
            }
          ).addTo(group);
        }
      });
    });

    if (bounds.length === 1) {
      map.setView(bounds[0], 12, { animate: true });
    } else if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [44, 44], maxZoom: 13, animate: true });
    }
  }, [grounds, selectedGroundId, onSelectGround]);

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <h3>Station &amp; Ground Spatial Map</h3>
          <div className="panel-subtitle">Click anywhere on the map to pin &amp; compare a custom ground</div>
        </div>
      </div>
      <div ref={containerRef} className="map-container" />
      <div className="map-legend">
        <span className="legend-item">
          <span style={{ width: 12, height: 12, borderRadius: 3, background: '#1D63B8', display: 'inline-block' }} />
          Selected Ground (6 km sensor ring)
        </span>
        <span className="legend-item">
          <span style={{ width: 12, height: 12, borderRadius: '50%', background: '#C27D14', border: '2px solid #fff', boxShadow: '0 0 0 1px #999', display: 'inline-block' }} />
          Fresh Station (&lt; 2.5h)
        </span>
        <span className="legend-item">
          <span style={{ width: 12, height: 12, borderRadius: '50%', background: '#C27D14', opacity: 0.7, border: '2px dashed #171A1F', display: 'inline-block' }} />
          Stale Station (&ge; 2.5h)
        </span>
      </div>
    </div>
  );
}
