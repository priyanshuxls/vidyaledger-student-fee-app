import React, { useEffect, useState } from 'react';
import { History } from 'lucide-react';
import { apiRequest } from '../api';
import { formatDateTime } from '../format';
import { AuditLog } from '../types';

export function AuditLogsPage({
  notify,
}: {
  notify: (msg: string, type?: 'success' | 'error') => void;
}) {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiRequest<AuditLog[]>('/api/audit-logs')
      .then(setLogs)
      .catch((err) => notify(err.message, 'error'))
      .finally(() => setLoading(false));
  }, [notify]);

  return (
    <div className="panel">
      <div className="panel-header">
        <div>
          <div className="panel-title">
            <History size={16} color="#0f766e" />
            Operational Audit Log
          </div>
          <div className="panel-subtitle">Append-only timeline of financial, enrollment, school, and role changes</div>
        </div>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Action</th>
              <th>Entity</th>
              <th>Summary</th>
              <th>Actor</th>
            </tr>
          </thead>
          <tbody>
            {loading && <tr><td colSpan={5} className="empty-state">Loading audit history...</td></tr>}
            {!loading && logs.map((l) => (
              <tr key={l.id}>
                <td style={{ whiteSpace: 'nowrap', fontSize: 12 }}>{formatDateTime(l.createdAt)}</td>
                <td><span className="badge badge-info">{l.action.replace(/_/g, ' ')}</span></td>
                <td className="mono" style={{ fontSize: 12 }}>{l.entityType}</td>
                <td>{l.summary}</td>
                <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{l.actorEmail}</td>
              </tr>
            ))}
            {!loading && !logs.length && (
              <tr>
                <td colSpan={5} className="empty-state">
                  <History size={20} />
                  No audit records yet for this school.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
