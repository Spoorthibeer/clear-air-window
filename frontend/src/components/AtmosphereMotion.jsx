export default function AtmosphereMotion({ compact = false }) {
  return (
    <div className={`atmosphere-layer ${compact ? 'is-compact' : ''}`} aria-hidden="true">
      {/* Far horizon atmospheric clouds */}
      <svg className="cloud-track cloud-slow" viewBox="0 0 1600 420" preserveAspectRatio="xMidYMin slice">
        <defs>
          <linearGradient id="cumulusTopFar" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.96" />
            <stop offset="68%" stopColor="#F1F7FE" stopOpacity="0.88" />
            <stop offset="100%" stopColor="#BDD7F2" stopOpacity="0.55" />
          </linearGradient>
          <filter id="softCumulusFar" x="-8%" y="-12%" width="116%" height="130%">
            <feGaussianBlur stdDeviation="3.5" />
          </filter>
        </defs>
        <g filter="url(#softCumulusFar)" fill="url(#cumulusTopFar)">
          <path d="M40 168c0-20 18-36 42-38 7-26 32-45 62-45 25 0 47 13 58 33 8-4 17-6 27-6 31 0 56 22 59 50 18 4 31 18 31 35 0 20-18 36-41 36H78c-21 0-38-16-38-36 0-11 4-21 0-29z" />
          <path d="M510 128c0-22 20-40 46-42 8-29 36-50 70-50 28 0 53 15 65 38 10-5 21-8 33-8 34 0 62 24 66 55 21 5 36 21 36 41 0 23-21 41-47 41H556c-25 0-46-18-46-41 0-12 5-24 0-34z" />
          <path d="M1040 156c0-21 19-38 44-40 8-27 34-47 66-47 26 0 49 14 61 35 9-4 19-7 30-7 32 0 59 23 62 52 19 4 33 19 33 38 0 21-19 38-43 38h-210c-23 0-43-17-43-38 0-11 4-21 0-31z" />
        </g>
      </svg>

      {/* Mid-altitude volumetric clouds with shaded undersides */}
      <svg className="cloud-track cloud-mid" viewBox="0 0 1600 420" preserveAspectRatio="xMidYMin slice">
        <defs>
          <linearGradient id="cumulusMid" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.98" />
            <stop offset="65%" stopColor="#F4F9FF" stopOpacity="0.92" />
            <stop offset="100%" stopColor="#A9CBEB" stopOpacity="0.62" />
          </linearGradient>
          <filter id="softCumulusMid" x="-8%" y="-12%" width="116%" height="130%">
            <feGaussianBlur stdDeviation="2.5" />
          </filter>
        </defs>
        <g filter="url(#softCumulusMid)" fill="url(#cumulusMid)">
          <path d="M180 250c0-21 20-39 45-41 9-30 39-52 75-52 31 0 58 17 70 42 10-5 21-8 33-8 37 0 68 27 72 60 22 5 38 22 38 43 0 24-22 43-49 43H228c-26 0-48-19-48-43 0-15 6-29 0-44z" />
          <path d="M770 216c0-24 22-44 50-46 10-33 43-58 83-58 34 0 64 19 78 47 11-6 24-9 37-9 41 0 75 30 79 67 24 6 42 25 42 48 0 27-24 48-54 48H824c-30 0-54-21-54-48 0-17 7-32 0-49z" />
          <path d="M1290 256c0-18 17-34 39-36 8-26 34-45 65-45 27 0 50 15 61 36 8-4 18-7 28-7 32 0 59 23 62 52 19 4 33 19 33 37 0 21-19 38-43 38h-202c-24 0-43-17-43-38 0-13 5-25 0-37z" />
        </g>
      </svg>

      {/* Foreground wispy sunlit clouds */}
      <svg className="cloud-track cloud-fast" viewBox="0 0 1600 420" preserveAspectRatio="xMidYMin slice">
        <defs>
          <linearGradient id="cumulusFront" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.92" />
            <stop offset="100%" stopColor="#D4E7FA" stopOpacity="0.35" />
          </linearGradient>
          <filter id="softCumulusFront" x="-8%" y="-12%" width="116%" height="130%">
            <feGaussianBlur stdDeviation="4" />
          </filter>
        </defs>
        <g filter="url(#softCumulusFront)" fill="url(#cumulusFront)">
          <path d="M350 322c0-16 15-29 35-31 7-22 30-39 58-39 24 0 44 13 54 32 8-4 16-6 25-6 28 0 52 20 55 46 17 4 29 17 29 33 0 19-17 34-38 34H388c-21 0-38-15-38-34 0-12 5-24 0-35z" />
          <path d="M1010 310c0-18 16-32 38-34 7-24 32-42 62-42 25 0 48 14 58 34 8-4 17-7 27-7 30 0 55 22 58 49 18 4 31 18 31 35 0 20-18 36-40 36h-194c-22 0-40-16-40-36 0-13 5-25 0-35z" />
        </g>
      </svg>

      {/* Smooth atmospheric wind streamlines */}
      <svg className="wind-streams" viewBox="0 0 1440 360" preserveAspectRatio="none">
        <path
          className="wind-line wind-line-1"
          d="M-120 90 C 200 65, 440 118, 780 86 C 1050 62, 1260 102, 1560 78"
        />
        <path
          className="wind-line wind-line-2"
          d="M-160 165 C 160 192, 500 138, 840 170 C 1120 196, 1320 148, 1580 172"
        />
        <path
          className="wind-line wind-line-3"
          d="M-100 242 C 220 218, 540 268, 900 236 C 1160 214, 1340 254, 1560 232"
        />
      </svg>
    </div>
  );
}
