import React from 'react';
import {
  CheckCircle2, Clock, AlertTriangle, XCircle, RotateCcw,
  ShieldCheck, Calculator, Eye, GraduationCap, BookOpen, PauseCircle,
} from 'lucide-react';

const STATUS_CFG: Record<string, { cls: string; icon?: React.ReactNode }> = {
  ACTIVE: { cls: 'badge-success', icon: <CheckCircle2 size={11} strokeWidth={2.2} /> },
  INACTIVE: { cls: 'badge-neutral', icon: <PauseCircle size={11} strokeWidth={2.2} /> },
  PAID: { cls: 'badge-success', icon: <CheckCircle2 size={11} strokeWidth={2.2} /> },
  SUCCESS: { cls: 'badge-success', icon: <CheckCircle2 size={11} strokeWidth={2.2} /> },
  COMPLETED: { cls: 'badge-success', icon: <CheckCircle2 size={11} strokeWidth={2.2} /> },
  ENROLLED: { cls: 'badge-accent', icon: <BookOpen size={11} strokeWidth={2.2} /> },
  PARTIAL: { cls: 'badge-warning', icon: <Clock size={11} strokeWidth={2.2} /> },
  PENDING: { cls: 'badge-info', icon: <Clock size={11} strokeWidth={2.2} /> },
  WAITLISTED: { cls: 'badge-info', icon: <Clock size={11} strokeWidth={2.2} /> },
  OVERDUE: { cls: 'badge-danger', icon: <AlertTriangle size={11} strokeWidth={2.2} /> },
  FAILED: { cls: 'badge-danger', icon: <XCircle size={11} strokeWidth={2.2} /> },
  SUSPENDED: { cls: 'badge-danger', icon: <XCircle size={11} strokeWidth={2.2} /> },
  REFUNDED: { cls: 'badge-warning', icon: <RotateCcw size={11} strokeWidth={2.2} /> },
  GRADUATED: { cls: 'badge-neutral', icon: <GraduationCap size={11} strokeWidth={2.2} /> },
  WITHDRAWN: { cls: 'badge-neutral', icon: <XCircle size={11} strokeWidth={2.2} /> },
  DROPPED: { cls: 'badge-neutral', icon: <XCircle size={11} strokeWidth={2.2} /> },
  CANCELLED: { cls: 'badge-neutral', icon: <XCircle size={11} strokeWidth={2.2} /> },
  admin: { cls: 'badge-accent', icon: <ShieldCheck size={11} strokeWidth={2.2} /> },
  owner: { cls: 'badge-accent', icon: <ShieldCheck size={11} strokeWidth={2.2} /> },
  accountant: { cls: 'badge-info', icon: <Calculator size={11} strokeWidth={2.2} /> },
  viewer: { cls: 'badge-neutral', icon: <Eye size={11} strokeWidth={2.2} /> },
  ACCEPTED: { cls: 'badge-success', icon: <CheckCircle2 size={11} strokeWidth={2.2} /> },
};

export function StatusBadge({ value }: { value: string }) {
  const cfg = STATUS_CFG[value] ?? { cls: 'badge-neutral' };
  const label = value.replace(/_/g, ' ');
  return (
    <span className={`badge ${cfg.cls}`}>
      {cfg.icon}
      {label}
    </span>
  );
}
