import React, { useCallback, useEffect, useState } from 'react';
import { ShieldCheck, Calculator, Eye, Sparkles, Users } from 'lucide-react';
import { apiRequest } from '../api';
import { formatDateTime } from '../format';
import { Role, School, UserProfile } from '../types';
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
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    apiRequest<UserProfile[]>('/api/users')
      .then(setUsers)
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [notify]);

  useEffect(() => {
    load();
  }, [load]);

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
    const current = new Set(
      (u.schoolIds || []).filter((id) => id !== '*')
    );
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
      const res = await apiRequest<{ seeded: boolean; message?: string }>('/api/admin/seed', {
        method: 'POST',
      });
      notify(res.seeded ? 'Sample data loaded for active school' : (res.message || 'Already loaded'));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Seed failed', 'error');
    } finally {
      setSeeding(false);
    }
  };

  return (
    <div>
      {/* Flat horizontal role legend strip (no 3 separate boxed cards) */}
      <div className="role-strip">
        <div className="role-cell">
          <div className="role-cell-head">
            <ShieldCheck size={17} color="#0f766e" />
            Admin
          </div>
          <p>
            Creates School IDs, manages all campuses, full student/class CRUD, billing, refunds, audit logs, and staff role assignment.
          </p>
        </div>
        <div className="role-cell">
          <div className="role-cell-head">
            <Calculator size={17} color="#1d4ed8" />
            Accountant
          </div>
          <p>
            Scoped to assigned schools: register students, enroll in classes, apply discounts, record/refund payments, and view audit logs.
          </p>
        </div>
        <div className="role-cell">
          <div className="role-cell-head">
            <Eye size={17} color="#475569" />
            Viewer
          </div>
          <p>
            Read-only access to assigned school dashboards, student directory, fee status, and downloadable CSV reports.
          </p>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <div className="panel-title">
              <Users size={16} color="#0f766e" />
              Team &amp; School Access Control
            </div>
            <div className="panel-subtitle">
              Assign roles and choose which School IDs each accountant or viewer can manage
            </div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={runSeed} disabled={seeding}>
            <Sparkles size={14} /> {seeding ? 'Checking...' : 'Ensure Sample Data'}
          </button>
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
                const assigned = u.schoolIds || [activeSchoolId];
                const isAllSchools = u.role === 'admin' || assigned.includes('*');
                return (
                  <tr key={u.uid}>
                    <td style={{ fontWeight: 600 }}>
                      {u.displayName}{' '}
                      {u.uid === currentUser.uid && (
                        <span className="badge badge-neutral" style={{ marginLeft: 6 }}>You</span>
                      )}
                    </td>
                    <td style={{ color: 'var(--text-secondary)' }}>{u.email}</td>
                    <td style={{ fontSize: 12, whiteSpace: 'nowrap' }}>{formatDateTime(u.createdAt)}</td>
                    <td><StatusBadge value={u.role} /></td>
                    <td className="right">
                      {isAllSchools ? (
                        <span className="badge badge-accent">All Schools (*)</span>
                      ) : (
                        <div className="school-assign-list">
                          {schools.map((s) => {
                            const sel = assigned.includes(s.id);
                            return (
                              <button
                                key={s.id}
                                type="button"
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
                      <select
                        className="select"
                        style={{ height: 30, fontSize: 12 }}
                        value={u.role}
                        onChange={(e) => {
                          const nextRole = e.target.value as Role;
                          const nextSchools = nextRole === 'admin' ? ['*'] : [activeSchoolId];
                          updateUser(u, nextRole, nextSchools);
                        }}
                      >
                        <option value="admin">admin</option>
                        <option value="accountant">accountant</option>
                        <option value="viewer">viewer</option>
                      </select>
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
