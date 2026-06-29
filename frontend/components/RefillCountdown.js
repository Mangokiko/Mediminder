/* RefillCountdown.js — Shows days remaining for each medication */

(function () {
  'use strict';

  const FREQ_DOSES_PER_DAY = {
    once_daily:         1,
    twice_daily:        2,
    three_times_daily:  3,
    four_times_daily:   4,
    every_other_day:    0.5,
    weekly:             1 / 7,
    as_needed:          0,
  };

  function daysRemaining(med) {
    const dpd = FREQ_DOSES_PER_DAY[med.frequency] ?? 1;
    if (dpd === 0) return Infinity;
    return Math.floor((med.current_pill_count || 0) / dpd);
  }

  function urgencyClass(days) {
    if (days === Infinity) return 'ok';
    if (days <= 7)  return 'urgent';
    if (days <= 14) return 'warn';
    return 'ok';
  }

  function barWidth(days) {
    if (days === Infinity) return 100;
    // cap at 30 days = 100%
    return Math.min(100, (days / 30) * 100);
  }

  function RefillCountdown({ medications = [] }) {
    const [{ useRef, useEffect }] = [React];

    if (!medications.length) {
      return (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">💊 Refill Status</h3>
          </div>
          <div className="empty-state" style={{ padding: 'var(--space-8) var(--space-4)' }}>
            <div className="empty-state-icon" aria-hidden="true">📋</div>
            <p className="empty-state-desc">No medications to track</p>
          </div>
        </div>
      );
    }

    // Sort by urgency (fewest days first), then by name
    const sorted = [...medications]
      .map(m => ({ ...m, days: daysRemaining(m) }))
      .sort((a, b) => {
        if (a.days === Infinity && b.days === Infinity) return a.name.localeCompare(b.name);
        if (a.days === Infinity) return 1;
        if (b.days === Infinity) return -1;
        return a.days - b.days;
      });

    return (
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">💊 Refill Status</h3>
          <span className="badge badge-neutral">{medications.length} meds</span>
        </div>

        <div>
          {sorted.map(med => {
            const cls  = urgencyClass(med.days);
            const days = med.days === Infinity ? '∞' : med.days;
            const bw   = barWidth(med.days);

            return (
              <div key={med.id} className="refill-item">
                <div className="refill-item-header">
                  <span className="refill-item-name" title={`${med.name} ${med.strength || ''}`}>
                    {med.name}
                    {med.strength && (
                      <span style={{ fontWeight: 'var(--font-weight-normal)', color: 'var(--color-text-muted)', marginLeft: '4px', fontSize: 'var(--font-size-sm)' }}>
                        {med.strength}
                      </span>
                    )}
                  </span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', flexShrink: 0 }}>
                    {cls === 'urgent' && (
                      <span className="badge badge-critical" aria-label="Refill soon">Refill soon!</span>
                    )}
                    <span className={`refill-days ${cls}`} aria-label={`${days} days remaining`}>
                      {days === '∞' ? '∞' : `${days}d`}
                    </span>
                  </div>
                </div>

                <div className="refill-bar-track" aria-hidden="true">
                  <div
                    className={`refill-bar-fill ${cls}`}
                    style={{ width: `${bw}%` }}
                  />
                </div>

                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 'var(--font-size-xs)', color: 'var(--color-text-muted)' }}>
                  <span>{med.current_pill_count} pills left</span>
                  <span>{med.frequency?.replace(/_/g, ' ')}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  window.RefillCountdown = RefillCountdown;
})();
