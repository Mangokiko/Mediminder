/* MedicationList.js — Medication management with add/delete */

(function () {
  'use strict';

  const FREQUENCY_OPTIONS = [
    { value: 'once_daily',        label: 'Once Daily'         },
    { value: 'twice_daily',       label: 'Twice Daily'        },
    { value: 'three_times_daily', label: 'Three Times Daily'  },
    { value: 'four_times_daily',  label: 'Four Times Daily'   },
    { value: 'every_other_day',   label: 'Every Other Day'    },
    { value: 'weekly',            label: 'Weekly'             },
    { value: 'as_needed',         label: 'As Needed'          },
  ];

  const FREQ_DOSES_PER_DAY = {
    once_daily: 1, twice_daily: 2, three_times_daily: 3,
    four_times_daily: 4, every_other_day: 0.5, weekly: 1/7, as_needed: 0,
  };

  const MED_ICONS = ['💊', '💉', '🩺', '🧴', '🫀', '🧬', '🩹', '💆'];
  function medIcon(name) {
    const code = (name || '').charCodeAt(0) % MED_ICONS.length;
    return MED_ICONS[code];
  }

  function daysSupply(med) {
    const dpd = FREQ_DOSES_PER_DAY[med.frequency] ?? 1;
    if (dpd === 0) return '∞';
    return Math.floor((med.current_pill_count || 0) / dpd);
  }

  function AddMedForm({ onAdd, onCancel }) {
    const [form, setForm] = React.useState({
      name: '', strength: '', frequency: 'once_daily',
      current_pill_count: '', prescriber: '', notes: '',
    });
    const [errors, setErrors] = React.useState({});
    const [submitting, setSubmitting] = React.useState(false);
    const nameRef = React.useRef(null);

    React.useEffect(() => {
      nameRef.current && nameRef.current.focus();
    }, []);

    function validate() {
      const e = {};
      if (!form.name.trim())     e.name = 'Medication name is required';
      if (!form.strength.trim()) e.strength = 'Strength is required';
      const count = parseInt(form.current_pill_count, 10);
      if (isNaN(count) || count < 0) e.current_pill_count = 'Enter a valid pill count (0 or more)';
      return e;
    }

    async function handleSubmit(ev) {
      ev.preventDefault();
      const e = validate();
      if (Object.keys(e).length) { setErrors(e); return; }
      setSubmitting(true);
      try {
        await onAdd({
          ...form,
          current_pill_count: parseInt(form.current_pill_count, 10) || 0,
          refill_alert_days: 7,
        });
      } finally {
        setSubmitting(false);
      }
    }

    function field(key) {
      return {
        value: form[key],
        onChange: e => {
          setForm(f => ({ ...f, [key]: e.target.value }));
          if (errors[key]) setErrors(er => { const c = {...er}; delete c[key]; return c; });
        },
      };
    }

    return (
      <div className="add-med-form" role="region" aria-label="Add new medication">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 'var(--space-5)' }}>
          <h3 className="add-med-form-title" style={{ marginBottom: 0 }}>Add Medication</h3>
          <button
            className="btn btn-sm btn-secondary btn-icon-sm"
            onClick={onCancel}
            aria-label="Cancel adding medication"
          >✕</button>
        </div>

        <form onSubmit={handleSubmit} noValidate>
          <div className="form-row" style={{ marginBottom: 'var(--space-4)' }}>
            <div className="form-group">
              <label className="form-label required" htmlFor="med-name">Medication Name</label>
              <input
                ref={nameRef}
                id="med-name"
                className={`input${errors.name ? ' error' : ''}`}
                placeholder="e.g. Lisinopril"
                {...field('name')}
                aria-required="true"
                aria-describedby={errors.name ? 'med-name-err' : undefined}
              />
              {errors.name && <span id="med-name-err" className="form-error" role="alert">⚠ {errors.name}</span>}
            </div>

            <div className="form-group">
              <label className="form-label required" htmlFor="med-strength">Strength</label>
              <input
                id="med-strength"
                className={`input${errors.strength ? ' error' : ''}`}
                placeholder="e.g. 10mg"
                {...field('strength')}
                aria-required="true"
                aria-describedby={errors.strength ? 'med-strength-err' : undefined}
              />
              {errors.strength && <span id="med-strength-err" className="form-error" role="alert">⚠ {errors.strength}</span>}
            </div>
          </div>

          <div className="form-row" style={{ marginBottom: 'var(--space-4)' }}>
            <div className="form-group">
              <label className="form-label" htmlFor="med-freq">Frequency</label>
              <select id="med-freq" className="select" {...field('frequency')}>
                {FREQUENCY_OPTIONS.map(o => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="med-count">Current Pill Count</label>
              <input
                id="med-count"
                type="number"
                min="0"
                className={`input${errors.current_pill_count ? ' error' : ''}`}
                placeholder="0"
                {...field('current_pill_count')}
                aria-describedby={errors.current_pill_count ? 'med-count-err' : undefined}
              />
              {errors.current_pill_count && <span id="med-count-err" className="form-error" role="alert">⚠ {errors.current_pill_count}</span>}
            </div>
          </div>

          <div className="form-group" style={{ marginBottom: 'var(--space-4)' }}>
            <label className="form-label" htmlFor="med-prescriber">Prescriber</label>
            <input
              id="med-prescriber"
              className="input"
              placeholder="Doctor's name"
              {...field('prescriber')}
            />
          </div>

          <div className="form-group" style={{ marginBottom: 'var(--space-5)' }}>
            <label className="form-label" htmlFor="med-notes">Notes</label>
            <textarea
              id="med-notes"
              className="textarea"
              placeholder="Take with food, special instructions..."
              style={{ minHeight: 72 }}
              {...field('notes')}
            />
          </div>

          <div className="form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
              aria-busy={submitting}
            >
              {submitting ? 'Adding…' : '+ Add Medication'}
            </button>
            <button type="button" className="btn btn-secondary" onClick={onCancel}>
              Cancel
            </button>
          </div>
        </form>
      </div>
    );
  }

  function MedCard({ med, onDelete }) {
    const [confirmDelete, setConfirmDelete] = React.useState(false);
    const [deleting, setDeleting] = React.useState(false);
    const supply = daysSupply(med);
    const supplyNum = typeof supply === 'number' ? supply : Infinity;

    let supplyBadge = 'badge-success';
    if (supplyNum < 7)       supplyBadge = 'badge-critical';
    else if (supplyNum < 14) supplyBadge = 'badge-warning';

    async function handleDelete() {
      setDeleting(true);
      try { await onDelete(med.id); }
      catch { setDeleting(false); setConfirmDelete(false); }
    }

    return (
      <div className="med-card" role="article" aria-label={`${med.name} ${med.strength || ''}`}>
        <div className="med-card-header">
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: 'var(--space-3)', flex: 1 }}>
            <div className="med-card-icon" aria-hidden="true">{medIcon(med.name)}</div>
            <div>
              <div className="med-card-name">{med.name}</div>
              {med.strength && <div className="med-card-strength">{med.strength}</div>}
            </div>
          </div>
          <span className={`badge ${med.status === 'active' ? 'badge-success' : 'badge-neutral'}`}>
            {med.status || 'active'}
          </span>
        </div>

        <div className="med-card-meta">
          <span className="badge badge-info">
            {FREQUENCY_OPTIONS.find(f => f.value === med.frequency)?.label || med.frequency}
          </span>
          {med.prescriber && (
            <span className="badge badge-neutral">Dr. {med.prescriber}</span>
          )}
        </div>

        <div className="med-card-stats">
          <div>
            <div className="med-stat-label">Pills remaining</div>
            <div className="med-stat-value">{med.current_pill_count ?? 0}</div>
          </div>
          <div>
            <div className="med-stat-label">Days supply</div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
              <div className="med-stat-value">{supply}</div>
              <span className={`badge ${supplyBadge}`}>
                {supplyNum < 7 ? 'Refill soon!' : supplyNum < 14 ? 'Low' : 'OK'}
              </span>
            </div>
          </div>
        </div>

        {med.notes && (
          <div style={{ marginTop: 'var(--space-3)', fontSize: 'var(--font-size-sm)', color: 'var(--color-text-muted)', fontStyle: 'italic' }}>
            📝 {med.notes}
          </div>
        )}

        {!confirmDelete ? (
          <div className="med-card-actions">
            <button
              className="btn btn-sm btn-danger"
              onClick={() => setConfirmDelete(true)}
              aria-label={`Delete ${med.name}`}
            >
              Delete
            </button>
          </div>
        ) : (
          <div className="confirm-delete">
            <span className="confirm-delete-text">
              ⚠️ Remove <strong>{med.name}</strong> from your list?
            </span>
            <button
              className="btn btn-sm btn-danger-filled"
              onClick={handleDelete}
              disabled={deleting}
              aria-label={`Confirm delete ${med.name}`}
            >
              {deleting ? '…' : 'Yes, delete'}
            </button>
            <button
              className="btn btn-sm btn-secondary"
              onClick={() => setConfirmDelete(false)}
              aria-label="Cancel delete"
            >
              Cancel
            </button>
          </div>
        )}
      </div>
    );
  }

  function MedicationList({ medications = [], onAdd, onDelete, loading = false }) {
    const [showForm, setShowForm] = React.useState(false);

    async function handleAdd(data) {
      await onAdd(data);
      setShowForm(false);
    }

    if (loading) {
      return (
        <div className="page-fade-in">
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 'var(--space-6)' }}>
            <div className="skeleton skeleton-title" />
            <div className="skeleton" style={{ width: 160, height: 'var(--tap-target)', borderRadius: 'var(--radius-lg)' }} />
          </div>
          <div className="grid grid-auto">
            {[1,2,3,4].map(i => <div key={i} className="skeleton skeleton-card" style={{ height: 200 }} />)}
          </div>
        </div>
      );
    }

    return (
      <div className="page-fade-in">
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 'var(--space-6)', flexWrap: 'wrap', gap: 'var(--space-3)' }}>
          <div>
            <h2 className="page-title">Medications</h2>
            <p className="page-subtitle">{medications.length} medication{medications.length !== 1 ? 's' : ''} in your list</p>
          </div>
          {!showForm && (
            <button
              className="btn btn-primary"
              onClick={() => setShowForm(true)}
              aria-label="Add new medication"
            >
              + Add Medication
            </button>
          )}
        </div>

        {showForm && (
          <AddMedForm onAdd={handleAdd} onCancel={() => setShowForm(false)} />
        )}

        {medications.length === 0 && !showForm ? (
          <div className="card">
            <div className="empty-state">
              <div className="empty-state-icon" aria-hidden="true">💊</div>
              <div className="empty-state-title">No medications yet</div>
              <p className="empty-state-desc">
                Add your first medication to start tracking your doses and refills.
              </p>
              <button className="btn btn-primary" style={{ marginTop: 'var(--space-4)' }} onClick={() => setShowForm(true)}>
                + Add Medication
              </button>
            </div>
          </div>
        ) : (
          <div className="grid grid-auto">
            {medications.map(med => (
              <MedCard key={med.id} med={med} onDelete={onDelete} />
            ))}
          </div>
        )}
      </div>
    );
  }

  window.MedicationList = MedicationList;
})();
