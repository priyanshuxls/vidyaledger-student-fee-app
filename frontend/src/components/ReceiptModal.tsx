import React from 'react';
import { Printer, Receipt } from 'lucide-react';
import { Payment, School } from '../types';
import { formatDateTime, formatINR } from '../format';
import { Modal } from './Modal';
import { StatusBadge } from './StatusBadge';

export function ReceiptModal({
  payment,
  school,
  onClose,
}: {
  payment: Payment;
  school?: School | null;
  onClose: () => void;
}) {
  const schoolName = school?.name || 'Vidya Public School';
  const schoolCode = school?.schoolCode || 'SCH-VPS-001';
  const locationLine = [school?.address, school?.city, school?.state].filter(Boolean).join(', ');
  const boardLine = [
    school?.board ? school.board.replace(/_/g, ' ') : '',
    school?.affiliationNo ? `Aff. No: ${school.affiliationNo}` : '',
    school?.academicYear ? `AY ${school.academicYear}` : '',
  ]
    .filter(Boolean)
    .join(' · ');

  return (
    <Modal
      title="Official Fee Receipt"
      icon={<Receipt size={17} color="#0f766e" />}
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
              {schoolName}
            </div>
            <div className="mono" style={{ fontSize: 11.5, color: '#0f766e', fontWeight: 600, marginTop: 2 }}>
              School ID: {schoolCode}
            </div>
            {boardLine && (
              <div style={{ fontSize: 11.5, color: '#475569', marginTop: 2 }}>{boardLine}</div>
            )}
            {locationLine && (
              <div style={{ fontSize: 11.5, color: '#64748b', marginTop: 1 }}>{locationLine}</div>
            )}
            {school?.phone && (
              <div style={{ fontSize: 11.5, color: '#64748b' }}>Tel: {school.phone}</div>
            )}
          </div>
          <div style={{ textAlign: 'right' }}>
            <div style={{ fontSize: 10.5, textTransform: 'uppercase', letterSpacing: '0.06em', color: '#64748b', fontWeight: 700 }}>
              Receipt #
            </div>
            <div className="mono" style={{ fontWeight: 700, fontSize: 13 }}>
              {payment.receiptNumber}
            </div>
            <div style={{ marginTop: 6 }}>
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
            <span style={{ color: '#64748b' }}>Class / Term</span>
            <span>
              {payment.courseCode} {payment.courseTitle ? `— ${payment.courseTitle}` : ''}{' '}
              {payment.termCode ? `(${payment.termCode})` : ''}
            </span>
          </div>
        )}
        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Payment Mode</span>
          <span>{payment.paymentMethod.replace(/_/g, ' ')}</span>
        </div>
        <div className="receipt-row">
          <span style={{ color: '#64748b' }}>Transaction / UTR Ref</span>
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
