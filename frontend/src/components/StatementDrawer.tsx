import React, { useEffect, useState } from 'react';
import { X, Mail, Phone, MapPin, FileText, Receipt, IdCard, Loader2 } from 'lucide-react';
import { apiRequest } from '../api';
import { formatDate, formatINR } from '../format';
import { Enrollment, FeeInvoice, Payment, Student } from '../types';
import { StatusBadge } from './StatusBadge';

interface StatementPayload {
  student: Student;
  summary: { totalBilled: number; totalPaid: number; balanceDue: number };
  enrollments: Enrollment[];
  invoices: FeeInvoice[];
  payments: Payment[];
}

export function StatementDrawer({
  studentId,
  onClose,
}: {
  studentId: string;
  onClose: () => void;
}) {
  const [data, setData] = useState<StatementPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    setError('');
    apiRequest<StatementPayload>(`/api/students/${studentId}/statement`)
      .then(setData)
      .catch((err) => setError(err.message || 'Failed to load statement'))
      .finally(() => setLoading(false));
  }, [studentId]);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div>
            <h3 className="modal-title">
              <IdCard size={18} color="#0f766e" />
              Student Fee Statement
            </h3>
            <p className="panel-subtitle">Enrollment history and complete payment ledger</p>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Close drawer">
            <X size={16} />
          </button>
        </div>

        <div className="modal-body flush">
          {loading && (
            <div className="empty-state">
              <Loader2 size={20} />
              Loading student ledger...
            </div>
          )}
          {error && (
            <div style={{ padding: 20 }}>
              <div className="alert-banner error">{error}</div>
            </div>
          )}
          {data && (
            <>
              {/* Flat header section (no nested card) */}
              <div className="drawer-section">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
                  <div>
                    <div className="mono" style={{ fontSize: 11.5, color: 'var(--accent)', fontWeight: 600 }}>
                      {data.student.studentCode} · {data.student.departmentCode}
                    </div>
                    <h4 style={{ fontSize: 20, fontWeight: 800, marginTop: 2, letterSpacing: '-0.02em' }}>
                      {data.student.fullName}
                    </h4>
                  </div>
                  <StatusBadge value={data.student.status} />
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, marginTop: 12, fontSize: 12.5, color: 'var(--text-secondary)' }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                    <Mail size={13} color="#64748b" /> {data.student.email}
                  </span>
                  {data.student.phone && (
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                      <Phone size={13} color="#64748b" /> {data.student.phone}
                    </span>
                  )}
                  {data.student.city && (
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                      <MapPin size={13} color="#64748b" /> {data.student.city}
                    </span>
                  )}
                </div>
              </div>

              {/* Flat hairline-divided summary strip (no nested KPI cards!) */}
              <div className="summary-strip">
                <div className="summary-cell">
                  <div className="summary-label">Total Billed</div>
                  <div className="summary-value mono">{formatINR(data.summary.totalBilled)}</div>
                </div>
                <div className="summary-cell">
                  <div className="summary-label">Total Paid</div>
                  <div className="summary-value mono" style={{ color: 'var(--success)' }}>
                    {formatINR(data.summary.totalPaid)}
                  </div>
                </div>
                <div className="summary-cell">
                  <div className="summary-label">Balance Due</div>
                  <div className="summary-value mono" style={{ color: data.summary.balanceDue > 0 ? 'var(--danger)' : 'var(--text)' }}>
                    {formatINR(data.summary.balanceDue)}
                  </div>
                </div>
              </div>

              {/* Flat invoice table section */}
              <div className="drawer-section" style={{ paddingLeft: 0, paddingRight: 0 }}>
                <div className="drawer-section-title" style={{ paddingLeft: 22 }}>
                  <FileText size={13} /> Fee Invoices ({data.invoices.length})
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Invoice</th>
                        <th>Class / Term</th>
                        <th className="right">Total</th>
                        <th className="right">Balance</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.invoices.map((inv) => (
                        <tr key={inv.id}>
                          <td>
                            <div className="mono" style={{ fontWeight: 600 }}>{inv.invoiceNumber}</div>
                            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Due {formatDate(inv.dueDate)}</div>
                          </td>
                          <td>{inv.courseCode} ({inv.termCode})</td>
                          <td className="right mono">{formatINR(inv.totalAmount)}</td>
                          <td className="right mono">{formatINR(inv.balanceDue)}</td>
                          <td><StatusBadge value={inv.status} /></td>
                        </tr>
                      ))}
                      {!data.invoices.length && (
                        <tr><td colSpan={5} className="empty-state">No invoices issued yet.</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Flat payment table section */}
              <div className="drawer-section" style={{ paddingLeft: 0, paddingRight: 0 }}>
                <div className="drawer-section-title" style={{ paddingLeft: 22 }}>
                  <Receipt size={13} /> Payment History ({data.payments.length})
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Receipt</th>
                        <th>Mode</th>
                        <th className="right">Amount</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.payments.map((p) => (
                        <tr key={p.id}>
                          <td>
                            <div className="mono" style={{ fontWeight: 600 }}>{p.receiptNumber}</div>
                            <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{formatDate(p.paidAt)}</div>
                          </td>
                          <td>{p.paymentMethod.replace(/_/g, ' ')}</td>
                          <td className="right mono">{formatINR(p.amount)}</td>
                          <td><StatusBadge value={p.paymentStatus} /></td>
                        </tr>
                      ))}
                      {!data.payments.length && (
                        <tr><td colSpan={4} className="empty-state">No payments recorded yet.</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
