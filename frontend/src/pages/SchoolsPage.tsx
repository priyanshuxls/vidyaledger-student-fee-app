import React, { useState } from 'react';
import {
  Building2, Plus, Copy, Check, Pencil, ArrowRight, Sparkles, MapPin, Phone, Mail, Power, PowerOff,
} from 'lucide-react';
import { apiRequest } from '../api';
import { formatINRCompact } from '../format';
import { Role, School, SchoolBoard } from '../types';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';

export function SchoolsPage({
  schools,
  activeSchoolId,
  role,
  onSelectSchool,
  onRefreshSchools,
  notify,
}: {
  schools: School[];
  activeSchoolId: string;
  role: Role;
  onSelectSchool: (id: string) => void;
  onRefreshSchools: (selectId?: string) => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<School | null>(null);
  const [copiedId, setCopiedId] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'active' | 'inactive'>('all');
  const [togglingId, setTogglingId] = useState('');
  const isAdmin = role === 'admin' || role === 'owner';

  const copyCode = async (code: string) => {
    try {
      await navigator.clipboard.writeText(code);
      setCopiedId(code);
      notify(`Copied School ID: ${code}`);
      setTimeout(() => setCopiedId(''), 1800);
    } catch {
      notify('Unable to copy automatically', 'error');
    }
  };

  const seedSchool = async (s: School) => {
    try {
      const res = await apiRequest<{ seeded: boolean; message?: string }>(
        `/api/schools/${s.id}/seed`,
        { method: 'POST' }
      );
      notify(res.seeded ? `Loaded starter data for ${s.schoolCode}` : (res.message || 'Already has records'));
      onRefreshSchools(activeSchoolId);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Seed failed', 'error');
    }
  };

  const toggleSchoolActive = async (s: School) => {
    const nextActive = !s.isActive;
    if (!nextActive) {
      const ok = window.confirm(
        `Deactivate ${s.name} (${s.schoolCode})?\n\nNo records will be deleted. The school becomes read-only until reactivated.`
      );
      if (!ok) return;
    }
    setTogglingId(s.id);
    try {
      await apiRequest<School>(`/api/schools/${s.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ isActive: nextActive }),
      });
      notify(
        nextActive
          ? `${s.schoolCode} is now active`
          : `${s.schoolCode} deactivated (read-only mode)`
      );
      onRefreshSchools(activeSchoolId);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Unable to update school status', 'error');
    } finally {
      setTogglingId('');
    }
  };

  const activeCount = schools.filter((s) => s.isActive !== false).length;
  const inactiveCount = schools.length - activeCount;
  const filteredSchools = schools.filter((s) => {
    if (statusFilter === 'active') return s.isActive !== false;
    if (statusFilter === 'inactive') return s.isActive === false;
    return true;
  });

  const totalStudents = schools.reduce((sum, s) => sum + (s.studentCount || 0), 0);
  const totalCollected = schools.reduce((sum, s) => sum + (s.totalCollected || 0), 0);

  return (
    <div>
      {/* Flat single-layer summary strip */}
      <div className="kpi-strip" style={{ gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' }}>
        <div className="kpi-cell">
          <div className="kpi-top">
            <span>Registered Schools</span>
            <span className="kpi-icon-plain"><Building2 size={17} /></span>
          </div>
          <div className="kpi-value">{schools.length}</div>
          <div className="kpi-foot">{activeCount} active · {inactiveCount} inactive</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-top">
            <span>Total Students Across Schools</span>
            <span className="kpi-icon-plain"><ArrowRight size={17} /></span>
          </div>
          <div className="kpi-value">{totalStudents}</div>
          <div className="kpi-foot">Active &amp; enrolled records</div>
        </div>
        <div className="kpi-cell">
          <div className="kpi-top">
            <span>Combined Collections</span>
            <span className="kpi-icon-plain"><Sparkles size={17} /></span>
          </div>
          <div className="kpi-value">{formatINRCompact(totalCollected)}</div>
          <div className="kpi-foot">Verified fee receipts across all campuses</div>
        </div>
      </div>

      <div className="toolbar">
        <div className="tabs">
          <button className={`tab ${statusFilter === 'all' ? 'active' : ''}`} onClick={() => setStatusFilter('all')}>
            All ({schools.length})
          </button>
          <button className={`tab ${statusFilter === 'active' ? 'active' : ''}`} onClick={() => setStatusFilter('active')}>
            Active ({activeCount})
          </button>
          <button className={`tab ${statusFilter === 'inactive' ? 'active' : ''}`} onClick={() => setStatusFilter('inactive')}>
            Inactive ({inactiveCount})
          </button>
        </div>

        {isAdmin && (
          <button className="btn btn-primary" onClick={() => setCreating(true)}>
            <Plus size={16} /> Create School ID
          </button>
        )}
      </div>

      <div className="panel">
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>School ID</th>
                <th>School Details</th>
                <th>Board / Affiliation</th>
                <th>Status</th>
                <th className="right">Students</th>
                <th className="right">Collected</th>
                <th className="right">Outstanding</th>
                <th className="right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredSchools.map((s) => {
                const isSelected = s.id === activeSchoolId;
                const isSchoolActive = s.isActive !== false;
                return (
                  <tr
                    key={s.id}
                    style={{
                      background: isSelected ? '#f2faf8' : undefined,
                      opacity: isSchoolActive ? 1 : 0.72,
                    }}
                  >
                    <td>
                      <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                        <span className="mono" style={{ fontWeight: 700, color: isSchoolActive ? 'var(--accent)' : 'var(--text-muted)' }}>
                          {s.schoolCode}
                        </span>
                        <button
                          className="btn btn-ghost btn-sm"
                          style={{ height: 24, padding: '0 5px' }}
                          title="Copy School ID"
                          onClick={() => copyCode(s.schoolCode)}
                        >
                          {copiedId === s.schoolCode ? <Check size={12} color="#047857" /> : <Copy size={12} />}
                        </button>
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
                        AY {s.academicYear}{isSelected ? ' · Current' : ''}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 700 }}>{s.name}</div>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, fontSize: 11.5, color: 'var(--text-muted)', marginTop: 2 }}>
                        {(s.city || s.state) && (
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                            <MapPin size={11} /> {[s.city, s.state].filter(Boolean).join(', ')}
                          </span>
                        )}
                        {s.phone && (
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                            <Phone size={11} /> {s.phone}
                          </span>
                        )}
                        {s.email && (
                          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                            <Mail size={11} /> {s.email}
                          </span>
                        )}
                      </div>
                    </td>
                    <td>
                      <span className="badge badge-neutral">{s.board.replace(/_/g, ' ')}</span>
                      {s.affiliationNo && (
                        <div className="mono" style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>
                          {s.affiliationNo}
                        </div>
                      )}
                    </td>
                    <td>
                      <StatusBadge value={isSchoolActive ? 'ACTIVE' : 'INACTIVE'} />
                    </td>
                    <td className="right mono">{s.studentCount ?? 0}</td>
                    <td className="right mono" style={{ color: 'var(--success)', fontWeight: 600 }}>
                      {formatINRCompact(s.totalCollected)}
                    </td>
                    <td className="right mono" style={{ color: (s.totalOutstanding ?? 0) > 0 ? 'var(--danger)' : 'var(--text-muted)', fontWeight: 600 }}>
                      {formatINRCompact(s.totalOutstanding)}
                    </td>
                    <td className="right">
                      <div style={{ display: 'inline-flex', gap: 5 }}>
                        {!isSelected && (
                          <button
                            className="btn btn-secondary btn-sm"
                            onClick={() => onSelectSchool(s.id)}
                          >
                            {isSchoolActive ? 'Switch' : 'View'} <ArrowRight size={12} />
                          </button>
                        )}
                        {isAdmin && isSchoolActive && (s.studentCount ?? 0) === 0 && (
                          <button
                            className="btn btn-secondary btn-sm"
                            title="Load starter Indian classes & students"
                            onClick={() => seedSchool(s)}
                          >
                            <Sparkles size={12} /> Seed
                          </button>
                        )}
                        {isAdmin && (
                          <button
                            className={`btn btn-sm ${isSchoolActive ? 'btn-danger' : 'btn-primary'}`}
                            title={isSchoolActive ? 'Deactivate school (read-only)' : 'Reactivate school'}
                            disabled={togglingId === s.id}
                            onClick={() => toggleSchoolActive(s)}
                          >
                            {isSchoolActive ? <PowerOff size={12} /> : <Power size={12} />}
                            {togglingId === s.id ? '...' : isSchoolActive ? 'Deactivate' : 'Activate'}
                          </button>
                        )}
                        {isAdmin && (
                          <button
                            className="btn btn-ghost btn-sm"
                            title="Edit school profile"
                            onClick={() => setEditing(s)}
                          >
                            <Pencil size={13} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
              {!filteredSchools.length && (
                <tr>
                  <td colSpan={8} className="empty-state">
                    <Building2 size={22} />
                    {statusFilter === 'all'
                      ? 'No schools registered yet.'
                      : `No ${statusFilter} schools found.`}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {creating && (
        <SchoolFormModal
          suggestedCode={`SCH-${new Date().getFullYear()}-${String(schools.length + 1).padStart(3, '0')}`}
          onClose={() => setCreating(false)}
          onSaved={(newSchool) => {
            setCreating(false);
            notify(`Created School ID ${newSchool.schoolCode}`);
            onRefreshSchools(newSchool.id);
          }}
          notify={notify}
        />
      )}

      {editing && (
        <SchoolFormModal
          school={editing}
          onClose={() => setEditing(null)}
          onSaved={(updated) => {
            setEditing(null);
            notify(`Updated ${updated.schoolCode}`);
            onRefreshSchools(activeSchoolId);
          }}
          notify={notify}
        />
      )}
    </div>
  );
}

function SchoolFormModal({
  school,
  suggestedCode,
  onClose,
  onSaved,
  notify,
}: {
  school?: School;
  suggestedCode?: string;
  onClose: () => void;
  onSaved: (s: School) => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [form, setForm] = useState({
    schoolCode: school?.schoolCode || suggestedCode || 'SCH-2026-002',
    name: school?.name || '',
    board: (school?.board || 'CBSE') as SchoolBoard,
    affiliationNo: school?.affiliationNo || '',
    principalName: school?.principalName || '',
    email: school?.email || '',
    phone: school?.phone || '',
    address: school?.address || '',
    city: school?.city || '',
    state: school?.state || 'Maharashtra',
    academicYear: school?.academicYear || '2026-27',
    seedSampleData: false,
  });
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (school) {
        const updated = await apiRequest<School>(`/api/schools/${school.id}`, {
          method: 'PATCH',
          body: JSON.stringify({
            name: form.name,
            board: form.board,
            affiliationNo: form.affiliationNo,
            principalName: form.principalName,
            email: form.email,
            phone: form.phone,
            address: form.address,
            city: form.city,
            state: form.state,
            academicYear: form.academicYear,
          }),
        });
        onSaved(updated);
      } else {
        const created = await apiRequest<School>('/api/schools', {
          method: 'POST',
          body: JSON.stringify(form),
        });
        onSaved(created);
      }
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Save failed', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      wide
      title={school ? `Edit School — ${school.schoolCode}` : 'Create New School ID'}
      icon={<Building2 size={18} color="#0f766e" />}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving || !form.name.trim()} onClick={submit}>
            {saving ? 'Saving...' : school ? 'Save School Profile' : 'Create School'}
          </button>
        </>
      }
    >
      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label>Unique School ID / Code *</label>
          <input
            className="input mono"
            placeholder="e.g. DPS-PUNE-01"
            value={form.schoolCode}
            disabled={!!school}
            onChange={(e) => setForm({ ...form, schoolCode: e.target.value.toUpperCase() })}
            required
          />
        </div>
        <div className="field">
          <label>Board / Affiliation *</label>
          <select
            className="select"
            value={form.board}
            onChange={(e) => setForm({ ...form, board: e.target.value as SchoolBoard })}
          >
            <option value="CBSE">CBSE</option>
            <option value="ICSE">ICSE</option>
            <option value="STATE_BOARD">State Board</option>
            <option value="IB">IB</option>
            <option value="UNIVERSITY">University / College</option>
            <option value="OTHER">Other</option>
          </select>
        </div>
        <div className="field full">
          <label>Official School Name *</label>
          <input
            className="input"
            placeholder="e.g. Delhi Public School, Pune"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            required
          />
        </div>
        <div className="field">
          <label>Affiliation / Registration No.</label>
          <input
            className="input mono"
            placeholder="e.g. CBSE/1130492"
            value={form.affiliationNo}
            onChange={(e) => setForm({ ...form, affiliationNo: e.target.value })}
          />
        </div>
        <div className="field">
          <label>Academic Year *</label>
          <input
            className="input mono"
            placeholder="2026-27"
            value={form.academicYear}
            onChange={(e) => setForm({ ...form, academicYear: e.target.value })}
            required
          />
        </div>
        <div className="field">
          <label>Principal Name</label>
          <input
            className="input"
            placeholder="e.g. Dr. Anjali Kulkarni"
            value={form.principalName}
            onChange={(e) => setForm({ ...form, principalName: e.target.value })}
          />
        </div>
        <div className="field">
          <label>School Office Phone</label>
          <input
            className="input"
            placeholder="+91 20 2645 8900"
            value={form.phone}
            onChange={(e) => setForm({ ...form, phone: e.target.value })}
          />
        </div>
        <div className="field full">
          <label>Official Email</label>
          <input
            className="input"
            type="email"
            placeholder="office@school.edu.in"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
        </div>
        <div className="field full">
          <label>Street Address (printed on fee receipts)</label>
          <input
            className="input"
            placeholder="14, Deccan Gymkhana, FC Road"
            value={form.address}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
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
          <label>State</label>
          <input
            className="input"
            placeholder="Maharashtra"
            value={form.state}
            onChange={(e) => setForm({ ...form, state: e.target.value })}
          />
        </div>
        {!school && (
          <div className="field full inline-callout">
            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={form.seedSampleData}
                onChange={(e) => setForm({ ...form, seedSampleData: e.target.checked })}
              />
              <span>Load starter sample wings, classes, students &amp; fee invoices for demo (leave unchecked for a blank real school)</span>
            </label>
          </div>
        )}
      </form>
    </Modal>
  );
}
