import React from 'react';
import { Printer } from 'lucide-react';
import { Payment } from '../types';
import { formatDateTime, formatINR } from '../format';
import { Modal } from './Modal';
import { StatusBadge } from './StatusBadge';

export function ReceiptModal({
  payment,
  onClose,
}: {
  payment: Payment;
  onClose: () => void;
}) {
  return (
    <Modal
      title="Payment Receipt"
      onClose={onClose}
      footer={
        <>
          <button className="btn btn-secondary" onClick={onClose}>
            Close
          </button>
          <button className="btn btn-primary" onClick={() => window.print()}>
            <Printer size={15} /> Print Receipt
          </button>
        </>
      }
    >
      <div className="receipt-box">
        <div className="receipt-header">
          <div>
            <div style={{ fontWeight: 800, fontSize: 18, letterSpacing: '-0.02em' }}>
              VidyaLedger Institute
            </div>
            <div style={{ fontSize: 12, color: '#475569' }}>
              Official Tuition Fee Receipt
            </div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div className="mono" style={{ fontWeight: 700, fontSize: 13 }}>
              {payment.receiptNumber}
            </div>
            <div style={{ marginTop: 4 }}>
              <StatusBadge value={payment.paymentStatus} />
            </div>
          </div>
        </div>

        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Student</span>
          <span style={{ fontWeight: 600 }}>
            {payment.studentName} ({payment.studentCode})
          </span>
        </div>
        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Invoice Reference</span>
          <span className="mono">{payment.invoiceNumber || '—'}</span>
        </div>
        {payment.courseCode && (
          <div className="receipt-row">
            <span style={{ color: '#64748b' }}>Course / Term</span>
            <span>
              {payment.courseCode} {payment.courseTitle ? `— ${payment.courseTitle}` : ''}{' '}
              {payment.termCode ? `(${payment.termCode})` : ''}
            </span>
          </div>
        )}
        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Payment Method</span>
          <span>{payment.paymentMethod.replace(/_/g, ' ')}</span>
        </div>
        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Transaction Reference</span>
          <span className="mono">{payment.transactionRef}</span>
        </div>
        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Paid On</span>
          <span>{formatDateTime(payment.paidAt)}</span>
        </div>
        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Recorded By</span>
          <span>{payment.recordedBy}</span>
        </div>
        {payment.notes && (
          <div className="receipt-row">
            <span style={{ color: '#64748b' }}>Notes</span>
            <span>{payment.notes}</span>
          </div>
        )}

        <div className="receipt-total">
          <span>Amount {payment.paymentStatus === 'REFUNDED' ? 'Refunded' : 'Received'}</span>
          <span className="mono">{formatINR(payment.amount)}</span>
        </div>
      </div>
    </Modal>
  );
}
