/* SymptomLogger.js — Log and view symptom history */

(function () {
  'use strict';

  function timeAgo(isoStr) {
    try {
      const diff = Date.now() - new Date(isoStr).getTime();
      const mins  = Math.floor(diff / 60000);
      const hours = Math.floor(diff / 3600000);
      const days  = Math.floor(diff / 86400000);
      if (mins < 1)   return 'just now';
      if (mins < 60)  return `${mins}m ago`;
      if (hours < 24) return `${hours}h ago`;
      if (days === 1) return 'yesterday';
      return `${days} days ago`;
    } catch {
      return '';
    }
  }

  function detectPatterns(symptoms) {
    const counts = {};
    for (const s of symptoms) {
      const key = s.symptom_name?.toLowerCase().trim() || '';
      if (key) counts[key] = (counts[key] || 0) + 1;
    }
    return Object.entries(counts)
      .filter(([, c]) => c >= 3)
      .map(([name, count]) => ({ name, count }));
  }

  function SymptomLogger({ symptoms = [], onLog, loading = false }) {
    const [form, setForm] = React.useState({ symptom_name: '', severity: 'mild', notes: '' });
    const [errors, setErrors] = React.useState({});
    const [submitting, setSubmitting] = React.useState(false);
    const [submitted, setSubmitted] = React.useState(false);

    const patterns = detectPatterns(symptoms);

    function validate() {
      const e = {};
      if (!form.symptom_name.trim()) e.symptom_name = 'Please enter a symptom name';
      return e;
    }

    async function handleSubmit(ev) {
      ev.preventDefault();
      const e = validate();
      if (Object.keys(e).length) { setErrors(e); return; }
      setSubmitting(true);
      try {
        await onLog({ ...form });
        setForm({ symptom_name: '', severity: 'mild', notes: '' });
        setErrors({});
        setSubmitted(true);
        setTimeout(() => setSubmitted(false), 3000);
      } catch (err) {
        console.error('Failed to log symptom:', err);
      } finally {
        setSubmitting(false);
      }
    }

    function setSeverity(val) {
      setForm(f => ({ ...f, severity: val }));
    }

    return (
      <div className="page-fade-in">
        <div style={{ marginBottom: 'var(--space-6)' }}>
          <h2 className="page-title">Symptom Log</h2>
          <p className="page-subtitle">Track how you're feeling alongside your medications</p>
        </div>

        {/* Pattern callouts */}
        {patterns.map(p => (
          <div key={p.name} className="pattern-callout" role="status">
            <span aria-hidden="true">📊</span>
            <span>
              <strong>Possible pattern:</strong> "{p.name}" has been logged {p.count} times recently.
              Consider mentioning this to your healthcare provider.
            </span>
          </div>
        ))}

        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(280px, 480px) 1fr', gap: 'var(--space-6)', alignItems: 'start' }}>
          {/* Log form */}
          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 'var(--space-5)' }}>Log a Symptom</h3>

            {submitted && (
              <div className="alert-banner success" role="status" style={{ marginBottom: 'var(--space-4)' }}>
                <span className="alert-banner-icon" aria-hidden="true">✅</span>
                <div className="alert-banner-content">
                  <div className="alert-banner-title">Symptom logged successfully</div>
                </div>
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate>
              <div className="form-group" style={{ marginBottom: 'var(--space-4)' }}>
                <label className="form-label required" htmlFor="symptom-name">Symptom</label>
                <input
                  id="symptom-name"
                  className={`input${errors.symptom_name ? ' error' : ''}`}
                  placeholder="e.g. Headache, nausea, dizziness…"
                  value={form.symptom_name}
                  onChange={e => {
                    setForm(f => ({ ...f, symptom_name: e.target.value }));
                    if (errors.symptom_name) setErrors(er => { const c = {...er}; delete c.symptom_name; return c; });
                  }}
                  aria-required="true"
                  aria-describedby={errors.symptom_name ? 'symptom-name-err' : undefined}
                />
                {errors.symptom_name && (
                  <span id="symptom-name-err" className="form-error" role="alert">⚠ {errors.symptom_name}</span>
                )}
              </div>

              <div className="form-group" style={{ marginBottom: 'var(--space-4)' }}>
                <label className="form-label" id="severity-label">Severity</label>
                <div className="severity-options" role="group" aria-labelledby="severity-label">
                  {['mild', 'moderate', 'severe'].map(val => (
                    <button
                      key={val}
                      type="button"
                      className={`severity-option${form.severity === val ? ' selected' : ''}`}
                      data-value={val}
                      onClick={() => setSeverity(val)}
                      aria-pressed={form.severity === val}
                      aria-label={`Severity: ${val}`}
                    >
                      {val === 'mild' ? '😐' : val === 'moderate' ? '😟' : '😣'}
                      <span style={{ textTransform: 'capitalize', marginLeft: 4 }}>{val}</span>
                    </button>
                  ))}
                </div>
              </div>

              <div className="form-group" style={{ marginBottom: 'var(--space-5)' }}>
                <label className="form-label" htmlFor="symptom-notes">Notes</label>
                <textarea
                  id="symptom-notes"
                  className="textarea"
                  placeholder="When did it start? Does anything make it better or worse?"
                  value={form.notes}
                  onChange={e => setForm(f => ({ ...f, notes: e.target.value }))}
                  style={{ minHeight: 88 }}
                />
              </div>

              <button
                type="submit"
                className="btn btn-primary"
                style={{ width: '100%' }}
                disabled={submitting}
                aria-busy={submitting}
              >
                {submitting ? 'Logging…' : '📝 Log Symptom'}
              </button>
            </form>
          </div>

          {/* Symptom history */}
          <div className="card">
            <div className="card-header">
              <h3 className="card-title">Recent Symptoms</h3>
              <span className="badge badge-neutral">{symptoms.length} entries</span>
            </div>

            {loading ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-3)' }}>
                {[1,2,3].map(i => (
                  <div key={i} className="symptom-item">
                    <div className="skeleton skeleton-circle" style={{ width: 12, height: 12, flexShrink: 0, marginTop: 6 }} />
                    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 6 }}>
                      <div className="skeleton skeleton-text" style={{ width: '50%' }} />
                      <div className="skeleton skeleton-text" style={{ width: '80%' }} />
                    </div>
                  </div>
                ))}
              </div>
            ) : symptoms.length === 0 ? (
              <div className="empty-state" style={{ padding: 'var(--space-8) var(--space-4)' }}>
                <div className="empty-state-icon" aria-hidden="true">🌿</div>
                <div className="empty-state-title">No symptoms logged</div>
                <p className="empty-state-desc">Use the form to log how you're feeling.</p>
              </div>
            ) : (
              <div>
                {symptoms.map(s => {
                  const sev = s.severity || 'mild';
                  const badgeCls = sev === 'severe' ? 'badge-critical' : sev === 'moderate' ? 'badge-warning' : 'badge-success';
                  return (
                    <div key={s.id} className="symptom-item">
                      <div className={`symptom-dot ${sev}`} aria-hidden="true" />
                      <div className="symptom-content">
                        <div className="symptom-name">{s.symptom_name}</div>
                        {s.notes && <div className="symptom-notes">{s.notes}</div>}
                        <div className="symptom-meta">
                          <span className={`badge ${badgeCls}`}>{sev}</span>
                          <span className="symptom-time">{timeAgo(s.logged_at)}</span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  window.SymptomLogger = SymptomLogger;
})();
