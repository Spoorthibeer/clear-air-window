import { Wind } from 'lucide-react';

export default function BrandMark({ onClick }) {
  return (
    <div
      className="brand"
      onClick={onClick}
      role={onClick ? 'button' : undefined}
      tabIndex={onClick ? 0 : undefined}
      onKeyDown={
        onClick
          ? (e) => {
              if (e.key === 'Enter' || e.key === ' ') onClick();
            }
          : undefined
      }
      style={onClick ? { cursor: 'pointer' } : undefined}
    >
      <div className="brand-mark">
        <Wind size={19} strokeWidth={2.2} />
      </div>
      <div>
        <div className="brand-title">Clear Air Window</div>
        <div className="brand-sub">India Air Quality &amp; Outdoor Practice Planner</div>
      </div>
    </div>
  );
}
