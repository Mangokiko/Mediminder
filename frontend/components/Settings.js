/* Settings.js — Theme, font size, caregiver, and app settings */

(function () {
  'use strict';

  const APP_VERSION = '1.0.0';

  function Settings({ theme, fontSize, onThemeChange, onFontSizeChange }) {
    const [caregiverName, setCaregiverName] = React.useState('');
    const [caregiverRelationship, setCaregiverRelationship] = React.useState('');
    const [alertEmail, setAlertEmail] = React.useState('');
    const [alertMissedDose, setAlertMissedDose] = React.useState(true);
    const [alertRefill, setAlertRefill] = React.useState(true);
    const [clearConfirm, setClearConfirm] = React.useState(false);
    const [cleared, setCleared] = React.useState(false);

    function handleClearDemo() {
      if (!clearConfirm) {
        setClearConfirm(true);
        return;
      }
      // Clear localStorage demo state
      try {
        Object.keys(localStorage).forEach(key => {
          if (key.startsWith('mediminder_')) localStorage.removeItem(key);
        });
      } catch {}
      setCleared(true);
      setClearConfirm(false);
      setTimeout(() => setCleared(false), 3000);
    }

    const THEME_OPTIONS = [
      { value: 'system', label: 'System', icon: '💻' },
      { value: 'light',  label: 'Light',  icon: '☀️' },
      { value: 'dark',   label: 'Dark',   icon: '🌙' },
    ];

    const FONT_OPTIONS = [
      { value: 'small',  label: 'Small',  size: '16px' },
      { value: 'medium', label: 'Medium', size: '17px' },
      { value: 'large',  label: 'Large',  size: '20px' },
    ];

    return (
      <div className="page-fade-in">
        <div style={{ marginBottom: 'var(--space-6)' }}>
          <h2 className="page-title">Settings</h2>
          <p className="page-subtitle">Customize your MediMinder experience</p>
        </div>

        {/* Appearance */}
        <section className="settings-section card">
          <h3 className="settings-section-title">Appearance</h3>

          <div className="settings-row">
            <div>
              <div className="settings-row-label">Theme</div>
              <div className="settings-row-desc">Choose your preferred color scheme</div>
            </div>
            <div className="theme-options" role="group" aria-label="Theme selection">
              {THEME_OPTIONS.map(opt => (
                <button
                  key={opt.value}
                  className={`theme-option${theme === opt.value ? ' active' : ''}`}
                  onClick={() => onThemeChange(opt.value)}
                  aria-pressed={theme === opt.value}
                  aria-label={`${opt.label} theme`}
                >
                  <span aria-hidden="true">{opt.icon}</span>
                  {opt.label}
                </button>
              ))}
            </div>
          </div>

          <div className="settings-row">
            <div>
              <div className="settings-row-label">Text Size</div>
              <div className="settings-row-desc">Adjust the base font size for readability</div>
            </div>
            <div className="font-size-options" role="group" aria-label="Font size selection">
              {FONT_OPTIONS.map(opt => (
                <button
                  key={opt.value}
                  className={`font-option${fontSize === opt.value ? ' active' : ''}`}
                  onClick={() => onFontSizeChange(opt.value)}
                  aria-pressed={fontSize === opt.value}
                  aria-label={`${opt.label} text size (${opt.size})`}
                  style={{ fontSize: opt.size === '20px' ? '20px' : opt.size === '15px' ? '13px' : undefined }}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* Caregiver */}
        <section className="settings-section card" style={{ marginTop: 'var(--space-5)' }}>
          <h3 className="settings-section-title">Caregiver Access</h3>
          <p style={{ fontSize: 'var(--font-size-sm)', color: 'var(--color-text-muted)', marginBottom: 'var(--space-4)' }}>
            Share your medication information with a trusted caregiver or family member.
          </p>

          <div className="form-row" style={{ marginBottom: 'var(--space-4)' }}>
            <div className="form-group">
              <label className="form-label" htmlFor="cg-name">Caregiver Name</label>
              <input
                id="cg-name"
                className="input"
                placeholder="Full name"
                value={caregiverName}
                onChange={e => setCaregiverName(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="cg-rel">Relationship</label>
              <select
                id="cg-rel"
                className="select"
                value={caregiverRelationship}
                onChange={e => setCaregiverRelationship(e.target.value)}
              >
                <option value="">Select…</option>
                <option value="spouse">Spouse / Partner</option>
                <option value="parent">Parent</option>
                <option value="child">Child</option>
                <option value="sibling">Sibling</option>
                <option value="friend">Friend</option>
                <option value="caregiver">Professional Caregiver</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>

          <div className="form-group" style={{ marginBottom: 'var(--space-5)' }}>
            <label className="form-label" htmlFor="cg-email">Alert Email</label>
            <input
              id="cg-email"
              type="email"
              className="input"
              placeholder="caregiver@example.com"
              value={alertEmail}
              onChange={e => setAlertEmail(e.target.value)}
            />
          </div>

          <div>
            <div className="settings-row" style={{ paddingTop: 0 }}>
              <div>
                <div className="settings-row-label">Missed Dose Alerts</div>
                <div className="settings-row-desc">Notify caregiver when a dose is missed</div>
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={alertMissedDose}
                  onChange={e => setAlertMissedDose(e.target.checked)}
                  style={{ width: 18, height: 18, cursor: 'pointer' }}
                  aria-label="Enable missed dose alerts for caregiver"
                />
                <span>{alertMissedDose ? 'Enabled' : 'Disabled'}</span>
              </label>
            </div>

            <div className="settings-row" style={{ paddingBottom: 0 }}>
              <div>
                <div className="settings-row-label">Refill Alerts</div>
                <div className="settings-row-desc">Notify caregiver when refills are needed</div>
              </div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={alertRefill}
                  onChange={e => setAlertRefill(e.target.checked)}
                  style={{ width: 18, height: 18, cursor: 'pointer' }}
                  aria-label="Enable refill alerts for caregiver"
                />
                <span>{alertRefill ? 'Enabled' : 'Disabled'}</span>
              </label>
            </div>
          </div>

          <button className="btn btn-secondary" style={{ marginTop: 'var(--space-5)' }} onClick={() => {}}>
            Save Caregiver Settings
          </button>
        </section>

        {/* About */}
        <section className="settings-section card" style={{ marginTop: 'var(--space-5)' }}>
          <h3 className="settings-section-title">About</h3>

          <div className="settings-row">
            <div className="settings-row-label">Version</div>
            <span className="badge badge-neutral">v{APP_VERSION}</span>
          </div>

          <div className="settings-row">
            <div>
              <div className="settings-row-label">Data Storage</div>
              <div className="settings-row-desc">All data stored locally on your device</div>
            </div>
            <span style={{ fontSize: 'var(--font-size-sm)', color: 'var(--color-text-muted)' }}>Local only</span>
          </div>

          <div className="settings-row" style={{ paddingBottom: 0 }}>
            <div>
              <div className="settings-row-label">Privacy</div>
              <div className="settings-row-desc">No data is sent to external servers without your consent</div>
            </div>
            <span style={{ fontSize: 22 }} aria-hidden="true">🔒</span>
          </div>
        </section>

        {/* Danger Zone */}
        <section className="settings-section" style={{ marginTop: 'var(--space-5)' }}>
          <div className="danger-zone">
            <h3 style={{ fontSize: 'var(--font-size-base)', fontWeight: 'var(--font-weight-bold)', color: 'var(--color-critical)', marginBottom: 'var(--space-3)' }}>
              ⚠️ Danger Zone
            </h3>

            {cleared && (
              <div className="alert-banner success" role="status" style={{ marginBottom: 'var(--space-4)' }}>
                <span className="alert-banner-icon" aria-hidden="true">✅</span>
                <div className="alert-banner-content">
                  <div className="alert-banner-title">Demo data cleared</div>
                </div>
              </div>
            )}

            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 'var(--space-3)' }}>
              <div>
                <div style={{ fontWeight: 'var(--font-weight-semibold)', color: 'var(--color-critical)' }}>Clear all demo data</div>
                <div style={{ fontSize: 'var(--font-size-sm)', color: 'var(--color-text-muted)', marginTop: 2 }}>
                  Removes all locally stored demo data. Cannot be undone.
                </div>
              </div>
              <button
                className={`btn ${clearConfirm ? 'btn-danger-filled' : 'btn-danger'}`}
                onClick={handleClearDemo}
                aria-label={clearConfirm ? 'Confirm clear all demo data' : 'Clear all demo data'}
              >
                {clearConfirm ? '⚠️ Confirm Clear' : 'Clear Demo Data'}
              </button>
            </div>

            {clearConfirm && (
              <div style={{ marginTop: 'var(--space-3)', fontSize: 'var(--font-size-sm)', color: 'var(--color-critical)' }}>
                Click the button again to confirm. This action cannot be undone.
                <button
                  className="btn btn-sm btn-secondary"
                  style={{ marginLeft: 'var(--space-3)' }}
                  onClick={() => setClearConfirm(false)}
                >
                  Cancel
                </button>
              </div>
            )}
          </div>
        </section>
      </div>
    );
  }

  window.Settings = Settings;
})();
