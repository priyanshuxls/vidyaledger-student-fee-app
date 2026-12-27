import React, { useCallback, useEffect, useState } from 'react';
import { IndianRupee, Receipt, RotateCcw, Search, Percent, FileText } from 'lucide-react';
import { apiRequest } from '../api';
import { formatDate, formatDateTime, formatINR } from '../format';
import { FeeInvoice, Payment, Role, School } from '../types';
import { Modal } from '../components/Modal';
import { ReceiptModal } from '../components/ReceiptModal';
import { StatusBadge } from '../components/StatusBadge';

export function FeesPage({
  role,
  school,
  selectedTerm,
  notify,
}: {
  role: Role;
  school?: School | null;
  selectedTerm: string;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [tab, setTab] = useState<'invoices' | 'payments'>('invoices');
  const [invoices, setInvoices] = useState<FeeInvoice[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [methodFilter, setMethodFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [payInvoice, setPayInvoice] = useState<FeeInvoice | null>(null);
  const [discountInv, setDiscountInv] = useState<FeeInvoice | null>(null);
  const [receipt, setReceipt] = useState<Payment | null>(null);

  const canWrite = (role === 'admin' || role === 'owner') || role === 'accountant';

  const load = useCallback(() => {
    setLoading(true);
    const invParams = new URLSearchParams();
    if (selectedTerm) invParams.set('termId', selectedTerm);
    if (statusFilter) invParams.set('status', statusFilter);
    if (search.trim()) invParams.set('search', search.trim());

    const payParams = new URLSearchParams();
    if (methodFilter) payParams.set('method', methodFilter);

    Promise.all([
      apiRequest<FeeInvoice[]>(`/api/invoices?${invParams.toString()}`),
      apiRequest<Payment[]>(`/api/payments?${payParams.toString()}`),
    ])
      .then(([inv, pay]) => {
        setInvoices(inv);
        setPayments(pay);
      })
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [selectedTerm, statusFilter, search, methodFilter, notify]);

  useEffect(() => {
    const t = setTimeout(load, 160);
    return () => clearTimeout(t);
  }, [load]);

  const handleRefund = async (p: Payment) => {
    if (!window.confirm(`Refund ${formatINR(p.amount)} for receipt ${p.receiptNumber}?`)) return;
    try {
      await apiRequest(`/api/payments/${p.id}/refund`, {
        method: 'POST',
        body: JSON.stringify({ notes: 'Refunded by school accounts desk' }),
      });
      notify(`Refunded ${p.receiptNumber}`);
      load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Refund failed', 'error');
    }
  };

  return (
    <div>
      <div className="toolbar">
        <div className="tabs">
          <button className={`tab ${tab === 'invoices' ? 'active' : ''}`} onClick={() => setTab('invoices')}>
            <FileText size={14} /> Fee Invoices ({invoices.length})
          </button>
          <button className={`tab ${tab === 'payments' ? 'active' : ''}`} onClick={() => setTab('payments')}>
            <Receipt size={14} /> Payment History ({payments.length})
          </button>
        </div>

        <div className="toolbar-group">
          {tab === 'invoices' ? (
            <>
              <div className="search-wrap">
                <Search size={15} />
                <input
                  className="input"
                  placeholder="Invoice #, student, class..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <select className="select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
                <option value="">All Statuses</option>
                <option value="OVERDUE">OVERDUE</option>
                <option value="PARTIAL">PARTIAL</option>
                <option value="PENDING">PENDING</option>
                <option value="PAID">PAID</option>
                <option value="CANCELLED">CANCELLED</option>
              </select>
            </>
          ) : (
            <select className="select" value={methodFilter} onChange={(e) => setMethodFilter(e.target.value)}>
              <option value="">All Methods</option>
              <option value="UPI">UPI</option>
              <option value="BANK_TRANSFER">BANK TRANSFER (NEFT/RTGS)</option>
              <option value="CARD">CARD</option>
              <option value="CASH">CASH</option>
              <option value="CHEQUE">CHEQUE</option>
            </select>
          )}
        </div>
      </div>

      {loading ? (
        <div className="empty-state">Loading fee ledger...</div>
      ) : tab === 'invoices' ? (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Invoice #</th>
                  <th>Student</th>
                  <th>Class</th>
                  <th className="right">Total</th>
                  <th className="right">Paid</th>
                  <th className="right">Balance</th>
                  <th>Due Date</th>
                  <th>Status</th>
                  {canWrite && <th className="right">Actions</th>}
                </tr>
              </thead>
              <tbody>
                {invoices.map((inv) => (
                  <tr key={inv.id}>
                    <td className="mono" style={{ fontWeight: 600 }}>{inv.invoiceNumber}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{inv.studentName}</div>
                      <div className="mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>{inv.studentCode}</div>
                    </td>
                    <td>
                      <span className="mono" style={{ fontWeight: 600 }}>{inv.courseCode}</span>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{inv.termCode}</div>
                    </td>
                    <td className="right mono">
                      {formatINR(inv.totalAmount)}
                      {inv.discountAmount > 0 && (
                        <div style={{ fontSize: 10.5, color: 'var(--success)' }}>−{formatINR(inv.discountAmount)} disc</div>
                      )}
                    </td>
                    <td className="right mono">{formatINR(inv.amountPaid)}</td>
                    <td className="right mono" style={{ fontWeight: 700, color: inv.balanceDue > 0 ? 'var(--danger)' : 'var(--text-muted)' }}>
                      {formatINR(inv.balanceDue)}
                    </td>
                    <td>
                      <div>{formatDate(inv.dueDate)}</div>
                      {(inv.daysOverdue || 0) > 0 && (
                        <div style={{ fontSize: 11, color: 'var(--danger)', fontWeight: 600 }}>
                          {inv.daysOverdue}d overdue
                        </div>
                      )}
                    </td>
                    <td><StatusBadge value={inv.status} /></td>
                    {canWrite && (
                      <td className="right">
                        {inv.status !== 'CANCELLED' && inv.balanceDue > 0 && (
                          <div style={{ display: 'inline-flex', gap: 4 }}>
                            <button className="btn btn-primary btn-sm" onClick={() => setPayInvoice(inv)}>
                              <IndianRupee size={12} /> Pay
                            </button>
                            <button className="btn btn-secondary btn-sm" title="Apply discount" onClick={() => setDiscountInv(inv)}>
                              <Percent size={12} />
                            </button>
                          </div>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
                {!invoices.length && (
                  <tr><td colSpan={canWrite ? 9 : 8} className="empty-state">No invoices found.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Receipt #</th>
                  <th>Student</th>
                  <th>Invoice</th>
                  <th>Mode &amp; Ref</th>
                  <th>Paid On</th>
                  <th className="right">Amount</th>
                  <th>Status</th>
                  <th className="right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((p) => (
                  <tr key={p.id}>
                    <td className="mono" style={{ fontWeight: 600 }}>{p.receiptNumber}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{p.studentName}</div>
                      <div className="mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>{p.studentCode}</div>
                    </td>
                    <td className="mono">{p.invoiceNumber}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{p.paymentMethod.replace(/_/g, ' ')}</div>
                      <div className="mono" style={{ fontSize: 11, color: 'var(--text-muted)' }}>{p.transactionRef}</div>
                    </td>
                    <td>{formatDateTime(p.paidAt)}</td>
                    <td className="right mono" style={{ fontWeight: 700 }}>{formatINR(p.amount)}</td>
                    <td><StatusBadge value={p.paymentStatus} /></td>
                    <td className="right">
                      <div style={{ display: 'inline-flex', gap: 4 }}>
                        <button className="btn btn-secondary btn-sm" onClick={() => setReceipt(p)}>
                          <Receipt size={12} /> Receipt
                        </button>
                        {canWrite && p.paymentStatus === 'SUCCESS' && (
                          <button className="btn btn-danger btn-sm" title="Refund payment" onClick={() => handleRefund(p)}>
                            <RotateCcw size={12} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {!payments.length && (
                  <tr><td colSpan={8} className="empty-state">No payment records found.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {payInvoice && (
        <RecordPaymentModal
          invoice={payInvoice}
          onClose={() => setPayInvoice(null)}
          onSaved={(p) => {
            setPayInvoice(null);
            notify(`Recorded ${p.receiptNumber} (${formatINR(p.amount)})`);
            load();
          }}
          notify={notify}
        />
      )}

      {discountInv && (
        <DiscountModal
          invoice={discountInv}
          onClose={() => setDiscountInv(null)}
          onSaved={() => {
            setDiscountInv(null);
            notify(`Updated discount on ${discountInv.invoiceNumber}`);
            load();
          }}
          notify={notify}
        />
      )}

      {receipt && <ReceiptModal payment={receipt} school={school} onClose={() => setReceipt(null)} />}
    </div>
  );
}

function RecordPaymentModal({
  invoice,
  onClose,
  onSaved,
  notify,
}: {
  invoice: FeeInvoice;
  onClose: () => void;
  onSaved: (p: Payment) => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [amount, setAmount] = useState(String(invoice.balanceDue));
  const [paymentMethod, setPaymentMethod] = useState<Payment['paymentMethod']>('UPI');
  const [transactionRef, setTransactionRef] = useState('');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await apiRequest<{ payment: Payment }>('/api/payments', {
        method: 'POST',
        body: JSON.stringify({
          invoiceId: invoice.id,
          amount: Number(amount),
          paymentMethod,
          transactionRef,
          notes,
        }),
      });
      onSaved(res.payment);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Payment failed', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title={`Record Payment — ${invoice.invoiceNumber}`}
      icon={<IndianRupee size={17} color="#0f766e" />}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving} onClick={submit}>
            {saving ? 'Recording...' : 'Confirm Payment'}
          </button>
        </>
      }
    >
      <div className="inline-callout" style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <div style={{ fontWeight: 700 }}>{invoice.studentName}</div>
          <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>{invoice.courseCode} · {invoice.termCode}</div>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Balance Due</div>
          <div className="mono" style={{ fontWeight: 800, color: 'var(--danger)', fontSize: 16 }}>
            {formatINR(invoice.balanceDue)}
          </div>
        </div>
      </div>

      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label>Amount (₹) *</label>
          <input
            className="input mono"
            type="number"
            min="1"
            max={invoice.balanceDue}
            step="0.01"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            required
          />
        </div>
        <div className="field">
          <label>Payment Mode *</label>
          <select
            className="select"
            value={paymentMethod}
            onChange={(e) => setPaymentMethod(e.target.value as Payment['paymentMethod'])}
          >
            <option value="UPI">UPI</option>
            <option value="BANK_TRANSFER">BANK TRANSFER (NEFT/RTGS)</option>
            <option value="CARD">CARD</option>
            <option value="CASH">CASH</option>
            <option value="CHEQUE">CHEQUE</option>
          </select>
        </div>
        <div className="field full">
          <label>Transaction / UTR Reference</label>
          <input
            className="input mono"
            placeholder="Auto-generated if left blank"
            value={transactionRef}
            onChange={(e) => setTransactionRef(e.target.value)}
          />
        </div>
        <div className="field full">
          <label>Notes</label>
          <input
            className="input"
            placeholder="e.g. Term fee installment #2"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
        </div>
      </form>
    </Modal>
  );
}

function DiscountModal({
  invoice,
  onClose,
  onSaved,
  notify,
}: {
  invoice: FeeInvoice;
  onClose: () => void;
  onSaved: () => void;
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [discountAmount, setDiscountAmount] = useState(String(invoice.discountAmount));
  const [dueDate, setDueDate] = useState(invoice.dueDate);
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await apiRequest(`/api/invoices/${invoice.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          discountAmount: Number(discountAmount),
          dueDate,
        }),
      });
      onSaved();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Update failed', 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      title={`Adjust Invoice — ${invoice.invoiceNumber}`}
      icon={<Percent size={17} color="#0f766e" />}
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn btn-primary" disabled={saving} onClick={submit}>
            {saving ? 'Updating...' : 'Save Adjustment'}
          </button>
        </>
      }
    >
      <form className="form-grid" onSubmit={submit}>
        <div className="field">
          <label>Base Tuition Fee</label>
          <input className="input mono" value={formatINR(invoice.baseAmount)} disabled />
        </div>
        <div className="field">
          <label>Already Paid</label>
          <input className="input mono" value={formatINR(invoice.amountPaid)} disabled />
        </div>
        <div className="field">
          <label>Scholarship / Concession (₹)</label>
          <input
            className="input mono"
            type="number"
            min="0"
            max={invoice.baseAmount}
            value={discountAmount}
            onChange={(e) => setDiscountAmount(e.target.value)}
            required
          />
        </div>
        <div className="field">
          <label>Due Date</label>
          <input
            className="input mono"
            type="date"
            value={dueDate}
            onChange={(e) => setDueDate(e.target.value)}
            required
          />
        </div>
      </form>
    </Modal>
  );
}
