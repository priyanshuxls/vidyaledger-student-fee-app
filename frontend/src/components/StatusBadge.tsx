import React from 'react';

const STATUS_MAP: Record<string, string> = {
  ACTIVE: 'badge-success',
  PAID: 'badge-success',
  SUCCESS: 'badge-success',
  COMPLETED: 'badge-success',
  ENROLLED: 'badge-accent',
  PARTIAL: 'badge-warning',
  PENDING: 'badge-info',
  WAITLISTED: 'badge-info',
  OVERDUE: 'badge-danger',
  FAILED: 'badge-danger',
  SUSPENDED: 'badge-danger',
  REFUNDED: 'badge-warning',
  GRADUATED: 'badge-neutral',
  WITHDRAWN: 'badge-neutral',
  DROPPED: 'badge-neutral',
  CANCELLED: 'badge-neutral',
  admin: 'badge-accent',
  accountant: 'badge-info',
  viewer: 'badge-neutral',
};

export function StatusBadge({ value }: { value: string }) {
  const cls = STATUS_MAP[value] ?? 'badge-neutral';
  const label = value.replace(/_/g, ' ');
  return <span className={`badge ${cls}`}>{label}</span>;
}
