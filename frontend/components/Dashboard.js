/* Dashboard.js — Main overview page */

(function () {
  'use strict';

  function StatCard({ icon, value, label, variant = '', loading = false }) {
    if (loading) {
      return (
        <div className="stat-card">
          <div className="skeleton skeleton-text" style={{ width: 32, height: 32, borderRadius: 'var(--radius-md)', marginBottom: 'var(--space-3)' }} />
          <div className="skeleton skeleton-text" style={{ width: '60%', height: '2em', marginBottom: 'var(--space-2)' }} />
          <div className="skeleton skeleton-text" style={{ width: '80%', height: '1em' }} />
        </div>
      );
    }
    return (
      <div className={`stat-card ${variant}`}>
        <div className="stat-card-icon" aria-hidden="true">{icon}</div>
        <div className="stat-card-value">{value}</div>
        <div className="stat-card-label">{label}</div>
      </div>
    );
  }

  function Dashboard({ medications = [], doses = [], interactions = [], adherence = null, onMarkDose, loading = false }) {
    const [interactionDismissed, setInteractionDismissed] = React.useState(false);


    const totalMeds   = medications.length;
    const takenToday  = doses.filter(d => d.taken).length;
    const missedToday = doses.filter(d => {
      if (d.taken) return false;
      // Only count as missed if the scheduled time has passed
      if (!d.scheduled_at) return false;
      const now   = new Date();
      const [hh, mm] = d.scheduled_at.split(':').map(Number);
      const schedTime = new Date(now);
      schedTime.setHours(hh, mm, 0, 0);
      return schedTime < now;
    }).length;
    const criticalInteractions = interactions.filter(i => i.severity === 'critical');
    const adherencePct = adherence?.overall_percentage ?? 0;

    return (
      <div className="page-fade-in">
        {/* Stat Cards */}
        <div className="stat-cards" style={{ marginBottom: 'var(--space-6)' }}>
          <StatCard
            loading={loading}
            icon="💊"
            value={totalMeds}
            label="Total Medications"
          />
          <StatCard
            loading={loading}
            icon="✅"
            value={takenToday}
            label="Taken Today"
            variant="success"
          />
          <StatCard
            loading={loading}
            icon="⏰"
            value={missedToday}
            label="Missed Today"
            variant={missedToday > 0 ? 'warning' : ''}
          />
          <StatCard
            loading={loading}
            icon="⚡"
            value={criticalInteractions.length}
            label="Critical Interactions"
            variant={criticalInteractions.length > 0 ? 'critical' : ''}
          />
        </div>

        {/* Critical interaction alert */}
        {!loading && criticalInteractions.length > 0 && !interactionDismissed && (
          <div style={{ marginBottom: 'var(--space-6)' }}>
            <div className="alert-banner critical" role="alert">
              <span className="alert-banner-icon" aria-hidden="true">⚠️</span>
              <div className="alert-banner-content">
                <div className="alert-banner-title">
                  Critical Drug Interaction{criticalInteractions.length > 1 ? 's' : ''} Detected
                </div>
                <div className="alert-banner-message">
                  {criticalInteractions.map(i => (
                    <span key={i.id} style={{ display: 'block' }}>
                      <strong>{i.drug_a}</strong> + <strong>{i.drug_b}</strong>: {i.description}
                    </span>
                  ))}
                </div>
              </div>
              <div style={{ display: 'flex', gap: 'var(--space-2)', flexShrink: 0 }}>
                <button
                  className="btn btn-sm btn-danger"
                  onClick={() => { window.location.hash = '#/interactions'; }}
                  aria-label="View all interactions"
                >
                  View Details
                </button>
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={() => setInteractionDismissed(true)}
                  aria-label="Dismiss interaction alert"
                  title="Dismiss"
                  style={{ padding: '0 var(--space-3)', fontWeight: 'var(--font-weight-bold)' }}
                >
                  ✕
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Main layout */}
        <div className="dashboard-layout">
          {/* Left column */}
          <div className="dashboard-main">
            {/* Adherence + Breakdown */}
            <div className="card">
              <div className="card-header">
                <div>
                  <h3 className="card-title">Adherence</h3>
                  <p className="card-subtitle">Past 7 days</p>
                </div>
                <button
                  className="btn btn-sm btn-secondary"
                  onClick={() => window.location.hash = '#/medications'}
                  aria-label="View all medications"
                >
                  View Meds
                </button>
              </div>

              {loading ? (
                <div style={{ display: 'flex', gap: 'var(--space-6)', alignItems: 'center', flexWrap: 'wrap' }}>
                  <div className="skeleton skeleton-circle" style={{ width: 160, height: 160, flexShrink: 0 }} />
                  <div style={{ flex: 1, minWidth: 200 }}>
                    {[1,2,3,4].map(i => (
                      <div key={i} className="adherence-item">
                        <div className="skeleton skeleton-text" style={{ width: 100, height: '1em' }} />
                        <div className="skeleton" style={{ flex: 1, height: 8, borderRadius: 'var(--radius-full)' }} />
                        <div className="skeleton skeleton-text" style={{ width: 38, height: '1em' }} />
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div style={{ display: 'flex', gap: 'var(--space-8)', alignItems: 'center', flexWrap: 'wrap' }}>
                  <AdherenceRing percentage={adherencePct} size={160} />

                  <div style={{ flex: 1, minWidth: 220 }}>
                    {(adherence?.by_medication || []).map(med => {
                      const cls = med.percentage >= 80 ? 'high' : med.percentage >= 60 ? 'medium' : 'low';
                      return (
                        <div key={med.name} className="adherence-item">
                          <span className="adherence-item-name" title={med.name}>{med.name}</span>
                          <div className="adherence-bar-track" aria-hidden="true">
                            <div
                              className={`adherence-bar-fill ${cls}`}
                              style={{ width: `${med.percentage}%` }}
                            />
                          </div>
                          <span className="adherence-item-pct" aria-label={`${med.percentage}%`}>
                            {med.percentage}%
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>

            {/* Dose Timeline */}
            <div className="card">
              <DoseTimeline
                doses={doses}
                onMarkTaken={(doseId, medId, takenAt) => onMarkDose && onMarkDose(doseId, medId, takenAt)}
                loading={loading}
              />
            </div>
          </div>

          {/* Right column / sidebar */}
          <div className="dashboard-sidebar">
            <RefillCountdown medications={loading ? [] : medications} />
          </div>
        </div>
      </div>
    );
  }

  window.Dashboard = Dashboard;
})();
