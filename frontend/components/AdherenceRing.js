/* AdherenceRing.js — SVG donut chart showing adherence percentage */

(function () {
  'use strict';

  function AdherenceRing({ percentage = 0, size = 160, strokeWidth = 16 }) {
    const pct   = Math.max(0, Math.min(100, percentage));
    const r     = (size - strokeWidth) / 2;
    const circ  = 2 * Math.PI * r;
    const offset = circ - (pct / 100) * circ;
    const cx    = size / 2;
    const cy    = size / 2;

    let color;
    if (pct >= 80)      color = 'var(--color-sage)';
    else if (pct >= 60) color = 'var(--color-warning)';
    else                color = 'var(--color-critical)';

    const labelStyle = {
      position: 'absolute',
      top: '50%',
      left: '50%',
      transform: 'translate(-50%, -50%)',
      textAlign: 'center',
      pointerEvents: 'none',
      width: size - strokeWidth * 2 - 8,
    };

    return (
      <div className="progress-ring-container" role="img" aria-label={`Adherence: ${pct}%`}>
        <div style={{ position: 'relative', width: size, height: size, flexShrink: 0 }}>
          <svg
            className="progress-ring-svg"
            width={size}
            height={size}
            viewBox={`0 0 ${size} ${size}`}
            aria-hidden="true"
          >
            {/* Background track */}
            <circle
              className="progress-ring-track"
              cx={cx}
              cy={cy}
              r={r}
              strokeWidth={strokeWidth}
            />
            {/* Foreground fill */}
            <circle
              className="progress-ring-fill"
              cx={cx}
              cy={cy}
              r={r}
              strokeWidth={strokeWidth}
              stroke={color}
              strokeDasharray={`${circ} ${circ}`}
              strokeDashoffset={offset}
            />
          </svg>

          <div style={labelStyle}>
            <span className="progress-ring-pct" style={{ color }}>
              {pct}%
            </span>
            <span className="progress-ring-sub">this week</span>
          </div>
        </div>
      </div>
    );
  }

  window.AdherenceRing = AdherenceRing;
})();
