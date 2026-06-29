/* AppointmentSummary.js — Generate printable appointment summary */

(function () {
  'use strict';

  const FREQ_DOSES = {
    once_daily: 1, twice_daily: 2, three_times_daily: 3,
    four_times_daily: 4, every_other_day: 0.5, weekly: '1/week', as_needed: 'PRN',
  };

  function formatFreq(f) {
    const labels = {
      once_daily: 'Once daily', twice_daily: 'Twice daily',
      three_times_daily: '3x daily', four_times_daily: '4x daily',
      every_other_day: 'Every other day', weekly: 'Weekly', as_needed: 'As needed',
    };
    return labels[f] || f || '—';
  }

  function timeAgo(isoStr) {
    try {
      const days = Math.floor((Date.now() - new Date(isoStr).getTime()) / 86400000);
      if (days === 0) return 'Today';
      if (days === 1) return 'Yesterday';
      return `${days} days ago`;
    } catch { return ''; }
  }

  function SummaryPreview({ summary, appointmentDate, doctorName, specialty }) {
    const generated = new Date(summary.generated_at || Date.now());
    const meds = Array.isArray(summary.medications)
      ? summary.medications
      : (summary.medications?.medications || []);
    const adherence = summary.adherence;
    const symptoms  = Array.isArray(summary.symptoms)
      ? summary.symptoms
      : (summary.symptoms?.symptoms || []);

    return (
      <div className="appointment-summary-preview" id="print-summary">
        {/* Header */}
        <div className="summary-header">
          <div className="summary-header-title">MediMinder — Appointment Summary</div>
          <div style={{ marginTop: 'var(--space-2)', color: 'var(--color-text-muted)', fontSize: 'var(--font-size-sm)' }}>
            {appointmentDate && <span>Appointment: {appointmentDate} · </span>}
            {doctorName && <span>{specialty ? `${specialty} — ` : ''}{doctorName} · </span>}
            Generated: {generated.toLocaleDateString()}
          </div>
        </div>

        {/* Medications */}
        <h2 className="summary-section-title">Current Medications</h2>
        {meds.length === 0 ? (
          <p style={{ color: 'var(--color-text-muted)' }}>No medications on file.</p>
        ) : (
          <table className="summary-table">
            <thead>
              <tr>
                <th>Medication</th>
                <th>Strength</th>
                <th>Frequency</th>
                <th>Pills on hand</th>
                <th>Prescriber</th>
              </tr>
            </thead>
            <tbody>
              {meds.map(m => (
                <tr key={m.id}>
                  <td><strong>{m.name}</strong></td>
                  <td>{m.strength || '—'}</td>
                  <td>{formatFreq(m.frequency)}</td>
                  <td>{m.current_pill_count ?? '—'}</td>
                  <td>{m.prescriber || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {/* Adherence */}
        {adherence && (
          <>
            <h2 className="summary-section-title">Medication Adherence</h2>
            <p style={{ marginBottom: 'var(--space-3)' }}>
              Overall adherence (past {adherence.period_days || 7} days):{' '}
              <strong style={{ fontSize: 'var(--font-size-lg)' }}>{adherence.overall_percentage}%</strong>
            </p>
            {adherence.by_medication?.length > 0 && (
              <table className="summary-table">
                <thead>
                  <tr><th>Medication</th><th>Adherence %</th></tr>
                </thead>
                <tbody>
                  {adherence.by_medication.map(m => (
                    <tr key={m.name}>
                      <td>{m.name}</td>
                      <td style={{ color: m.percentage < 60 ? 'var(--color-critical)' : m.percentage < 80 ? 'var(--color-warning)' : 'var(--color-success)' }}>
                        {m.percentage}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </>
        )}

        {/* Symptoms */}
        {symptoms.length > 0 && (
          <>
            <h2 className="summary-section-title">Reported Symptoms (Past 90 days)</h2>
            <table className="summary-table">
              <thead>
                <tr><th>Symptom</th><th>Severity</th><th>Notes</th><th>When</th></tr>
              </thead>
              <tbody>
                {symptoms.map(s => (
                  <tr key={s.id}>
                    <td>{s.symptom_name}</td>
                    <td style={{ textTransform: 'capitalize' }}>{s.severity}</td>
                    <td>{s.notes || '—'}</td>
                    <td>{timeAgo(s.logged_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}

        {/* Suggested questions */}
        <h2 className="summary-section-title">Suggested Topics for Your Doctor</h2>
        <ul style={{ paddingLeft: 'var(--space-6)', lineHeight: 'var(--line-height-relaxed)', color: 'var(--color-text)' }}>
          {meds.some(m => (m.current_pill_count || 0) < 14) && (
            <li>Request refills for medications running low</li>
          )}
          {adherence && adherence.overall_percentage < 80 && (
            <li>Discuss strategies for improving medication adherence</li>
          )}
          {symptoms.some(s => s.severity === 'severe') && (
            <li>Review severe symptoms that have been logged</li>
          )}
          <li>Review current medication list for any changes needed</li>
          <li>Ask about any new side effects or concerns</li>
          <li>Confirm whether lab work is needed</li>
        </ul>

        <div style={{ marginTop: 'var(--space-8)', paddingTop: 'var(--space-4)', borderTop: '1px solid var(--color-border)' }}>
          <p className="disclaimer">
            This summary was generated by MediMinder for informational purposes only. Always consult your healthcare provider before making any changes to your medications. Data is stored locally on your device.
          </p>
        </div>
      </div>
    );
  }

  function AppointmentSummary({ medications = [], symptoms = [], adherence = null }) {
    const [appointmentDate, setAppointmentDate] = React.useState('');
    const [doctorName, setDoctorName] = React.useState('');
    const [specialty, setSpecialty] = React.useState('');
    const [loading, setLoading] = React.useState(false);
    const [summary, setSummary] = React.useState(null);
    const [error, setError] = React.useState(null);

    async function handleGenerate(ev) {
      ev.preventDefault();
      setLoading(true);
      setError(null);
      setSummary(null);
      try {
        const data = await window.__api.getSummary();
        setSummary(data);
      } catch (err) {
        setError('Failed to generate summary. Please try again.');
        console.error(err);
      } finally {
        setLoading(false);
      }
    }

    function handlePrint() {
      window.print();
    }

    return (
      <div className="page-fade-in">
        <div style={{ marginBottom: 'var(--space-6)' }}>
          <h2 className="page-title">Appointment Summary</h2>
          <p className="page-subtitle">Generate a printable summary for your healthcare provider</p>
        </div>

        <div className="card" style={{ maxWidth: 640 }}>
          <h3 className="card-title" style={{ marginBottom: 'var(--space-5)' }}>Appointment Details</h3>

          <form onSubmit={handleGenerate}>
            <div className="form-row" style={{ marginBottom: 'var(--space-4)' }}>
              <div className="form-group">
                <label className="form-label" htmlFor="appt-date">Appointment Date</label>
                <input
                  id="appt-date"
                  type="date"
                  className="input"
                  value={appointmentDate}
                  onChange={e => setAppointmentDate(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="appt-specialty">Specialty</label>
                <input
                  id="appt-specialty"
                  className="input"
                  placeholder="e.g. Cardiology"
                  value={specialty}
                  onChange={e => setSpecialty(e.target.value)}
                />
              </div>
            </div>

            <div className="form-group" style={{ marginBottom: 'var(--space-5)' }}>
              <label className="form-label" htmlFor="appt-doctor">Doctor's Name</label>
              <input
                id="appt-doctor"
                className="input"
                placeholder="Dr. Jane Smith"
                value={doctorName}
                onChange={e => setDoctorName(e.target.value)}
              />
            </div>

            <div className="form-actions">
              <button
                type="submit"
                className="btn btn-primary"
                disabled={loading}
                aria-busy={loading}
              >
                {loading
                  ? <><span className="spinner spinner-sm" style={{ marginRight: 8 }} /> Generating…</>
                  : '📋 Generate Summary'
                }
              </button>
              {summary && (
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={handlePrint}
                  aria-label="Print appointment summary"
                >
                  🖨️ Print
                </button>
              )}
            </div>
          </form>
        </div>

        {error && (
          <div className="alert-banner critical" role="alert" style={{ marginTop: 'var(--space-4)', maxWidth: 640 }}>
            <span className="alert-banner-icon" aria-hidden="true">⚠️</span>
            <div className="alert-banner-content">
              <div className="alert-banner-message">{error}</div>
            </div>
          </div>
        )}

        {summary && (
          <SummaryPreview
            summary={summary}
            appointmentDate={appointmentDate}
            doctorName={doctorName}
            specialty={specialty}
          />
        )}
      </div>
    );
  }

  window.AppointmentSummary = AppointmentSummary;
})();
