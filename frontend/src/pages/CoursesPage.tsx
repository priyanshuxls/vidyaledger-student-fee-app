import React, { useCallback, useEffect, useState } from 'react';
import { Plus, UserPlus, BookOpen, Users, Layers, Calendar } from 'lucide-react';
import { apiRequest } from '../api';
import { formatDate, formatINR } from '../format';
import { AcademicTerm, Course, Department, Enrollment, Role, Student } from '../types';
import { Modal } from '../components/Modal';
import { StatusBadge } from '../components/StatusBadge';

export function CoursesPage({
  role,
  selectedTerm,
  notify,
}: {
  role: Role;
  selectedTerm: string;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [tab, setTab] = useState<'courses' | 'enrollments' | 'catalog'>('courses');
  const [courses, setCourses] = useState<Course[]>([]);
  const [enrollments, setEnrollments] = useState<Enrollment[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [terms, setTerms] = useState<AcademicTerm[]>([]);
  const [students, setStudents] = useState<Student[]>([]);
  const [loading, setLoading] = useState(true);
  const [showEnroll, setShowEnroll] = useState(false);
  const [showNewCourse, setShowNewCourse] = useState(false);
  const [showNewDept, setShowNewDept] = useState(false);
  const [showNewTerm, setShowNewTerm] = useState(false);

  const canWrite = (role === 'admin' || role === 'owner') || role === 'accountant';
  const isAdmin = role === 'admin' || role === 'owner';

  const load = useCallback(() => {
    setLoading(true);
    const tq = selectedTerm ? `?termId=${encodeURIComponent(selectedTerm)}` : '';
    Promise.all([
      apiRequest<Course[]>(`/api/courses${tq}`),
      apiRequest<Enrollment[]>(`/api/enrollments${tq}`),
      apiRequest<Department[]>('/api/departments'),
      apiRequest<AcademicTerm[]>('/api/terms'),
      apiRequest<Student[]>('/api/students?status=ACTIVE'),
    ])
      .then(([c, e, d, t, s]) => {
        setCourses(c);
        setEnrollments(e);
        setDepartments(d);
        setTerms(t);
        setStudents(s);
      })
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [selectedTerm, notify]);

  useEffect(() => {
    load();
  }, [load]);

  const updateEnrStatus = async (enr: Enrollment, status: Enrollment['status']) => {
    try {
      await apiRequest(`/api/enrollments/${enr.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      });
      notify(`Enrollment marked ${status}`);
      load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Update failed', 'error');
    }
  };

  return (
    <div>
      <div className="toolbar">
        <div className="tabs">
          <button className={`tab ${tab === 'courses' ? 'active' : ''}`} onClick={() => setTab('courses')}>
            <BookOpen size={14} /> Classes ({courses.length})
          </button>
          <button className={`tab ${tab === 'enrollments' ? 'active' : ''}`} onClick={() => setTab('enrollments')}>
            <Users size={14} /> Enrollments ({enrollments.length})
          </button>
          <button className={`tab ${tab === 'catalog' ? 'active' : ''}`} onClick={() => setTab('catalog')}>
            <Layers size={14} /> Wings &amp; Terms
          </button>
        </div>

        <div className="toolbar-group">
          {canWrite && (
            <button className="btn btn-primary" onClick={() => setShowEnroll(true)} disabled={!students.length || !courses.length}>
              <UserPlus size={15} /> Enroll Student
            </button>
          )}
          {isAdmin && (
            <button className="btn btn-secondary" onClick={() => setShowNewCourse(true)} disabled={!departments.length}>
              <Plus size={15} /> New Class
            </button>
          )}
        </div>
      </div>

      {loading ? (
        <div className="empty-state">Loading academic records...</div>
      ) : tab === 'courses' ? (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Class / Program Title</th>
                  <th>Wing</th>
                  <th className="right">Credits</th>
                  <th className="right">Term Fee</th>
                  <th style={{ minWidth: 160 }}>Seat Capacity</th>
                  <th className="right">Seats Left</th>
                </tr>
              </thead>
              <tbody>
                {courses.map((c) => {
                  const pct = c.maxCapacity ? Math.min(100, Math.round(((c.enrolledCount || 0) / c.maxCapacity) * 100)) : 0;
                  return (
                    <tr key={c.id}>
                      <td className="mono" style={{ fontWeight: 600, color: 'var(--accent)' }}>{c.courseCode}</td>
                      <td style={{ fontWeight: 600 }}>{c.title}</td>
                      <td><span className="badge badge-neutral">{c.departmentCode}</span></td>
                      <td className="right mono">{c.credits}</td>
                      <td className="right mono" style={{ fontWeight: 600 }}>{formatINR(c.tuitionFee)}</td>
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <div className="progress-track">
                            <div className={`progress-fill ${pct >= 85 ? 'high' : ''}`} style={{ width: `${pct}%` }} />
                          </div>
                          <span className="mono" style={{ fontSize: 11.5, color: 'var(--text-muted)', minWidth: 42 }}>
                            {c.enrolledCount}/{c.maxCapacity}
                          </span>
                        </div>
                      </td>
                      <td className="right mono">{c.seatsRemaining}</td>
                    </tr>
                  );
                })}
                {!courses.length && (
                  <tr>
                    <td colSpan={7} className="empty-state">
                      <BookOpen size={20} />
                      No classes added yet. Create a wing under Wings &amp; Terms first, then add classes.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : tab === 'enrollments' ? (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Class</th>
                  <th>Term</th>
                  <th>Enrolled On</th>
                  <th>Status</th>
                  {canWrite && <th className="right">Update</th>}
                </tr>
              </thead>
              <tbody>
                {enrollments.map((e) => (
                  <tr key={e.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{e.studentName}</div>
                      <div className="mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>{e.studentCode}</div>
                    </td>
                    <td>
                      <span className="mono" style={{ fontWeight: 600, marginRight: 6 }}>{e.courseCode}</span>
                      {e.courseTitle}
                    </td>
                    <td className="mono">{e.termCode}</td>
                    <td>{formatDate(e.enrolledAt)}</td>
                    <td><StatusBadge value={e.status} /></td>
                    {canWrite && (
                      <td className="right">
                        <select
                          className="select"
                          style={{ height: 30, fontSize: 12 }}
                          value={e.status}
                          onChange={(ev) => updateEnrStatus(e, ev.target.value as Enrollment['status'])}
                        >
                          <option value="ENROLLED">ENROLLED</option>
                          <option value="COMPLETED">COMPLETED</option>
                          <option value="WAITLISTED">WAITLISTED</option>
                          <option value="DROPPED">DROPPED</option>
                        </select>
                      </td>
                    )}
                  </tr>
                ))}
                {!enrollments.length && (
                  <tr><td colSpan={canWrite ? 6 : 5} className="empty-state">No enrollments yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="grid-2">
          <div className="panel">
            <div className="panel-header">
              <div className="panel-title"><Layers size={15} color="#0f766e" /> Wings / Departments</div>
              {isAdmin && (
                <button className="btn btn-secondary btn-sm" onClick={() => setShowNewDept(true)}>
                  <Plus size={13} /> Add Wing
                </button>
              )}
            </div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Code</th><th>Wing Name</th><th>Head</th></tr></thead>
                <tbody>
                  {departments.map((d) => (
                    <tr key={d.id}>
                      <td className="mono" style={{ fontWeight: 700 }}>{d.code}</td>
                      <td>{d.name}</td>
                      <td style={{ color: 'var(--text-secondary)' }}>{d.headName || '—'}</td>
                    </tr>
                  ))}
                  {!departments.length && (
                    <tr><td colSpan={3} className="empty-state">No wings added yet.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <div className="panel-title"><Calendar size={15} color="#0f766e" /> Academic Terms</div>
              {isAdmin && (
                <button className="btn btn-secondary btn-sm" onClick={() => setShowNewTerm(true)}>
                  <Plus size={13} /> Add Term
                </button>
              )}
            </div>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Code</th><th>Period</th><th>Fee Due</th><th>State</th></tr></thead>
                <tbody>
                  {terms.map((t) => (
                    <tr key={t.id}>
                      <td className="mono" style={{ fontWeight: 700 }}>{t.code}</td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{t.name}</div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                          {formatDate(t.startDate)} – {formatDate(t.endDate)}
                        </div>
                      </td>
                      <td>{formatDate(t.feeDueDate)}</td>
                      <td><StatusBadge value={t.isActive ? 'ACTIVE' : 'COMPLETED'} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {showEnroll && (
        <EnrollModal
          students={students}
          courses={courses}
          terms={terms}
          defaultTerm={selectedTerm}
          onClose={() => setShowEnroll(false)}
          onDone={(msg) => {
            setShowEnroll(false);
            notify(msg);
            load();
          }}
          notify={notify}
        />
      )}

      {showNewCourse && (
        <NewCourseModal
          departments={departments}
          onClose={() => setShowNewCourse(false)}
          onDone={() => {
            setShowNewCourse(false);
            notify('Class added successfully');
            load();
          }}
          notify={notify}
        />
      )}

      {showNewDept && (
        <NewDeptModal
          onClose={() => setShowNewDept(false)}
          onDone={() => {
            setShowNewDept(false);
            notify('Wing created successfully');
            load();
          }}
          notify={notify}
        />
      )}

      {showNewTerm && (
        <NewTermModal
          onClose={() => setShowNewTerm(false)}
          onDone={() => {
            setShowNewTerm(false);
            notify('Academic term created');
            load();
          }}
          notify={notify}
        />
      )}
    </div>
  );
}

function EnrollModal({
  students,
  courses,
  terms,
  defaultTerm,
  onClose,
  onDone,
  notify,
}: {
  students: Student[];
  courses: Course[];
  terms: AcademicTerm[];
  defaultTerm: string;
  onClose: () => void;
  onDone: (msg: string) => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const activeTerm = defaultTerm || terms.find((t) => t.isActive)?.id || terms[0]?.id || '';
  const [studentId, setStudentId] = useState(students[0]?.id || '');
  const [courseId, setCourseId] = useState(courses[0]?.id || '');
  const [termId, setTermId] = useState(activeTerm);
  const [discountAmount, setDiscountAmount] = useState('0');
  const [saving, setSaving] = useState(false);

  const selectedCourse = courses.find((c) => c.id === courseId);
  const disc = Math.max(0, Number(discountAmount) || 0);
  const netFee = Math.max(0, (selectedCourse?.tuitionFee || 0) - disc);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiRequest<{ invoice: { invoiceNumber: string; totalAmount: number } }>(
        '/api/enrollments',
        {
          method: 'POST',
          body: JSON.stringify({ studentId, courseId, termId, discountAmount: disc }),
        }
      );
      onDone(`Enrolled & billed ${res.invoice.invoiceNumber} (${formatINR(res.invoice.totalAmount)})`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Enrollment failed', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title="Enroll Student & Generate Fee Invoice"
      icon={<UserPlus size={17} color="#0f766e" />}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving || !studentId || !courseId} onClick={submit}>
            {saving ? 'Processing...' : 'Confirm Enrollment'}
          </button>
        </>
      }
    >
      <form className="form-grid" onSubmit={submit}>
        <div className="field full">
          <label>Student (Active only) *</label>
          <select className="select" value={studentId} onChange={(e) => setStudentId(e.target.value)}>
            {students.map((s) => (
              <option key={s.id} value={s.id}>
                {s.studentCode} — {s.fullName} ({s.departmentCode})
              </option>
            ))}
          </select>
        </div>
        <div className="field full">
          <label>Class / Program *</label>
          <select className="select" value={courseId} onChange={(e) => setCourseId(e.target.value)}>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>
                {c.courseCode} — {c.title} · {formatINR(c.tuitionFee)} ({c.seatsRemaining} seats left)
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Academic Term *</label>
          <select className="select" value={termId} onChange={(e) => setTermId(e.target.value)}>
            {terms.map((t) => (
              <option key={t.id} value={t.id}>{t.code} — {t.name}</option>
            ))}
          </select>
        </div>
        <div className="field">
          <label>Scholarship / Concession (₹)</label>
          <input
            className="input mono"
            type="number"
            min="0"
            max={selectedCourse?.tuitionFee || 0}
            value={discountAmount}
            onChange={(e) => setDiscountAmount(e.target.value)}
          />
        </div>
        <div className="field full inline-callout">
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}>
            <span>Auto-generated Invoice Total</span>
            <strong className="mono" style={{ color: 'var(--accent)', fontSize: 15 }}>
              {formatINR(netFee)}
            </strong>
          </div>
          <div style={{ fontSize: 11.5, color: 'var(--text-muted)', marginTop: 2 }}>
            Prevents duplicate enrollment and enforces seat capacity automatically.
          </div>
        </div>
      </form>
    </Modal>
  );
}

function NewCourseModal({
  departments,
  onClose,
  onDone,
  notify,
}: {
  departments: Department[];
  onClose: () => void;
  onDone: () => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [form, setForm] = useState({
    courseCode: '',
    title: '',
    departmentId: departments[0]?.id || '',
    credits: 4,
    tuitionFee: 30000,
    maxCapacity: 35,
  });
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest('/api/courses', { method: 'POST', body: JSON.stringify(form) });
      onDone();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Failed to create class', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title="Add New Class / Program"
      icon={<BookOpen size={17} color="#0f766e" />}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving} onClick={submit}>
            {saving ? 'Saving...' : 'Create Class'}
          </button>
        </>
      }
    >
      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label>Class Code *</label>
          <input
            className="input mono"
            placeholder="G10-SEC-A"
            value={form.courseCode}
            onChange={(e) => setForm({ ...form, courseCode: e.target.value.toUpperCase() })}
            required
          />
        </div>
        <div className="field">
          <label>Wing / Department *</label>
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
        <div className="field full">
          <label>Class / Program Title *</label>
          <input
            className="input"
            placeholder="Class 10 · Section A"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            required
          />
        </div>
        <div className="field">
          <label>Credits / Subjects</label>
          <input
            className="input mono"
            type="number"
            min="1"
            max="12"
            value={form.credits}
            onChange={(e) => setForm({ ...form, credits: Number(e.target.value) })}
          />
        </div>
        <div className="field">
          <label>Term Tuition Fee (₹)</label>
          <input
            className="input mono"
            type="number"
            min="0"
            value={form.tuitionFee}
            onChange={(e) => setForm({ ...form, tuitionFee: Number(e.target.value) })}
          />
        </div>
        <div className="field">
          <label>Max Seat Capacity</label>
          <input
            className="input mono"
            type="number"
            min="1"
            max="500"
            value={form.maxCapacity}
            onChange={(e) => setForm({ ...form, maxCapacity: Number(e.target.value) })}
          />
        </div>
      </form>
    </Modal>
  );
}

function NewDeptModal({
  onClose,
  onDone,
  notify,
}: {
  onClose: () => void;
  onDone: () => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [headName, setHeadName] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest('/api/departments', {
        method: 'POST',
        body: JSON.stringify({ code, name, headName }),
      });
      onDone();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Failed to create wing', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title="Add Wing / Department"
      icon={<Layers size={17} color="#0f766e" />}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving} onClick={submit}>
            {saving ? 'Saving...' : 'Create Wing'}
          </button>
        </>
      }
    >
      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label>Code *</label>
          <input className="input mono" placeholder="SCI" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} required />
        </div>
        <div className="field">
          <label>Head of Wing</label>
          <input className="input" placeholder="e.g. Dr. Kavita Joshi" value={headName} onChange={(e) => setHeadName(e.target.value)} />
        </div>
        <div className="field full">
          <label>Wing / Department Name *</label>
          <input className="input" placeholder="Science & Computing" value={name} onChange={(e) => setName(e.target.value)} required />
        </div>
      </form>
    </Modal>
  );
}

function NewTermModal({
  onClose,
  onDone,
  notify,
}: {
  onClose: () => void;
  onDone: () => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [form, setForm] = useState({
    code: '2026-T1',
    name: 'Term 1 (Apr–Sep 2026)',
    startDate: '2026-04-06',
    endDate: '2026-09-28',
    feeDueDate: '2026-05-15',
    isActive: true,
  });
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest('/api/terms', { method: 'POST', body: JSON.stringify(form) });
      onDone();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Failed to create term', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title="Add Academic Term"
      icon={<Calendar size={17} color="#0f766e" />}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving} onClick={submit}>
            {saving ? 'Saving...' : 'Create Term'}
          </button>
        </>
      }
    >
      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label>Term Code *</label>
          <input className="input mono" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} required />
        </div>
        <div className="field">
          <label>Fee Due Date *</label>
          <input className="input mono" type="date" value={form.feeDueDate} onChange={(e) => setForm({ ...form, feeDueDate: e.target.value })} required />
        </div>
        <div className="field full">
          <label>Term Name *</label>
          <input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
        </div>
        <div className="field">
          <label>Start Date *</label>
          <input className="input mono" type="date" value={form.startDate} onChange={(e) => setForm({ ...form, startDate: e.target.value })} required />
        </div>
        <div className="field">
          <label>End Date *</label>
          <input className="input mono" type="date" value={form.endDate} onChange={(e) => setForm({ ...form, endDate: e.target.value })} required />
        </div>
      </form>
    </Modal>
  );
}
