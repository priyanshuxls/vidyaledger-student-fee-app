import React, { useEffect, useState } from 'react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
  PieChart, Pie, Cell, Legend,
} from 'recharts';
import {
  Users, IndianRupee, AlertTriangle, TrendingUp, BarChart3, Clock, PieChart as PieIcon,
  BookOpen, Receipt, ArrowRight, Loader2,
} from 'lucide-react';
import { apiRequest } from '../api';
import { formatDate, formatINR, formatINRCompact } from '../format';
import { DashboardData } from '../types';
import { StatusBadge } from '../components/StatusBadge';

const METHOD_COLORS = ['#0f766e', '#14b8a6', '#2563eb', '#d97706', '#64748b'];

export function DashboardPage({
  selectedTerm,
  onNavigate,
}: {
  selectedTerm: string;
  onNavigate: (page: string) => void;
}) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    setError('');
    const q = selectedTerm ? `?termId=${encodeURIComponent(selectedTerm)}` : '';
    apiRequest<DashboardData>(`/api/dashboard${q}`)
      .then(setData)
      .catch((err) => setError(err.message || 'Unable to load dashboard'))
      .finally(() => setLoading(false));
  }, [selectedTerm]);

  if (loading) {
    return (
      <div className="empty-state">
        <Loader2 size={20} />
        Loading financial overview...
      </div>
    );
  }
  if (error) return <div className="alert-banner error">{error}</div>;
  if (!data) return null;

  const { kpis } = data;

  return (
    <div>
      {/* Single outer KPI strip with hairline dividers (no individual nested cards) */}
      <div className="kpi-strip">
        <div className="kpi-cell">
          <div className="kpi-top">
            <span>Total Collected</span>
            <span className="kpi-icon-plain"><IndianRupee size={17} strokeWidth={2.1} /></span>
          </div>
          <div className="kpi-value">{formatINRCompact(kpis.totalCollected)}</div>
          <div className="kpi-foot">{formatINR(kpis.totalCollected)} of {formatINR(kpis.totalBilled)} billed</div>
        </div>

        <div className="kpi-cell">
          <div className="kpi-top">
            <span>Outstanding Fees</span>
            <span className="kpi-icon-plain danger"><AlertTriangle size={17} strokeWidth={2.1} /></span>
          </div>
          <div className="kpi-value" style={{ color: kpis.totalOutstanding > 0 ? 'var(--danger)' : 'var(--text)' }}>
            {formatINRCompact(kpis.totalOutstanding)}
          </div>
          <div className="kpi-foot">{kpis.overdueCount} overdue invoices ({formatINRCompact(kpis.overdueAmount)})</div>
        </div>

        <div className="kpi-cell">
          <div className="kpi-top">
            <span>Collection Rate</span>
            <span className="kpi-icon-plain"><TrendingUp size={17} strokeWidth={2.1} /></span>
          </div>
          <div className="kpi-value">{kpis.collectionRate}%</div>
          <div className="kpi-foot">Across {kpis.totalEnrollments} active enrollments</div>
        </div>

        <div className="kpi-cell">
          <div className="kpi-top">
            <span>Active Students</span>
            <span className="kpi-icon-plain warning"><Users size={17} strokeWidth={2.1} /></span>
          </div>
          <div className="kpi-value">{kpis.activeStudents}</div>
          <div className="kpi-foot">{kpis.totalStudents} total · {kpis.activeCourses} classes offered</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">
                <BarChart3 size={16} color="#0f766e" />
                Fee Revenue by Wing
              </div>
              <div className="panel-subtitle">Collected vs. outstanding balance (₹ INR)</div>
            </div>
          </div>
          <div className="panel-body" style={{ height: 276 }}>
            {data.departmentRevenue.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.departmentRevenue} margin={{ top: 8, right: 8, left: 4, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e3e9e7" vertical={false} />
                  <XAxis dataKey="code" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis tickFormatter={(v) => formatINRCompact(v)} tick={{ fontSize: 11, fill: '#64748b' }} width={64} />
                  <Tooltip formatter={(val: number) => formatINR(val)} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="collected" name="Collected" fill="#0f766e" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="outstanding" name="Outstanding" fill="#e11d48" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">No invoices billed yet for this school.</div>
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">
                <Clock size={16} color="#d97706" />
                Outstanding Fees Aging
              </div>
              <div className="panel-subtitle">Unpaid balances grouped by days past due</div>
            </div>
          </div>
          <div className="panel-body" style={{ height: 276 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.aging} margin={{ top: 8, right: 8, left: 4, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e3e9e7" vertical={false} />
                <XAxis dataKey="bucket" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis tickFormatter={(v) => formatINRCompact(v)} tick={{ fontSize: 11, fill: '#64748b' }} width={64} />
                <Tooltip formatter={(val: number) => formatINR(val)} />
                <Bar dataKey="amount" name="Balance Due" fill="#d97706" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">
                <PieIcon size={16} color="#0f766e" />
                Collections by Payment Mode
              </div>
              <div className="panel-subtitle">Successful fee receipts breakdown</div>
            </div>
          </div>
          <div className="panel-body" style={{ height: 260 }}>
            {data.paymentMethods.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={data.paymentMethods}
                    dataKey="amount"
                    nameKey="method"
                    cx="50%"
                    cy="50%"
                    innerRadius={56}
                    outerRadius={88}
                    paddingAngle={2}
                  >
                    {data.paymentMethods.map((entry, idx) => (
                      <Cell key={entry.method} fill={METHOD_COLORS[idx % METHOD_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip formatter={(val: number) => formatINR(val)} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="empty-state">No payments recorded yet.</div>
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <div className="panel-title">
                <BookOpen size={16} color="#0f766e" />
                Class Seat Utilization
              </div>
              <div className="panel-subtitle">Enrollment vs. maximum capacity</div>
            </div>
            <button className="btn btn-secondary btn-sm" onClick={() => onNavigate('courses')}>
              View all <ArrowRight size={13} />
            </button>
          </div>
          <div className="panel-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {data.courseFill.map((c) => (
              <div key={c.id}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12.5, marginBottom: 4 }}>
                  <span style={{ fontWeight: 600 }}>
                    <span className="mono" style={{ color: 'var(--accent)', marginRight: 6 }}>{c.courseCode}</span>
                    {c.title}
                  </span>
                  <span className="mono" style={{ color: 'var(--text-muted)' }}>
                    {c.enrolled}/{c.capacity}
                  </span>
                </div>
                <div className="progress-track">
                  <div
                    className={`progress-fill ${c.fillPct >= 85 ? 'high' : ''}`}
                    style={{ width: `${c.fillPct}%` }}
                  />
                </div>
              </div>
            ))}
            {!data.courseFill.length && (
              <div className="empty-state">No classes added yet for this school.</div>
            )}
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <div>
            <div className="panel-title">
              <Receipt size={16} color="#0f766e" />
              Recent Fee Receipts
            </div>
            <div className="panel-subtitle">Latest recorded transactions for this school</div>
          </div>
          <button className="btn btn-secondary btn-sm" onClick={() => onNavigate('fees')}>
            Manage Fees <ArrowRight size={13} />
          </button>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Receipt #</th>
                <th>Student</th>
                <th>Invoice</th>
                <th>Mode</th>
                <th>Date</th>
                <th className="right">Amount</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {data.recentPayments.map((p) => (
                <tr key={p.id}>
                  <td className="mono" style={{ fontWeight: 600 }}>{p.receiptNumber}</td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{p.studentName}</div>
                    <div className="mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>{p.studentCode}</div>
                  </td>
                  <td className="mono">{p.invoiceNumber}</td>
                  <td>{p.paymentMethod.replace(/_/g, ' ')}</td>
                  <td>{formatDate(p.paidAt)}</td>
                  <td className="right mono" style={{ fontWeight: 700 }}>{formatINR(p.amount)}</td>
                  <td><StatusBadge value={p.paymentStatus} /></td>
                </tr>
              ))}
              {!data.recentPayments.length && (
                <tr><td colSpan={7} className="empty-state">No recent payments recorded.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
