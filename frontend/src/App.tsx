import React, { useCallback, useEffect, useState } from 'react';
import { onAuthStateChanged, User } from 'firebase/auth';
import {
  LayoutDashboard, Users, BookOpen, IndianRupee, FileSpreadsheet,
  ShieldCheck, History, LogOut, Menu, X, CheckCircle2, AlertCircle,
  ExternalLink, Receipt, BarChart3, Lock,
} from 'lucide-react';
import {
  auth, ensureLocalhostOrigin, isEmbeddedFrame, signInWithGooglePopup, signOutUser,
} from './firebase';
import { apiRequest } from './api';
import { AcademicTerm, UserProfile } from './types';
import { DashboardPage } from './pages/DashboardPage';
import { StudentsPage } from './pages/StudentsPage';
import { CoursesPage } from './pages/CoursesPage';
import { FeesPage } from './pages/FeesPage';
import { ReportsPage } from './pages/ReportsPage';
import { AuditLogsPage } from './pages/AuditLogsPage';
import { RolesPage } from './pages/RolesPage';

type PageKey = 'dashboard' | 'students' | 'courses' | 'fees' | 'reports' | 'audit' | 'roles';

interface ToastItem {
  id: number;
  msg: string;
  type: 'success' | 'error';
}

const PAGE_TITLES: Record<PageKey, string> = {
  dashboard: 'Financial Overview',
  students: 'Student Directory',
  courses: 'Courses & Enrollments',
  fees: 'Fee Invoices & Payments',
  reports: 'Reporting & Exports',
  audit: 'Audit Log',
  roles: 'Team & Role Access',
};

export default function App() {
  const [fbUser, setFbUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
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

  useEffect(() => {
    ensureLocalhostOrigin();
    const unsub = onAuthStateChanged(auth, async (user) => {
      setFbUser(user);
      if (!user) {
        setProfile(null);
        setTerms([]);
        setAuthReady(true);
        return;
      }
      try {
        const me = await apiRequest<UserProfile>('/api/me');
        setProfile(me);
        const trm = await apiRequest<AcademicTerm[]>('/api/terms');
        setTerms(trm);
        setAuthError('');
      } catch (err: unknown) {
        setAuthError(err instanceof Error ? err.message : 'Unable to load account profile.');
      } finally {
        setAuthReady(true);
      }
    });
    return () => unsub();
  }, []);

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

  const navItems: { key: PageKey; label: string; icon: React.ReactNode; visible: boolean; section: string }[] = [
    { key: 'dashboard', label: 'Overview', icon: <LayoutDashboard size={17} />, visible: true, section: 'Workspace' },
    { key: 'students', label: 'Students', icon: <Users size={17} />, visible: true, section: 'Workspace' },
    { key: 'courses', label: 'Courses & Enrollments', icon: <BookOpen size={17} />, visible: true, section: 'Workspace' },
    { key: 'fees', label: 'Fee Invoices & Receipts', icon: <IndianRupee size={17} />, visible: true, section: 'Billing' },
    { key: 'reports', label: 'Reports & Export', icon: <FileSpreadsheet size={17} />, visible: true, section: 'Billing' },
    { key: 'audit', label: 'Audit Log', icon: <History size={17} />, visible: profile?.role === 'admin' || profile?.role === 'accountant', section: 'Governance' },
    { key: 'roles', label: 'Team & Roles', icon: <ShieldCheck size={17} />, visible: profile?.role === 'admin', section: 'Governance' },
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
          <div className="brand-mark">V</div>
          <div>
            <div className="brand-title">VidyaLedger</div>
            <div className="brand-sub">Student &amp; Fee Office</div>
          </div>
          <button
            className="icon-btn-dark menu-toggle"
            style={{ marginLeft: 'auto', border: 0 }}
            onClick={() => setSidebarOpen(false)}
          >
            <X size={16} />
          </button>
        </div>

        <nav className="nav-section">
          {['Workspace', 'Billing', 'Governance'].map((section) => {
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
                <div className="user-role">{profile.role}</div>
              </div>
              <button className="icon-btn-dark" onClick={handleSignOut} title="Sign out">
                <LogOut size={16} />
              </button>
            </div>
          ) : (
            <button
              className="btn btn-primary"
              style={{ width: '100%' }}
              onClick={handleSignIn}
              disabled={signingIn}
            >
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
              {profile ? PAGE_TITLES[page] : 'Student Management & Fee Reporting'}
            </h1>
          </div>

          <div className="topbar-right">
            {profile && terms.length > 0 && (
              <select
                className="select"
                value={selectedTerm}
                onChange={(e) => setSelectedTerm(e.target.value)}
                aria-label="Filter by academic term"
              >
                <option value="">All Academic Terms</option>
                {terms.map((t) => (
                  <option key={t.id} value={t.id}>{t.code}</option>
                ))}
              </select>
            )}
            {profile && (
              <span className={`badge ${profile.role === 'admin' ? 'badge-accent' : profile.role === 'accountant' ? 'badge-info' : 'badge-neutral'}`}>
                {profile.role.toUpperCase()}
              </span>
            )}
            {!profile && (
              <button className="btn btn-primary btn-sm" onClick={handleSignIn} disabled={signingIn}>
                {signingIn ? 'Signing in...' : 'Sign in with Google'}
              </button>
            )}
          </div>
        </header>

        <main className="content">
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
                <h1>Run student enrollments, tuition billing, and fee aging from one clear ledger.</h1>
                <p>
                  VidyaLedger brings admissions records, course seat capacity, INR invoicing, UPI/NEFT receipt tracking,
                  defaulter reports, and role-based governance into a single institutional workspace.
                </p>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12 }}>
                  <button className="btn btn-primary" style={{ height: 42, padding: '0 20px', fontSize: 14 }} onClick={handleSignIn} disabled={signingIn}>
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
                  The first Google account to sign in becomes the workspace Administrator and loads a ready-to-explore Indian college dataset.
                </p>
              </section>

              <div className="feature-grid">
                <div className="feature-card">
                  <Receipt size={20} color="#0f766e" />
                  <h3>Automated Billing &amp; Receipts</h3>
                  <p>Enrollments auto-generate INR tuition invoices, guard seat capacity, block overpayment, and print numbered fee receipts.</p>
                </div>
                <div className="feature-card">
                  <BarChart3 size={20} color="#0f766e" />
                  <h3>Live Fee &amp; Aging Reports</h3>
                  <p>Track department revenue, collection rates, overdue aging buckets, payment modes, and export clean CSV statements anytime.</p>
                </div>
                <div className="feature-card">
                  <Lock size={20} color="#0f766e" />
                  <h3>Role-Based Access &amp; Audit</h3>
                  <p>Separate Admin, Accountant, and Viewer permissions with an immutable audit trail covering every fee adjustment and refund.</p>
                </div>
              </div>
            </div>
          ) : page === 'dashboard' ? (
            <DashboardPage selectedTerm={selectedTerm} onNavigate={(p) => setPage(p as PageKey)} />
          ) : page === 'students' ? (
            <StudentsPage role={profile.role} notify={notify} />
          ) : page === 'courses' ? (
            <CoursesPage role={profile.role} selectedTerm={selectedTerm} notify={notify} />
          ) : page === 'fees' ? (
            <FeesPage role={profile.role} selectedTerm={selectedTerm} notify={notify} />
          ) : page === 'reports' ? (
            <ReportsPage selectedTerm={selectedTerm} notify={notify} />
          ) : page === 'audit' && (profile.role === 'admin' || profile.role === 'accountant') ? (
            <AuditLogsPage notify={notify} />
          ) : page === 'roles' && profile.role === 'admin' ? (
            <RolesPage currentUser={profile} notify={notify} />
          ) : (
            <div className="alert-banner">You do not have permission to view this section.</div>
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
