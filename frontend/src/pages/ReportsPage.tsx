import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { apiRequest } from '../api';
import { downloadCSV, formatDate, formatINR } from '../format';
import { StatusBadge } from '../components/StatusBadge';

type ReportTab = 'outstanding' | 'course-enrollment' | 'payments' | 'defaulters';

export function ReportsPage({
  selectedTerm,
  notify,
}: {
  selectedTerm: string;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [tab, setTab] = useState<ReportTab>('outstanding');
  const [rows, setRows] = useState<Record<string, unknown>[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const q = selectedTerm ? `?termId=${encodeURIComponent(selectedTerm)}` : '';
    apiRequest<{ rows: Record<string, unknown>[] }>(`/api/reports/${tab}${q}`)
      .then((res) => setRows(res.rows || []))
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [tab, selectedTerm, notify]);

  const exportCsv = () => {
    if (!rows.length) {
      notify('No rows available to export', 'error');
      return;
    }
    downloadCSV(`vidyaledger-${tab}.csv`, rows);
    notify(`Exported ${rows.length} rows to CSV`);
  };

  return (
    <div>
      <div className="toolbar">
        <div className="tabs">
          <button className={`tab ${tab === 'outstanding' ? 'active' : ''}`} onClick={() => setTab('outstanding')}>
            Outstanding Fees
          </button>
          <button className={`tab ${tab === 'course-enrollment' ? 'active' : ''}`} onClick={() => setTab('course-enrollment')}>
            Course Enrollment
          </button>
          <button className={`tab ${tab === 'payments' ? 'active' : ''}`} onClick={() => setTab('payments')}>
            Payment History
          </button>
          <button className={`tab ${tab === 'defaulters' ? 'active' : ''}`} onClick={() => setTab('defaulters')}>
            Defaulters Summary
          </button>
        </div>

        <button className="btn btn-secondary" onClick={exportCsv} disabled={!rows.length}>
          <Download size={15} /> Export CSV
        </button>
      </div>

      <div className="card">
        <div className="table-wrap">
          {loading ? (
            <div className="empty-state">Generating report...</div>
          ) : !rows.length ? (
            <div className="empty-state">No records match the selected term.</div>
          ) : tab === 'outstanding' ? (
            <table>
              <thead>
                <tr>
                  <th>Invoice #</th>
                  <th>Student</th>
                  <th>Course</th>
                  <th>Due Date</th>
                  <th>Aging</th>
                  <th className="right">Total</th>
                  <th className="right">Paid</th>
                  <th className="right">Balance</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td className="mono" style={{ fontWeight: 600 }}>{String(r.invoiceNumber)}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{String(r.studentName)}</div>
                      <div className="mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>{String(r.studentCode)}</div>
                    </td>
                    <td>{String(r.courseCode)} ({String(r.termCode)})</td>
                    <td>{formatDate(String(r.dueDate))}</td>
                    <td>
                      <span className={`badge ${Number(r.daysOverdue) > 30 ? 'badge-danger' : Number(r.daysOverdue) > 0 ? 'badge-warning' : 'badge-neutral'}`}>
                        {String(r.agingBucket)}
                      </span>
                    </td>
                    <td className="right mono">{formatINR(Number(r.totalAmount))}</td>
                    <td className="right mono">{formatINR(Number(r.amountPaid))}</td>
                    <td className="right mono" style={{ fontWeight: 700, color: 'var(--danger)' }}>{formatINR(Number(r.balanceDue))}</td>
                    <td><StatusBadge value={String(r.status)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : tab === 'course-enrollment' ? (
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Course Title</th>
                  <th>Dept</th>
                  <th className="right">Enrolled</th>
                  <th className="right">Capacity</th>
                  <th className="right">Seats Left</th>
                  <th className="right">Billed</th>
                  <th className="right">Collected</th>
                  <th className="right">Outstanding</th>
                  <th className="right">Rate</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td className="mono" style={{ fontWeight: 600, color: 'var(--accent)' }}>{String(r.courseCode)}</td>
                    <td style={{ fontWeight: 600 }}>{String(r.courseTitle)}</td>
                    <td><span className="badge badge-neutral">{String(r.departmentCode)}</span></td>
                    <td className="right mono">{String(r.enrolled)}</td>
                    <td className="right mono">{String(r.capacity)}</td>
                    <td className="right mono">{String(r.seatsLeft)}</td>
                    <td className="right mono">{formatINR(Number(r.totalBilled))}</td>
                    <td className="right mono" style={{ color: 'var(--success)' }}>{formatINR(Number(r.totalCollected))}</td>
                    <td className="right mono" style={{ color: Number(r.outstanding) > 0 ? 'var(--danger)' : 'var(--text-muted)' }}>
                      {formatINR(Number(r.outstanding))}
                    </td>
                    <td className="right mono" style={{ fontWeight: 700 }}>{String(r.collectionRate)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : tab === 'payments' ? (
            <table>
              <thead>
                <tr>
                  <th>Receipt #</th>
                  <th>Invoice</th>
                  <th>Student</th>
                  <th>Course</th>
                  <th>Mode</th>
                  <th>Ref #</th>
                  <th>Date</th>
                  <th className="right">Amount</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td className="mono" style={{ fontWeight: 600 }}>{String(r.receiptNumber)}</td>
                    <td className="mono">{String(r.invoiceNumber)}</td>
                    <td>{String(r.studentName)}</td>
                    <td>{String(r.courseCode)}</td>
                    <td>{String(r.paymentMethod).replace(/_/g, ' ')}</td>
                    <td className="mono" style={{ fontSize: 12 }}>{String(r.transactionRef)}</td>
                    <td>{formatDate(String(r.paidAt))}</td>
                    <td className="right mono" style={{ fontWeight: 700 }}>{formatINR(Number(r.amount))}</td>
                    <td><StatusBadge value={String(r.paymentStatus)} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Roll #</th>
                  <th>Student</th>
                  <th>Dept</th>
                  <th>Contact</th>
                  <th className="right">Overdue Invoices</th>
                  <th className="right">Max Days Past Due</th>
                  <th className="right">Total Overdue</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    <td className="mono" style={{ fontWeight: 600 }}>{String(r.studentCode)}</td>
                    <td style={{ fontWeight: 600 }}>{String(r.studentName)}</td>
                    <td><span className="badge badge-neutral">{String(r.departmentCode)}</span></td>
                    <td>
                      <div style={{ fontSize: 12 }}>{String(r.email)}</div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{String(r.phone || '')}</div>
                    </td>
                    <td className="right mono">{String(r.overdueInvoices)}</td>
                    <td className="right mono" style={{ color: 'var(--danger)', fontWeight: 600 }}>{String(r.maxDaysOverdue)} days</td>
                    <td className="right mono" style={{ fontWeight: 800, color: 'var(--danger)' }}>{formatINR(Number(r.totalOverdue))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
