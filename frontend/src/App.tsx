import React, { useCallback, useEffect, useState } from 'react';
import { onAuthStateChanged, User } from 'firebase/auth';
import {
  LayoutDashboard, Users, BookOpen, IndianRupee, FileSpreadsheet,
  ShieldCheck, History, LogOut, Menu, X, CheckCircle2, AlertCircle,
  ExternalLink, Receipt, BarChart3, Lock, Building2,
} from 'lucide-react';
import {
  auth, ensureLocalhostOrigin, isEmbeddedFrame, signInWithGooglePopup, signOutUser,
} from './firebase';
import { apiRequest, setActiveSchoolId } from './api';
import { AcademicTerm, School, UserProfile } from './types';
import { GoogleIcon } from './components/GoogleIcon';
import { DashboardPage } from './pages/DashboardPage';
import { StudentsPage } from './pages/StudentsPage';
import { CoursesPage } from './pages/CoursesPage';
import { FeesPage } from './pages/FeesPage';
import { ReportsPage } from './pages/ReportsPage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { RolesPage } from './pages/RolesPage';
import { SchoolsPage } from './pages/SchoolsPage';

type PageKey = 'dashboard' | 'schools' | 'students' | 'courses' | 'fees' | 'reports' | 'audit' | 'roles';

interface ToastItem {
  id: number;
  msg: string;
  type: 'success' | 'error';
}

const PAGE_TITLES: Record<PageKey, string> = {
  dashboard: 'Overview',
  schools: 'Schools & School IDs',
  students: 'Student Directory',
  courses: 'Classes & Enrollments',
  fees: 'Fee Invoices & Receipts',
  reports: 'Reports & Export',
  audit: 'Audit Log',
  roles: 'Team & School Access',
};

export default function App() {
  const [fbUser, setFbUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [schools, setSchools] = useState<School[]>([]);
  const [activeSchoolId, setActiveSchoolState] = useState<string>('');
  const [authReady, setAuthReady] = useState(false);
  const [signingIn, setSigningIn] = useState(false);
  const [authError, setAuthError] = useState('');
  const [popupFallbackUrl, setPopupFallbackUrl] = useState('');
  const [page, setPage] = useState<PageKey>('dashboard');
  const [selectedTerm, setSelectedTerm] = useState('');
  const [terms, setTerms] = useState<AcademicTerm[]>([]);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const notify = useCallback((msg: string, type: 'success' | 'error' = 'success') => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, msg, type }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3600);
  }, []);

  const loadTerms = useCallback(async (schoolId: string) => {
    setActiveSchoolId(schoolId);
    try {
      const trm = await apiRequest<AcademicTerm[]>('/api/terms');
      setTerms(trm);
      setSelectedTerm('');
    } catch {
      setTerms([]);
    }
  }, []);

  const refreshSchools = useCallback(
    async (preferId?: string) => {
      const list = await apiRequest<School[]>('/api/schools');
      setSchools(list);
      const saved = window.localStorage.getItem('edupal_school_id') || '';
      const target =
        (preferId && list.find((s) => s.id === preferId)?.id) ||
        (saved && list.find((s) => s.id === saved)?.id) ||
        list[0]?.id ||
        '';
      if (target) {
        setActiveSchoolState(target);
        setActiveSchoolId(target);
        window.localStorage.setItem('edupal_school_id', target);
        await loadTerms(target);
      }
    },
    [loadTerms]
  );

  useEffect(() => {
    ensureLocalhostOrigin();
    const unsub = onAuthStateChanged(auth, async (user) => {
      setFbUser(user);
      if (!user) {
        setProfile(null);
        setSchools([]);
        setActiveSchoolState('');
        setActiveSchoolId('');
        setTerms([]);
        setAuthReady(true);
        return;
      }
      try {
        const me = await apiRequest<UserProfile>('/api/me');
        setProfile(me);
        await refreshSchools();
        setAuthError('');
      } catch (err: unknown) {
        setAuthError(err instanceof Error ? err.message : 'Unable to load account profile.');
      } finally {
        setAuthReady(true);
      }
    });
    return () => unsub();
  }, [refreshSchools]);

  const handleSelectSchool = async (id: string) => {
    setActiveSchoolState(id);
    window.localStorage.setItem('edupal_school_id', id);
    await loadTerms(id);
    const chosen = schools.find((s) => s.id === id);
    if (chosen) notify(`Switched to ${chosen.name} (${chosen.schoolCode})`);
  };

  const handleSignIn = async () => {
    setSigningIn(true);
    setAuthError('');
    setPopupFallbackUrl('');
    try {
      await signInWithGooglePopup();
    } catch (err: unknown) {
      const code = (err as { code?: string })?.code || '';
      if (
        code === 'auth/popup-blocked' ||
        code === 'auth/popup-closed-by-user' ||
        code === 'auth/cancelled-popup-request' ||
        code === 'auth/unauthorized-domain' ||
        isEmbeddedFrame
      ) {
        setPopupFallbackUrl(window.location.href);
        setAuthError('Sign-in popup could not complete here. Open the app directly in your browser to sign in.');
      } else {
        setAuthError(err instanceof Error ? err.message : 'Google Sign-In failed.');
      }
    } finally {
      setSigningIn(false);
    }
  };

  const handleSignOut = async () => {
    await signOutUser();
    setPage('dashboard');
    setSelectedTerm('');
  };

  const activeSchool = schools.find((s) => s.id === activeSchoolId) || schools[0] || null;

  const navItems: { key: PageKey; label: string; icon: React.ReactNode; visible: boolean; section: string }[] = [
    { key: 'dashboard', label: 'Overview', icon: <LayoutDashboard size={17} strokeWidth={1.9} />, visible: true, section: 'School' },
    { key: 'students', label: 'Students', icon: <Users size={17} strokeWidth={1.9} />, visible: true, section: 'School' },
    { key: 'courses', label: 'Classes & Enrollments', icon: <BookOpen size={17} strokeWidth={1.9} />, visible: true, section: 'School' },
    { key: 'fees', label: 'Fee Invoices & Receipts', icon: <IndianRupee size={17} strokeWidth={1.9} />, visible: true, section: 'Billing' },
    { key: 'reports', label: 'Reports & Export', icon: <FileSpreadsheet size={17} strokeWidth={1.9} />, visible: true, section: 'Billing' },
    { key: 'schools', label: 'Schools & School IDs', icon: <Building2 size={17} strokeWidth={1.9} />, visible: true, section: 'Administration' },
    { key: 'audit', label: 'Audit Log', icon: <History size={17} strokeWidth={1.9} />, visible: profile?.role === 'admin' || profile?.role === 'owner' || profile?.role === 'accountant', section: 'Administration' },
    { key: 'roles', label: 'Team & Roles', icon: <ShieldCheck size={17} strokeWidth={1.9} />, visible: profile?.role === 'admin' || profile?.role === 'owner', section: 'Administration' },
  ];

  const initials = (profile?.displayName || fbUser?.email || 'U')
    .split(/\s+/)
    .map((s) => s[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="app-shell">
      <div
        className={`sidebar-scrim ${sidebarOpen ? 'open' : ''}`}
        onClick={() => setSidebarOpen(false)}
      />

      <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="brand">
          <div className="brand-mark" style={{ background: 'transparent', padding: 0, overflow: 'hidden' }}>
            <img src="/edupal-logo.jpg" alt="EduPal logo" style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block', borderRadius: 10 }} />
          </div>
          <div>
            <div className="brand-title">EduPal</div>
            <div className="brand-sub">Multi-School Fee Suite</div>
          </div>
          <button
            className="icon-btn-dark menu-toggle"
            style={{ marginLeft: 'auto', border: 0 }}
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X size={16} />
          </button>
        </div>

        {activeSchool && (
          <div className="sidebar-school-pill">
            <Building2 size={15} color="#5eead4" style={{ flexShrink: 0 }} />
            <div style={{ minWidth: 0 }}>
              <div className="sidebar-school-name">{activeSchool.name}</div>
              <div className="sidebar-school-code">{activeSchool.schoolCode}</div>
            </div>
          </div>
        )}

        <nav className="nav-section">
          {['School', 'Billing', 'Administration'].map((section) => {
            const items = navItems.filter((n) => n.section === section && n.visible);
            if (!items.length) return null;
            return (
              <div key={section}>
                <div className="nav-label">{section}</div>
                {items.map((item) => (
                  <button
                    key={item.key}
                    className={`nav-item ${page === item.key ? 'active' : ''}`}
                    onClick={() => {
                      setPage(item.key);
                      setSidebarOpen(false);
                    }}
                  >
                    {item.icon}
                    <span>{item.label}</span>
                  </button>
                ))}
              </div>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          {profile ? (
            <div className="user-card">
              <div className="avatar">
                {profile.photoURL ? <img src={profile.photoURL} alt={profile.displayName} /> : initials}
              </div>
              <div className="user-meta">
                <div className="user-name">{profile.displayName}</div>
                <div className="user-role">
                  <ShieldCheck size={10} /> {profile.role}
                </div>
              </div>
              <button className="icon-btn-dark" onClick={handleSignOut} title="Sign out">
                <LogOut size={16} />
              </button>
            </div>
          ) : (
            <button
              className="btn btn-google"
              style={{ width: '100%' }}
              onClick={handleSignIn}
              disabled={signingIn}
            >
              <GoogleIcon size={15} />
              {signingIn ? 'Signing in...' : 'Sign in with Google'}
            </button>
          )}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="menu-toggle" onClick={() => setSidebarOpen(true)} aria-label="Open menu">
              <Menu size={18} />
            </button>
            <h1 className="page-heading">
              {profile ? PAGE_TITLES[page] : 'School Student & Fee Management'}
            </h1>
          </div>

          <div className="topbar-right">
            {profile && schools.length > 0 && page !== 'schools' && (
              <div className="school-switcher" title="Active school campus">
                <Building2 size={15} />
                <select
                  value={activeSchoolId}
                  onChange={(e) => handleSelectSchool(e.target.value)}
                  aria-label="Select school"
                >
                  {schools.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} ({s.schoolCode}){s.isActive === false ? ' · Inactive' : ''}
                    </option>
                  ))}
                </select>
              </div>
            )}
            {profile && terms.length > 0 && page !== 'schools' && page !== 'roles' && page !== 'audit' && (
              <select
                className="select"
                value={selectedTerm}
                onChange={(e) => setSelectedTerm(e.target.value)}
                aria-label="Filter by academic term"
              >
                <option value="">All Terms</option>
                {terms.map((t) => (
                  <option key={t.id} value={t.id}>{t.code}</option>
                ))}
              </select>
            )}
            {!profile && (
              <button className="btn btn-google btn-sm" onClick={handleSignIn} disabled={signingIn}>
                <GoogleIcon size={14} />
                {signingIn ? 'Signing in...' : 'Sign in with Google'}
              </button>
            )}
          </div>
        </header>

        <main className="content">
          {profile && activeSchool && activeSchool.isActive === false && page !== 'schools' && (
            <div className="alert-banner" style={{ marginBottom: 16 }}>
              <span>
                <strong>{activeSchool.name} ({activeSchool.schoolCode})</strong> is currently <strong>inactive (read-only)</strong>. Existing records and reports remain viewable, but new edits, enrollments, and payments are blocked.
              </span>
              {(profile.role === 'admin' || profile.role === 'owner') && (
                <button className="btn btn-secondary btn-sm" onClick={() => setPage('schools')}>
                  Manage Schools
                </button>
              )}
            </div>
          )}

          {authError && (
            <div className="alert-banner error" style={{ marginBottom: 16 }}>
              <span>{authError}</span>
              {popupFallbackUrl && (
                <a
                  href={popupFallbackUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="btn btn-secondary btn-sm"
                >
                  Open in Browser to Sign In <ExternalLink size={13} />
                </a>
              )}
            </div>
          )}

          {!authReady ? (
            <div className="empty-state">Initializing workspace...</div>
          ) : !profile ? (
            <div className="welcome-wrap">
              <section className="welcome-hero">
                <div style={{ display: 'inline-flex', alignItems: 'center', gap: 12 }}>
                  <img src="/edupal-logo.jpg" alt="EduPal" style={{ width: 48, height: 48, borderRadius: 12, objectFit: 'cover' }} />
                  <span style={{ fontSize: 22, fontWeight: 800, letterSpacing: '-0.03em' }}>EduPal</span>
                </div>
                <h1>Manage multiple schools, unique School IDs, student enrollments, and fee receipts in one clear ledger.</h1>
                <p>
                  Create dedicated School IDs for each campus (CBSE, ICSE, State Board, or University), isolate student and fee ledgers per school,
                  track UPI/NEFT collections, print official school-branded receipts, and control staff access by role.
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
                  <button
                    className="btn btn-google"
                    style={{ height: 42, padding: '0 20px', fontSize: 14 }}
                    onClick={handleSignIn}
                    disabled={signingIn}
                  >
                    <GoogleIcon size={16} />
                    {signingIn ? 'Signing in...' : 'Sign in with Google'}
                  </button>
                  {isEmbeddedFrame && (
                    <a
                      href={window.location.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn btn-secondary"
                      style={{ height: 42 }}
                    >
                      Open in Browser to Sign In <ExternalLink size={14} />
                    </a>
                  )}
                </div>
                <p style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>
                  New owners register their own isolated School ID on first sign-in, invite employees by email, and switch directly across all their branches.
                </p>
              </section>

              <div className="feature-row">
                <div className="feature-item">
                  <span className="feature-icon"><Building2 size={19} strokeWidth={2} /></span>
                  <h3>Real Multi-School IDs</h3>
                  <p>Issue unique School IDs with board affiliation, address, and principal details printed automatically on every official fee receipt.</p>
                </div>
                <div className="feature-item">
                  <span className="feature-icon"><Receipt size={19} strokeWidth={2} /></span>
                  <h3>Automated Billing &amp; Receipts</h3>
                  <p>Enroll students into classes with seat-capacity checks, generate INR fee invoices, prevent overpayment, and track partial installments.</p>
                </div>
                <div className="feature-item">
                  <span className="feature-icon"><BarChart3 size={19} strokeWidth={2} /></span>
                  <h3>Reports, Roles &amp; Audit Trail</h3>
                  <p>Monitor overdue aging buckets, assign Admin/Accountant/Viewer access per School ID, and export clean CSV reports anytime.</p>
                </div>
              </div>
            </div>
          ) : schools.length === 0 ? (
            <div>
              <div style={{ marginBottom: 18 }}>
                <h2 style={{ margin: '0 0 4px', fontSize: 19, fontWeight: 800, display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                  <Building2 size={19} color="#0f766e" /> Register Your First School
                </h2>
                <p style={{ margin: 0, fontSize: 13.5, color: 'var(--text-muted)' }}>
                  You&apos;re signed in as <strong>{profile.email}</strong>. Create your own isolated School ID to become its Owner—then add employees and students anytime.
                </p>
              </div>
              <SchoolsPage
                schools={schools}
                activeSchoolId={activeSchoolId}
                role={profile.role}
                onSelectSchool={(id) => {
                  handleSelectSchool(id);
                  setPage('dashboard');
                }}
                onRefreshSchools={async (preferId) => {
                  await refreshSchools(preferId);
                  setPage('dashboard');
                }}
                notify={notify}
              />
            </div>
          ) : page === 'dashboard' ? (
            <DashboardPage key={`${activeSchoolId}-${selectedTerm}`} selectedTerm={selectedTerm} onNavigate={(p) => setPage(p as PageKey)} />
          ) : page === 'schools' ? (
            <SchoolsPage
              schools={schools}
              activeSchoolId={activeSchoolId}
              role={profile.role}
              onSelectSchool={(id) => {
                handleSelectSchool(id);
                setPage('dashboard');
              }}
              onRefreshSchools={refreshSchools}
              notify={notify}
            />
          ) : page === 'students' ? (
            <StudentsPage key={activeSchoolId} role={profile.role} notify={notify} />
          ) : page === 'courses' ? (
            <CoursesPage key={`${activeSchoolId}-${selectedTerm}`} role={profile.role} selectedTerm={selectedTerm} notify={notify} />
          ) : page === 'fees' ? (
            <FeesPage key={`${activeSchoolId}-${selectedTerm}`} role={profile.role} school={activeSchool} selectedTerm={selectedTerm} notify={notify} />
          ) : page === 'reports' ? (
            <ReportsPage key={`${activeSchoolId}-${selectedTerm}`} selectedTerm={selectedTerm} notify={notify} />
          ) : page === 'audit' && (profile.role === 'admin' || profile.role === 'owner' || profile.role === 'accountant') ? (
            <AuditLogsPage key={activeSchoolId} notify={notify} />
          ) : page === 'roles' && (profile.role === 'admin' || profile.role === 'owner') ? (
            <RolesPage currentUser={profile} schools={schools} activeSchoolId={activeSchoolId} notify={notify} />
          ) : (
            <div className="alert-banner">
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <Lock size={14} /> You do not have permission to view this section.
              </span>
            </div>
          )}
        </main>
      </div>

      <div className="toast-stack" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className={`toast ${t.type}`}>
            {t.type === 'success' ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
            <span>{t.msg}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
