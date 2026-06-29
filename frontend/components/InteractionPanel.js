/* InteractionPanel.js — Drug interaction display with expandable details */

(function () {
  'use strict';

  function InteractionCard({ interaction }) {
    const [expanded, setExpanded] = React.useState(false);

    const sev = interaction.severity || 'info';
    const badgeClass = {
      critical: 'badge-critical',
      warning:  'badge-warning',
      info:     'badge-info',
    }[sev] || 'badge-neutral';

    const icon = sev === 'critical' ? '⚠️' : sev === 'warning' ? '⚡' : 'ℹ️';
    const sevLabel = sev.charAt(0).toUpperCase() + sev.slice(1);

    return (
      <div className={`interaction-card ${sev}`} role="article">
        <div
          className="interaction-card-header"
          onClick={() => setExpanded(e => !e)}
          role="button"
          tabIndex={0}
          aria-expanded={expanded}
          aria-label={`${interaction.drug_a} and ${interaction.drug_b} interaction — ${sevLabel}. Click to ${expanded ? 'collapse' : 'expand'}`}
          onKeyDown={e => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), setExpanded(v => !v))}
        >
          <div className="interaction-card-title">
            <span aria-hidden="true">{icon}</span>
            <span>
              <strong>{interaction.drug_a}</strong>
              <span style={{ color: 'var(--color-text-muted)', margin: '0 6px' }}>+</span>
              <strong>{interaction.drug_b}</strong>
            </span>
            <span className={`badge ${badgeClass}`}>{sevLabel}</span>
          </div>
          <svg
            className={`interaction-chevron${expanded ? ' open' : ''}`}
            width="20" height="20" viewBox="0 0 24 24"
            fill="none" stroke="currentColor" strokeWidth="2"
            aria-hidden="true"
          >
            <path d="M6 9l6 6 6-6" />
          </svg>
        </div>

        <div className={`interaction-card-body${expanded ? '' : ' collapsed'}`} aria-hidden={!expanded}>
          <p style={{ margin: 'var(--space-4) 0 var(--space-3)' }}>{interaction.description}</p>
          {interaction.source && (
            <p style={{ fontSize: 'var(--font-size-xs)', color: 'var(--color-text-muted)', display: 'flex', alignItems: 'center', gap: 'var(--space-1)' }}>
              <span aria-hidden="true">📚</span>
              Source: {interaction.source}
            </p>
          )}
        </div>
      </div>
    );
  }

  function InteractionPanel({ interactions = [], loading = false }) {
    if (loading) {
      return (
        <div className="card">
          <div className="card-header" style={{ marginBottom: 'var(--space-4)' }}>
            <h3 className="card-title">Drug Interactions</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
            {[1, 2].map(i => <div key={i} className="skeleton" style={{ height: 64, borderRadius: 'var(--radius-xl)' }} />)}
          </div>
        </div>
      );
    }

    const critical = interactions.filter(i => i.severity === 'critical');
    const others   = interactions.filter(i => i.severity !== 'critical');
    // Sort: critical first
    const sorted = [...critical, ...others];

    return (
      <div className="card">
        <div className="card-header">
          <h3 className="card-title">⚡ Drug Interactions</h3>
          <div style={{ display: 'flex', gap: 'var(--space-2)' }}>
            {critical.length > 0 && (
              <span className="badge badge-critical" aria-label={`${critical.length} critical interaction${critical.length > 1 ? 's' : ''}`}>
                {critical.length} critical
              </span>
            )}
            {interactions.length > 0 && (
              <span className="badge badge-neutral">{interactions.length} total</span>
            )}
          </div>
        </div>

        {interactions.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon" aria-hidden="true">✅</div>
            <div className="empty-state-title">No interactions found</div>
            <p className="empty-state-desc">
              No known interactions detected among your current medications.
            </p>
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
            {sorted.map(interaction => (
              <InteractionCard key={interaction.id} interaction={interaction} />
            ))}
          </div>
        )}

        <div style={{ marginTop: 'var(--space-5)' }}>
          <p className="disclaimer">
            ⚕️ Always consult your pharmacist or healthcare provider before making any changes to your medications. This information is for reference only and does not constitute medical advice.
          </p>
        </div>
      </div>
    );
  }

  window.InteractionPanel = InteractionPanel;
})();
