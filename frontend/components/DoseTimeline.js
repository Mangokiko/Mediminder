/* DoseTimeline.js — Grouped dose schedule with mark-taken interaction */

(function () {
  'use strict';

  const SLOTS = [
    { key: 'morning',   label: 'Morning',   icon: '☀️',  range: 'Before noon',    hours: [5, 12]  },
    { key: 'afternoon', label: 'Afternoon', icon: '🌤',  range: '12 pm – 5 pm',  hours: [12, 17] },
    { key: 'evening',   label: 'Evening',   icon: '🌆',  range: '5 pm – 9 pm',   hours: [17, 21] },
    { key: 'night',     label: 'Night',     icon: '🌙',  range: 'After 9 pm',    hours: [21, 29] }, // 29 = next-day 5am
  ];

  function getCurrentSlot() {
    const h = new Date().getHours();
    if (h >= 5  && h < 12) return 'morning';
    if (h >= 12 && h < 17) return 'afternoon';
    if (h >= 17 && h < 21) return 'evening';
    return 'night';
  }

  function formatTime(timeStr) {
    if (!timeStr) return '';
    // timeStr could be "07:00" or "07:12"
    const [hh, mm] = timeStr.split(':').map(Number);
    const ampm = hh >= 12 ? 'pm' : 'am';
    const h = hh % 12 || 12;
    return `${h}:${String(mm).padStart(2,'0')} ${ampm}`;
  }

  function DoseTimeline({ doses = [], onMarkTaken, onUnmarkTaken, loading = false }) {
    // markedDoses: id → time string (locally marked taken)
    // unmarkedDoses: set of ids locally toggled back to untaken
    const [markedDoses, setMarkedDoses]   = React.useState({});
    const [unmarkedDoses, setUnmarkedDoses] = React.useState(new Set());
    const currentSlot = getCurrentSlot();

    if (loading) {
      return (
        <div>
          <div className="card-header" style={{ marginBottom: 'var(--space-4)' }}>
            <h3 className="card-title">Today's Schedule</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
            {[1, 2, 3].map(i => (
              <div key={i} className="skeleton skeleton-card" />
            ))}
          </div>
        </div>
      );
    }

    // Assign each dose to a slot based on scheduled_at time or slot field
    function assignSlot(dose) {
      if (dose.slot && SLOTS.some(s => s.key === dose.slot)) return dose.slot;
      if (!dose.scheduled_at) return 'morning';
      const [hh] = dose.scheduled_at.split(':').map(Number);
      if (hh >= 5  && hh < 12) return 'morning';
      if (hh >= 12 && hh < 17) return 'afternoon';
      if (hh >= 17 && hh < 21) return 'evening';
      return 'night';
    }

    const grouped = {};
    for (const slot of SLOTS) grouped[slot.key] = [];
    for (const dose of doses) {
      const s = assignSlot(dose);
      if (grouped[s]) grouped[s].push(dose);
    }

    function handleToggle(dose) {
      const taken = isTaken(dose);
      if (taken) {
        // Unmark: remove from markedDoses, add to unmarkedDoses
        setMarkedDoses(prev => { const n = { ...prev }; delete n[dose.id]; return n; });
        setUnmarkedDoses(prev => new Set([...prev, dose.id]));
        if (onUnmarkTaken) onUnmarkTaken(dose.id);
      } else {
        // Mark taken
        const now = new Date();
        const timeStr = `${String(now.getHours()).padStart(2,'0')}:${String(now.getMinutes()).padStart(2,'0')}`;
        setMarkedDoses(prev => ({ ...prev, [dose.id]: timeStr }));
        setUnmarkedDoses(prev => { const n = new Set(prev); n.delete(dose.id); return n; });
        if (onMarkTaken) onMarkTaken(dose.id, dose.medication_id, now.toISOString());
      }
    }

    function isTaken(dose) {
      if (unmarkedDoses.has(dose.id)) return false;
      return dose.taken || !!markedDoses[dose.id];
    }

    function takenTime(dose) {
      return markedDoses[dose.id] || dose.taken_at || '';
    }

    const totalDoses = doses.length;
    const takenCount = doses.filter(d => isTaken(d)).length;

    return (
      <div>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 'var(--space-4)' }}>
          <h3 className="card-title">Today's Schedule</h3>
          <span className="badge badge-success" aria-live="polite">
            {takenCount}/{totalDoses} taken
          </span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
          {SLOTS.map(slot => {
            const slotDoses = grouped[slot.key];
            const isCurrent = slot.key === currentSlot;
            const takenInSlot = slotDoses.filter(d => isTaken(d)).length;

            return (
              <div
                key={slot.key}
                className={`dose-slot${isCurrent ? ' current' : ''}`}
                aria-label={`${slot.label} medications`}
              >
                <div className="dose-slot-header">
                  <span className="dose-slot-icon" aria-hidden="true">{slot.icon}</span>
                  <div className="dose-slot-info">
                    <div className="dose-slot-label">
                      {slot.label}
                      {isCurrent && (
                        <span style={{
                          marginLeft: 'var(--space-2)',
                          fontSize: 'var(--font-size-xs)',
                          fontWeight: 'var(--font-weight-semibold)',
                          color: 'var(--color-sage)',
                          textTransform: 'uppercase',
                          letterSpacing: '0.06em'
                        }}>
                          current
                        </span>
                      )}
                    </div>
                    <div className="dose-slot-time">{slot.range}</div>
                  </div>
                  {slotDoses.length > 0 && (
                    <span className="dose-slot-count" aria-hidden="true">
                      {takenInSlot}/{slotDoses.length}
                    </span>
                  )}
                </div>

                {slotDoses.length === 0 ? (
                  <div className="dose-slot-empty">No medications scheduled</div>
                ) : (
                  <div className="dose-slot-body">
                    {slotDoses.map(dose => {
                      const taken = isTaken(dose);
                      const tTime = takenTime(dose);

                      return (
                        <button
                          key={dose.id}
                          className={`dose-pill${taken ? ' taken' : ''}`}
                          onClick={() => handleToggle(dose)}
                          aria-label={taken
                            ? `${dose.medication_name} taken at ${formatTime(tTime)} — click to unmark`
                            : `Mark ${dose.medication_name} as taken`
                          }
                          aria-pressed={taken}
                          title={taken ? 'Click to unmark' : 'Click to mark as taken'}
                        >
                          <div className="dose-pill-left">
                            <div className="dose-pill-indicator" aria-hidden="true">
                              {taken ? '✓' : ''}
                            </div>
                            <div>
                              <div className="dose-pill-name">{dose.medication_name}</div>
                              {dose.strength && (
                                <div className="dose-pill-strength">{dose.strength}</div>
                              )}
                            </div>
                          </div>

                          <div className="dose-pill-time">
                            {taken
                              ? `Taken ${formatTime(tTime)}`
                              : formatTime(dose.scheduled_at)
                            }
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  window.DoseTimeline = DoseTimeline;
})();
