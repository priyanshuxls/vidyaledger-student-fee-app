import React, { useCallback, useEffect, useState } from 'react';
import { ShieldCheck, Calculator, Eye, Sparkles, Users, UserPlus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api';
import { formatDateTime } from '../format';
import { Role, School, StaffInvite, UserProfile } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export function RolesPage({
  currentUser,
  schools,
  activeSchoolId,
  notify,
}: {
  currentUser: UserProfile;
  schools: School[];
  activeSchoolId: string;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [invites, setInvites] = useState<StaffInvite[]>([]);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);

  const [invEmail, setInvEmail] = useState('');
  const [invRole, setInvRole] = useState<'accountant' | 'viewer'>('accountant');
  const [invSchools, setInvSchools] = useState<string[]>(activeSchoolId ? [activeSchoolId] : []);
  const [inviting, setInviting] = useState(false);

  const isSuper = currentUser.role === 'admin';

  const load = useCallback(() => {
    setLoading(true);
    Promise.all([
      apiRequest<UserProfile[]>('/api/users'),
      apiRequest<StaffInvite[]>('/api/invites'),
    ])
      .then(([u, i]) => {
        setUsers(u);
        setInvites(i);
      })
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [notify]);

  useEffect(() => { load(); }, [load]);

  const toggleInvSchool = (sid: string) => {
    setInvSchools((prev) =>
      prev.includes(sid) ? (prev.length > 1 ? prev.filter((x) => x !== sid) : prev) : [...prev, sid]
    );
  };

  const sendInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!invEmail.trim() || !invSchools.length) return;
    setInviting(true);
    try {
      await apiRequest('/api/invites', {
        method: 'POST',
        body: JSON.stringify({ email: invEmail.trim(), role: invRole, schoolIds: invSchools }),
      });
      notify(`Invited ${invEmail.trim()} as ${invRole}`);
      setInvEmail('');
      load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Invite failed', 'error');
    } finally {
      setInviting(false);
    }
  };

  const revokeInvite = async (email: string) => {
    try {
      await apiRequest(`/api/invites/${encodeURIComponent(email)}`, { method: 'DELETE' });
      notify(`Revoked invite for ${email}`);
      load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Revoke failed', 'error');
    }
  };

  const updateUser = async (u: UserProfile, nextRole: Role, schoolIds?: string[]) => {
    try {
      await apiRequest(`/api/users/${u.uid}/role`, {
        method: 'PATCH',
        body: JSON.stringify({ role: nextRole, schoolIds }),
      });
      notify(`Updated access for ${u.email}`);
      load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Role update failed', 'error');
    }
  };

  const toggleSchool = (u: UserProfile, schoolId: string) => {
    const current = new Set((u.schoolIds || []).filter((id) => id !== '*'));
    if (current.has(schoolId)) {
      if (current.size <= 1) {
        notify('Assign at least one school for staff access', 'error');
        return;
      }
      current.delete(schoolId);
    } else {
      current.add(schoolId);
    }
    updateUser(u, u.role, Array.from(current));
  };

  const runSeed = async () => {
    setSeeding(true);
    try {
      const res = await apiRequest<{ seeded: boolean; message?: string }>('/api/admin/seed', { method: 'POST' });
      notify(res.seeded ? 'Sample data loaded for active school' : (res.message || 'Already loaded'));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Seed failed', 'error');
    } finally {
      setSeeding(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="role-strip" style={{ marginBottom: 0 }}>
        <div className="role-cell">
          <div className="role-cell-head"><ShieldCheck size={17} color="#0f766e" /> Owner</div>
          <p>Owns their own schools/branches, creates new School IDs, invites employees, manages billing, refunds &amp; audit logs.</p>
        </div>
        <div className="role-cell">
          <div className="role-cell-head"><Calculator size={17} color="#1d4ed8" /> Accountant</div>
          <p>Assigned schools only: register students, enroll in classes, apply concessions, record/refund fees &amp; view audit logs.</p>
        </div>
        <div className="role-cell">
          <div className="role-cell-head"><Eye size={17} color="#475569" /> Viewer</div>
          <p>Read-only access to assigned school dashboards, student directory, fee status &amp; CSV report exports.</p>
        </div>
      </div>

      {/* Invite Employee by Google Email */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <div className="panel-title"><UserPlus size={16} color="#0f766e" /> Add Employee by Email</div>
            <div className="panel-subtitle">When they sign in with Google using this email, they automatically join your assigned schools</div>
          </div>
          {isSuper && (
            <button className="btn btn-secondary btn-sm" onClick={runSeed} disabled={seeding}>
              <Sparkles size={14} /> {seeding ? 'Checking...' : 'Ensure Sample Data'}
            </button>
          )}
        </div>
        <form className="panel-body" onSubmit={sendInvite} style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
          <input
            className="input"
            type="email"
            placeholder="employee@school.edu.in"
            style={{ flex: 1, minWidth: 220 }}
            value={invEmail}
            onChange={(e) => setInvEmail(e.target.value)}
            required
          />
          <select className="select" value={invRole} onChange={(e) => setInvRole(e.target.value as 'accountant' | 'viewer')}>
            <option value="accountant">accountant</option>
            <option value="viewer">viewer</option>
          </select>
          <div className="school-assign-list">
            {schools.map((s) => (
              <button
                key={s.id}
                type="button"
                className={`school-toggle ${invSchools.includes(s.id) ? 'selected' : ''}`}
                onClick={() => toggleInvSchool(s.id)}
              >
                {s.schoolCode}
              </button>
            ))}
          </div>
          <button className="btn btn-primary" type="submit" disabled={inviting || !schools.length}>
            <UserPlus size={14} /> {inviting ? 'Inviting...' : 'Invite Staff'}
          </button>
        </form>
        {invites.length > 0 && (
          <div className="table-wrap" style={{ borderTop: '1px solid var(--border)' }}>
            <table>
              <thead><tr><th>Invited Email</th><th>Role</th><th>School IDs</th><th>Status</th><th className="right">Action</th></tr></thead>
              <tbody>
                {invites.map((iv) => (
                  <tr key={iv.id}>
                    <td style={{ fontWeight: 600 }}>{iv.email}</td>
                    <td><StatusBadge value={iv.role} /></td>
                    <td className="mono" style={{ fontSize: 12 }}>
                      {iv.schoolIds.map((id) => schools.find((s) => s.id === id)?.schoolCode || id).join(', ')}
                    </td>
                    <td><StatusBadge value={iv.status} /></td>
                    <td className="right">
                      {iv.status === 'PENDING' && (
                        <button className="btn btn-ghost btn-sm" onClick={() => revokeInvite(iv.email)} title="Revoke invite">
                          <Trash2 size={13} />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Team Members */}
      <div className="panel">
        <div className="panel-header">
          <div>
            <div className="panel-title"><Users size={16} color="#0f766e" /> Active Team Members</div>
            <div className="panel-subtitle">Manage roles and School ID assignments for your team</div>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>User</th>
                <th>Email</th>
                <th>Joined</th>
                <th>Role</th>
                <th className="right">Assigned School IDs</th>
                <th className="right">Change Role</th>
              </tr>
            </thead>
            <tbody>
              {loading && <tr><td colSpan={6} className="empty-state">Loading team members...</td></tr>}
              {!loading && users.map((u) => {
                const assigned = u.schoolIds || [];
                const isAll = u.role === 'admin' || assigned.includes('*');
                const isSelf = u.uid === currentUser.uid;
                const canEdit = isSuper ? !isSelf : (!isSelf && u.role !== 'admin' && u.role !== 'owner');
                return (
                  <tr key={u.uid}>
                    <td style={{ fontWeight: 600 }}>
                      {u.displayName} {isSelf && <span className="badge badge-neutral" style={{ marginLeft: 6 }}>You</span>}
                    </td>
                    <td style={{ color: 'var(--text-secondary)' }}>{u.email}</td>
                    <td style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{formatDateTime(u.createdAt)}</td>
                    <td><StatusBadge value={u.role} /></td>
                    <td className="right">
                      {isAll ? (
                        <span className="badge badge-accent">All Schools (*)</span>
                      ) : (
                        <div className="school-assign-list">
                          {schools.map((s) => {
                            const sel = assigned.includes(s.id);
                            return (
                              <button
                                key={s.id}
                                type="button"
                                disabled={!canEdit}
                                className={`school-toggle ${sel ? 'selected' : ''}`}
                                onClick={() => toggleSchool(u, s.id)}
                                title={s.name}
                              >
                                {s.schoolCode}
                              </button>
                            );
                          })}
                        </div>
                      )}
                    </td>
                    <td className="right">
                      {canEdit ? (
                        <select
                          className="select"
                          style={{ height: 30, fontSize: 12 }}
                          value={u.role}
                          onChange={(e) => {
                            const nextRole = e.target.value as Role;
                            const nextSchools = nextRole === 'admin' ? ['*'] : (assigned.length ? assigned : [activeSchoolId]);
                            updateUser(u, nextRole, nextSchools);
                          }}
                        >
                          {isSuper && <option value="admin">admin</option>}
                          {isSuper && <option value="owner">owner</option>}
                          <option value="accountant">accountant</option>
                          <option value="viewer">viewer</option>
                        </select>
                      ) : (
                        <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
