import React, { useCallback, useEffect, useState } from 'react';
import { Database } from 'lucide-react';
import { apiRequest } from '../api';
import { formatDateTime } from '../format';
import { Role, UserProfile } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export function RolesPage({
  currentUser,
  notify,
}: {
  currentUser: UserProfile;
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

  const changeRole = async (u: UserProfile, nextRole: Role) => {
    try {
      await apiRequest(`/api/users/${u.uid}/role`, {
        method: 'PATCH',
        body: JSON.stringify({ role: nextRole }),
      });
      notify(`Updated ${u.email} to ${nextRole}`);
      load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Role update failed', 'error');
    }
  };

  const runSeed = async () => {
    setSeeding(true);
    try {
      const res = await apiRequest<{ seeded: boolean; message?: string }>('/api/admin/seed', {
        method: 'POST',
      });
      notify(res.seeded ? 'Sample data loaded successfully' : (res.message || 'Already loaded'));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Seed failed', 'error');
    } finally {
      setSeeding(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="grid-3">
        <div className="card" style={{ padding: 16 }}>
          <div style={{ marginBottom: 6 }}><StatusBadge value="admin" /></div>
          <p style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
            Full access: students, courses, fee invoices, payments, refunds, audit log, and team role management.
          </p>
        </div>
        <div className="card" style={{ padding: 16 }}>
          <div style={{ marginBottom: 6 }}><StatusBadge value="accountant" /></div>
          <p style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
            Day-to-day billing: register students, enroll in courses, apply discounts, record/refund payments, view audit log.
          </p>
        </div>
        <div className="card" style={{ padding: 16 }}>
          <div style={{ marginBottom: 6 }}><StatusBadge value="viewer" /></div>
          <p style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
            Read-only access to dashboard KPIs, student directory, courses, fee status, and downloadable CSV reports.
          </p>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">Team &amp; Access Control</div>
            <div className="card-subtitle">Manage permissions for everyone who has signed in</div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={runSeed} disabled={seeding}>
            <Database size={14} /> {seeding ? 'Checking...' : 'Ensure Sample Data'}
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>User</th>
                <th>Email</th>
                <th>Joined</th>
                <th>Current Role</th>
                <th className="right">Assign Role</th>
              </tr>
            </thead>
            <tbody>
              {loading && <tr><td colSpan={5} className="empty-state">Loading users...</td></tr>}
              {!loading && users.map((u) => (
                <tr key={u.uid}>
                  <td style={{ fontWeight: 600 }}>
                    {u.displayName} {u.uid === currentUser.uid && <span className="badge badge-neutral" style={{ marginLeft: 6 }}>You</span>}
                  </td>
                  <td style={{ color: 'var(--text-secondary)' }}>{u.email}</td>
                  <td style={{ fontSize: 12 }}>{formatDateTime(u.createdAt)}</td>
                  <td><StatusBadge value={u.role} /></td>
                  <td className="right">
                    <select
                      className="select"
                      style={{ height: 30, fontSize: 12 }}
                      value={u.role}
                      onChange={(e) => changeRole(u, e.target.value as Role)}
                    >
                      <option value="admin">admin</option>
                      <option value="accountant">accountant</option>
                      <option value="viewer">viewer</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
