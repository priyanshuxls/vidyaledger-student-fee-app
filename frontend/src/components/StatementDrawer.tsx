import React, { useEffect, useState } from 'react';
import { X, Mail, Phone, MapPin } from 'lucide-react';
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
            <h3 className="modal-title">Student Fee Statement</h3>
            <p className="card-subtitle">Complete enrollment and payment ledger</p>
          </div>
          <button className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Close drawer">
            <X size={16} />
          </button>
        </div>

        <div className="modal-body" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          {loading && <div className="empty-state">Loading student ledger...</div>}
          {error && <div className="alert-banner error">{error}</div>}
          {data && (
            <>
              <div className="card" style={{ padding: 16 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
                  <div>
                    <div className="mono" style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>
                      {data.student.studentCode} · {data.student.departmentCode}
                    </div>
                    <h4 style={{ fontSize: 18, fontWeight: 700, marginTop: 2 }}>{data.student.fullName}</h4>
                  </div>
                  <StatusBadge value={data.student.status} />
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginTop: 12, fontSize: 12.5, color: 'var(--text-secondary)' }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                    <Mail size={13} /> {data.student.email}
                  </span>
                  {data.student.phone && (
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                      <Phone size={13} /> {data.student.phone}
                    </span>
                  )}
                  {data.student.city && (
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}>
                      <MapPin size={13} /> {data.student.city}
                    </span>
                  )}
                </div>
              </div>

              <div className="grid-3">
                <div className="card" style={{ padding: 14 }}>
                  <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>Total Billed</div>
                  <div className="mono" style={{ fontSize: 19, fontWeight: 800, marginTop: 4 }}>
                    {formatINR(data.summary.totalBilled)}
                  </div>
                </div>
                <div className="card" style={{ padding: 14 }}>
                  <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>Total Paid</div>
                  <div className="mono" style={{ fontSize: 19, fontWeight: 800, color: 'var(--success)', marginTop: 4 }}>
                    {formatINR(data.summary.totalPaid)}
                  </div>
                </div>
                <div className="card" style={{ padding: 14 }}>
                  <div style={{ fontSize: 11.5, color: 'var(--text-muted)', fontWeight: 600 }}>Balance Due</div>
                  <div className="mono" style={{ fontSize: 19, fontWeight: 800, color: data.summary.balanceDue > 0 ? 'var(--danger)' : 'var(--text)', marginTop: 4 }}>
                    {formatINR(data.summary.balanceDue)}
                  </div>
                </div>
              </div>

              <div className="card">
                <div className="card-header">
                  <div className="card-title">Fee Invoices ({data.invoices.length})</div>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Invoice</th>
                        <th>Course</th>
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
                        <tr><td colSpan={5} className="empty-state">No invoices yet.</td></tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card">
                <div className="card-header">
                  <div className="card-title">Payment History ({data.payments.length})</div>
                </div>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Receipt</th>
                        <th>Method</th>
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
                        <tr><td colSpan={4} className="empty-state">No payments recorded.</td></tr>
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
