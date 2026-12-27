import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Search, FileText, Pencil, Trash2 } from 'lucide-react';
import { apiRequest } from '../api';
import { formatINR } from '../format';
import { Department, Role, Student } from '../types';
import { Modal } from '../components/Modal';
import { StatementDrawer } from '../components/StatementDrawer';
import { StatusBadge } from '../components/StatusBadge';

export function StudentsPage({
  role,
  notify,
}: {
  role: Role;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [students, setStudents] = useState<Student[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<Student | null>(null);
  const [creating, setCreating] = useState(false);
  const [statementId, setStatementId] = useState<string | null>(null);

  const canWrite = (role === 'admin' || role === 'owner') || role === 'accountant';
  const canDelete = role === 'admin' || role === 'owner';

  const load = useCallback(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter) params.set('status', statusFilter);
    if (deptFilter) params.set('departmentId', deptFilter);
    Promise.all([
      apiRequest<Student[]>(`/api/students?${params.toString()}`),
      apiRequest<Department[]>('/api/departments'),
    ])
      .then(([s, d]) => {
        setStudents(s);
        setDepartments(d);
      })
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [search, statusFilter, deptFilter, notify]);

  useEffect(() => {
    const t = setTimeout(load, 180);
    return () => clearTimeout(t);
  }, [load]);

  const handleDelete = async (s: Student) => {
    if (!window.confirm(`Delete student ${s.fullName} (${s.studentCode})?`)) return;
    try {
      await apiRequest(`/api/students/${s.id}`, { method: 'DELETE' });
      notify(`Deleted ${s.studentCode}`);
      load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Delete blocked', 'error');
    }
  };

  return (
    <div>
      <div className="toolbar">
        <div className="toolbar-group">
          <div className="search-wrap">
            <Search size={15} />
            <input
              className="input"
              placeholder="Search name, roll #, email, city..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select className="select" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
            ))}
          </select>
          <select className="select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="ACTIVE">ACTIVE</option>
            <option value="GRADUATED">GRADUATED</option>
            <option value="SUSPENDED">SUSPENDED</option>
            <option value="WITHDRAWN">WITHDRAWN</option>
          </select>
        </div>

        {canWrite && (
          <button className="btn btn-primary" onClick={() => setCreating(true)}>
            <Plus size={16} /> Add Student
          </button>
        )}
      </div>

      <div className="panel">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Roll #</th>
                <th>Student</th>
                <th>Dept</th>
                <th>City</th>
                <th className="right">Courses</th>
                <th className="right">Billed</th>
                <th className="right">Balance Due</th>
                <th>Status</th>
                <th className="right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr><td colSpan={9} className="empty-state">Loading students...</td></tr>
              )}
              {!loading && students.map((s) => (
                <tr key={s.id}>
                  <td className="mono" style={{ fontWeight: 600 }}>{s.studentCode}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{s.fullName}</div>
                    <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>{s.email}</div>
                  </td>
                  <td><span className="badge badge-neutral">{s.departmentCode}</span></td>
                  <td>{s.city || '—'}</td>
                  <td className="right mono">{s.enrollmentCount ?? 0}</td>
                  <td className="right mono">{formatINR(s.totalBilled)}</td>
                  <td className="right mono" style={{ fontWeight: 700, color: (s.balanceDue ?? 0) > 0 ? 'var(--danger)' : 'var(--success)' }}>
                    {formatINR(s.balanceDue)}
                  </td>
                  <td><StatusBadge value={s.status} /></td>
                  <td className="right">
                    <div style={{ display: 'inline-flex', gap: 4 }}>
                      <button
                        className="btn btn-secondary btn-sm"
                        title="View fee statement"
                        onClick={() => setStatementId(s.id)}
                      >
                        <FileText size={13} /> Ledger
                      </button>
                      {canWrite && (
                        <button className="btn btn-ghost btn-sm" title="Edit student" onClick={() => setEditing(s)}>
                          <Pencil size={13} />
                        </button>
                      )}
                      {canDelete && (
                        <button className="btn btn-ghost btn-sm" title="Delete student" onClick={() => handleDelete(s)}>
                          <Trash2 size={13} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {!loading && !students.length && (
                <tr><td colSpan={9} className="empty-state">No students match your filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {creating && (
        <StudentFormModal
          departments={departments}
          onClose={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            notify('Student registered successfully');
            load();
          }}
          notify={notify}
        />
      )}

      {editing && (
        <StudentFormModal
          student={editing}
          departments={departments}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            notify('Student updated successfully');
            load();
          }}
          notify={notify}
        />
      )}

      {statementId && (
        <StatementDrawer studentId={statementId} onClose={() => setStatementId(null)} />
      )}
    </div>
  );
}

function StudentFormModal({
  student,
  departments,
  onClose,
  onSaved,
  notify,
}: {
  student?: Student;
  departments: Department[];
  onClose: () => void;
  onSaved: () => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [form, setForm] = useState({
    studentCode: student?.studentCode || '',
    fullName: student?.fullName || '',
    email: student?.email || '',
    phone: student?.phone || '',
    city: student?.city || '',
    dob: student?.dob || '',
    departmentId: student?.departmentId || departments[0]?.id || '',
    status: student?.status || 'ACTIVE',
  });
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (student) {
        await apiRequest(`/api/students/${student.id}`, {
          method: 'PATCH',
          body: JSON.stringify({
            fullName: form.fullName,
            phone: form.phone,
            city: form.city,
            departmentId: form.departmentId,
            status: form.status,
          }),
        });
      } else {
        await apiRequest('/api/students', {
          method: 'POST',
          body: JSON.stringify(form),
        });
      }
      onSaved();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Save failed', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title={student ? `Edit ${student.studentCode}` : 'Add New Student'}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving} onClick={submit}>
            {saving ? 'Saving...' : student ? 'Save Changes' : 'Register Student'}
          </button>
        </>
      }
    >
      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label>Roll / Student Code *</label>
          <input
            className="input mono"
            placeholder="STU-2027-023"
            value={form.studentCode}
            disabled={!!student}
            onChange={(e) => setForm({ ...form, studentCode: e.target.value.toUpperCase() })}
            required
          />
        </div>
        <div className="field">
          <label>Full Name *</label>
          <input
            className="input"
            placeholder="e.g. Aarav Sharma"
            value={form.fullName}
            onChange={(e) => setForm({ ...form, fullName: e.target.value })}
            required
          />
        </div>
        <div className="field full">
          <label>Email Address *</label>
          <input
            className="input"
            type="email"
            placeholder="student@vidya.edu.in"
            value={form.email}
            disabled={!!student}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            required
          />
        </div>
        <div className="field">
          <label>Phone</label>
          <input
            className="input"
            placeholder="+91 98200 12345"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
          />
        </div>
        <div className="field">
          <label>City</label>
          <input
            className="input"
            placeholder="Pune"
            value={form.city}
            onChange={(e) => setForm({ ...form, city: e.target.value })}
          />
        </div>
        <div className="field">
          <label>Department *</label>
          <select
            className="select"
            value={form.departmentId}
            onChange={(e) => setForm({ ...form, departmentId: e.target.value })}
          >
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Status</label>
          <select
            className="select"
            value={form.status}
            onChange={(e) => setForm({ ...form, status: e.target.value as Student['status'] })}
          >
            <option value="ACTIVE">ACTIVE</option>
            <option value="GRADUATED">GRADUATED</option>
            <option value="SUSPENDED">SUSPENDED</option>
            <option value="WITHDRAWN">WITHDRAWN</option>
          </select>
        </div>
      </form>
    </Modal>
  );
}
