/* app.js — MediMinder main application */

(function () {
  'use strict';

  const { useState, useEffect, useCallback, useRef } = React;

  // ── Font size map ──────────────────────────────────────────
  const FONT_SIZES = { small: '16px', medium: '17px', large: '20px' };

  // ── Nav items ──────────────────────────────────────────────
  const NAV_ITEMS = [
    { hash: '#/dashboard',    label: 'Dashboard',    icon: '🏠' },
    { hash: '#/medications',  label: 'Medications',  icon: '💊' },
    { hash: '#/symptoms',     label: 'Symptoms',     icon: '🩺' },
    { hash: '#/interactions', label: 'Interactions', icon: '⚡' },
    { hash: '#/chat',         label: 'Chat',         icon: '💬' },
    { hash: '#/appointment',  label: 'Appointment',  icon: '📋' },
    { hash: '#/settings',     label: 'Settings',     icon: '⚙️' },
  ];

  // ── Hash → page key ────────────────────────────────────────
  function hashToPage(hash) {
    const map = {
      '#/dashboard':    'dashboard',
      '#/medications':  'medications',
      '#/symptoms':     'symptoms',
      '#/interactions': 'interactions',
      '#/chat':         'chat',
      '#/appointment':  'appointment',
      '#/settings':     'settings',
    };
    return map[hash] || 'dashboard';
  }

  // ── Error Boundary ─────────────────────────────────────────
  class ErrorBoundary extends React.Component {
    constructor(props) {
      super(props);
      this.state = { hasError: false, error: null };
    }
    static getDerivedStateFromError(error) {
      return { hasError: true, error };
    }
    componentDidCatch(error, info) {
      console.error('[MediMinder] Uncaught error:', error, info);
    }
    render() {
      if (this.state.hasError) {
        return (
          <div className="error-page">
            <div className="error-page-icon" aria-hidden="true">💔</div>
            <h1 className="error-page-title">Something went wrong</h1>
            <p className="error-page-message">
              {this.state.error?.message || 'An unexpected error occurred.'}
            </p>
            <button
              className="btn btn-primary"
              onClick={() => {
                this.setState({ hasError: false, error: null });
                window.location.hash = '#/dashboard';
              }}
            >
              Return to Dashboard
            </button>
          </div>
        );
      }
      return this.props.children;
    }
  }

  // ── Sidebar ────────────────────────────────────────────────
  function Sidebar({ currentPage, criticalCount, onNavigate }) {
    return (
      <nav className="sidebar" aria-label="Main navigation">
        <div className="sidebar-header">
          <div className="sidebar-logo">
            <div className="sidebar-logo-icon" aria-hidden="true">💊</div>
            <span className="sidebar-logo-text">MediMinder</span>
          </div>
        </div>

        <div className="sidebar-nav">
          <div className="sidebar-nav-section">Navigation</div>
          {NAV_ITEMS.map(item => {
            const page = hashToPage(item.hash);
            const isActive = currentPage === page;
            const showBadge = item.hash === '#/interactions' && criticalCount > 0;
            return (
              <button
                key={item.hash}
                className={`nav-item${isActive ? ' active' : ''}`}
                onClick={() => onNavigate(item.hash)}
                aria-label={item.label}
                aria-current={isActive ? 'page' : undefined}
              >
                <span className="nav-item-icon" aria-hidden="true">{item.icon}</span>
                <span className="nav-item-label">{item.label}</span>
                {showBadge && (
                  <span className="nav-item-badge" aria-label={`${criticalCount} critical`}>
                    {criticalCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </nav>
    );
  }

  // ── Bottom Nav ─────────────────────────────────────────────
  const BOTTOM_NAV_ITEMS = [
    { hash: '#/dashboard',    label: 'Home',    icon: '🏠' },
    { hash: '#/medications',  label: 'Meds',    icon: '💊' },
    { hash: '#/symptoms',     label: 'Symptoms',icon: '🩺' },
    { hash: '#/chat',         label: 'Chat',    icon: '💬' },
    { hash: '#/settings',     label: 'Settings',icon: '⚙️' },
  ];

  function BottomNav({ currentPage, onNavigate }) {
    return (
      <nav className="bottom-nav" aria-label="Mobile navigation">
        <div className="bottom-nav-inner">
          {BOTTOM_NAV_ITEMS.map(item => {
            const page = hashToPage(item.hash);
            const isActive = currentPage === page;
            return (
              <button
                key={item.hash}
                className={`bottom-nav-item${isActive ? ' active' : ''}`}
                onClick={() => onNavigate(item.hash)}
                aria-label={item.label}
                aria-current={isActive ? 'page' : undefined}
              >
                <span className="bottom-nav-icon" aria-hidden="true">{item.icon}</span>
                <span className="bottom-nav-label">{item.label}</span>
              </button>
            );
          })}
        </div>
      </nav>
    );
  }

  // ── Top Bar (mobile) ───────────────────────────────────────
  function TopBar({ currentPage, theme, onThemeToggle }) {
    const item = NAV_ITEMS.find(n => hashToPage(n.hash) === currentPage) || NAV_ITEMS[0];
    return (
      <header className="top-bar" role="banner">
        <div className="top-bar-logo">
          <span aria-hidden="true">💊</span>
          <span>MediMinder</span>
        </div>
        <div className="top-bar-actions">
          <button
            className="btn btn-icon"
            onClick={onThemeToggle}
            aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
            style={{ background: 'rgba(255,255,255,0.15)', color: '#fff' }}
          >
            {theme === 'dark' ? '☀️' : '🌙'}
          </button>
        </div>
      </header>
    );
  }

  // ── Page Wrapper ───────────────────────────────────────────
  function PageWrapper({ children }) {
    return (
      <main className="page-container" role="main">
        {children}
      </main>
    );
  }

  // ── Schedule page stub ─────────────────────────────────────
  function SchedulePage({ doses, onMarkDose, loading }) {
    return (
      <div className="page-fade-in">
        <div style={{ marginBottom: 'var(--space-6)' }}>
          <h2 className="page-title">Schedule</h2>
          <p className="page-subtitle">Your full medication timeline</p>
        </div>
        <div className="card">
          <DoseTimeline doses={doses} onMarkTaken={onMarkDose} loading={loading} />
        </div>
      </div>
    );
  }

  // ── Main App ───────────────────────────────────────────────
  function App() {
    const api = window.__api;

    // ── State ────────────────────────────────────────────────
    const [currentPage, setCurrentPage] = React.useState(() => hashToPage(window.location.hash || '#/dashboard'));
    const [theme, setTheme] = React.useState(() => localStorage.getItem('mm_theme') || 'system');
    const [fontSize, setFontSize] = React.useState(() => localStorage.getItem('mm_fontSize') || 'medium');

    const [medications,  setMedications]  = React.useState([]);
    const [doses,        setDoses]        = React.useState([]);
    const [interactions, setInteractions] = React.useState([]);
    const [symptoms,     setSymptoms]     = React.useState([]);
    const [adherence,    setAdherence]    = React.useState(null);
    const [isDemoMode,   setIsDemoMode]   = React.useState(false);

    const [loadingMeds,    setLoadingMeds]    = React.useState(true);
    const [loadingDoses,   setLoadingDoses]   = React.useState(true);
    const [loadingSymptoms,setLoadingSymptoms]= React.useState(true);
    const [loadingInt,     setLoadingInt]     = React.useState(true);
    const [loadingAdh,     setLoadingAdh]     = React.useState(true);
    const [interactionsRead, setInteractionsRead] = React.useState(false);

    const sessionId = React.useRef('session_' + Date.now()).current;

    // ── Routing ──────────────────────────────────────────────
    React.useEffect(() => {
      function onHashChange() {
        setCurrentPage(hashToPage(window.location.hash));
      }
      window.addEventListener('hashchange', onHashChange);
      if (!window.location.hash || window.location.hash === '#') {
        window.location.hash = '#/dashboard';
      }
      return () => window.removeEventListener('hashchange', onHashChange);
    }, []);

    function navigate(hash) {
      window.location.hash = hash;
    }

    // ── Theme application ────────────────────────────────────
    React.useEffect(() => {
      const root = document.documentElement;
      root.classList.remove('theme-light', 'theme-dark');
      if (theme === 'light') root.classList.add('theme-light');
      if (theme === 'dark')  root.classList.add('theme-dark');
      localStorage.setItem('mm_theme', theme);
    }, [theme]);

    // ── Font size application ─────────────────────────────────
    React.useEffect(() => {
      document.documentElement.style.setProperty('--font-size-base', FONT_SIZES[fontSize] || '17px');
      localStorage.setItem('mm_fontSize', fontSize);
    }, [fontSize]);

    // ── Data loading ──────────────────────────────────────────
    React.useEffect(() => {
      let cancelled = false;

      async function loadAll() {
        // Load in parallel, each independently
        const loadMeds = api.getMedications()
          .then(data => { if (!cancelled) setMedications(data); })
          .catch(err => console.error('loadMeds:', err))
          .finally(() => { if (!cancelled) setLoadingMeds(false); });

        const loadDoses = api.getTodaySchedule()
          .then(data => { if (!cancelled) setDoses(data.doses || []); })
          .catch(err => console.error('loadDoses:', err))
          .finally(() => { if (!cancelled) setLoadingDoses(false); });

        const loadSymptoms = api.getSymptoms(30)
          .then(data => { if (!cancelled) setSymptoms(data); })
          .catch(err => console.error('loadSymptoms:', err))
          .finally(() => { if (!cancelled) setLoadingSymptoms(false); });

        const loadInteractions = api.getInteractions()
          .then(data => { if (!cancelled) setInteractions(data); })
          .catch(err => console.error('loadInteractions:', err))
          .finally(() => { if (!cancelled) setLoadingInt(false); });

        const loadAdherence = api.getAdherence(7)
          .then(data => { if (!cancelled) setAdherence(data); })
          .catch(err => console.error('loadAdherence:', err))
          .finally(() => { if (!cancelled) setLoadingAdh(false); });

        await Promise.all([loadMeds, loadDoses, loadSymptoms, loadInteractions, loadAdherence]);

        if (!cancelled && api.isDemo) setIsDemoMode(true);
      }

      loadAll();
      return () => { cancelled = true; };
    }, []);

    // Periodic demo mode check
    React.useEffect(() => {
      const t = setInterval(() => {
        if (api.isDemo && !isDemoMode) setIsDemoMode(true);
      }, 1000);
      return () => clearInterval(t);
    }, [isDemoMode]);

    // ── Event handlers ────────────────────────────────────────
    async function handleMarkDose(doseId, medId, takenAt) {
      try {
        await api.logDose(doseId, medId, takenAt);
        setDoses(prev => prev.map(d =>
          d.id === doseId
            ? { ...d, taken: true, taken_at: new Date().toTimeString().slice(0,5) }
            : d
        ));
      } catch (err) {
        console.error('handleMarkDose:', err);
      }
    }

    async function handleAddMedication(data) {
      const newMed = await api.addMedication(data);
      setMedications(prev => [...prev, newMed]);
    }

    async function handleDeleteMedication(id) {
      await api.deleteMedication(id);
      setMedications(prev => prev.filter(m => m.id !== id));
    }

    async function handleLogSymptom(data) {
      const newSymptom = await api.logSymptom(data);
      setSymptoms(prev => [newSymptom, ...prev]);
    }

    function handleThemeChange(val) { setTheme(val); }
    function handleThemeToggle() {
      setTheme(t => t === 'dark' ? 'light' : 'dark');
    }
    function handleFontSizeChange(val) { setFontSize(val); }

    // ── Page rendering ────────────────────────────────────────
    function renderPage() {
      switch (currentPage) {
        case 'dashboard':
          return (
            <Dashboard
              medications={medications}
              doses={doses}
              interactions={interactions}
              adherence={adherence}
              onMarkDose={handleMarkDose}
              loading={loadingMeds || loadingDoses || loadingAdh}
            />
          );

        case 'medications':
          return (
            <MedicationList
              medications={medications}
              onAdd={handleAddMedication}
              onDelete={handleDeleteMedication}
              loading={loadingMeds}
            />
          );

        case 'symptoms':
          return (
            <SymptomLogger
              symptoms={symptoms}
              onLog={handleLogSymptom}
              loading={loadingSymptoms}
            />
          );

        case 'interactions':
          if (!interactionsRead) setInteractionsRead(true);
          return (
            <div className="page-fade-in">
              <div style={{ marginBottom: 'var(--space-6)' }}>
                <h2 className="page-title">Drug Interactions</h2>
                <p className="page-subtitle">Potential interactions among your medications</p>
              </div>
              <InteractionPanel interactions={interactions} loading={loadingInt} />
            </div>
          );

        case 'chat':
          return <ChatPanel sessionId={sessionId} />;

        case 'appointment':
          return (
            <AppointmentSummary
              medications={medications}
              symptoms={symptoms}
              adherence={adherence}
            />
          );

        case 'settings':
          return (
            <Settings
              theme={theme}
              fontSize={fontSize}
              onThemeChange={handleThemeChange}
              onFontSizeChange={handleFontSizeChange}
            />
          );

        default:
          return (
            <div className="error-page">
              <div className="error-page-icon" aria-hidden="true">🗺️</div>
              <h1 className="error-page-title">Page not found</h1>
              <button className="btn btn-primary" onClick={() => navigate('#/dashboard')}>
                Go to Dashboard
              </button>
            </div>
          );
      }
    }

    const criticalCount = interactionsRead ? 0 : interactions.filter(i => i.severity === 'critical').length;

    return (
      <ErrorBoundary>
        <div className="app-shell">
          {/* Sidebar (desktop) */}
          <Sidebar
            currentPage={currentPage}
            criticalCount={criticalCount}
            onNavigate={navigate}
          />

          {/* Main */}
          <div className="main-content">
            {/* Demo banner */}
            {isDemoMode && (
              <div className="demo-banner" role="status" aria-live="polite">
                <span className="demo-banner-icon" aria-hidden="true">🔔</span>
                <strong>Demo Mode</strong> — Backend not connected. Showing sample data.
              </div>
            )}

            {/* Top bar (mobile) */}
            <TopBar
              currentPage={currentPage}
              theme={theme}
              onThemeToggle={handleThemeToggle}
            />

            {/* Page content */}
            <PageWrapper>
              <ErrorBoundary>
                {renderPage()}
              </ErrorBoundary>
            </PageWrapper>

            {/* Bottom nav (mobile) */}
            <BottomNav currentPage={currentPage} onNavigate={navigate} />
          </div>
        </div>
      </ErrorBoundary>
    );
  }

  // ── Mount ──────────────────────────────────────────────────
  window.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('root');
    if (!root) {
      console.error('[MediMinder] #root element not found');
      return;
    }
    // Wait for API to be available
    if (!window.__api) {
      console.error('[MediMinder] window.__api not set — ensure api.js loaded as a module');
      return;
    }
    ReactDOM.createRoot(root).render(
      React.createElement(App)
    );
  });
})();
