import React, { useState, useEffect, useMemo } from 'react';

export function getDeviceId() {
  if (typeof window === 'undefined' || !window.localStorage) {
    return 'anonymous_device';
  }
  let id = localStorage.getItem('ai_interviewer_device_id');
  if (!id) {
    id = typeof crypto !== 'undefined' && crypto.randomUUID
      ? crypto.randomUUID()
      : 'dev_' + Math.random().toString(36).substring(2, 10) + Math.random().toString(36).substring(2, 10);
    localStorage.setItem('ai_interviewer_device_id', id);
  }
  return id;
}

export default function PracticeHistoryView({ onBack }) {
  const [deviceId] = useState(() => getDeviceId());
  const [historyItems, setHistoryItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [roleFilter, setRoleFilter] = useState('ALL');
  const [insights, setInsights] = useState(null);
  const [selectedReport, setSelectedReport] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [deleteError, setDeleteError] = useState(null);

  // Fetch history list & insights
  const fetchHistory = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`/history?device_id=${encodeURIComponent(deviceId)}&limit=50`);
      if (!res.ok) {
        throw new Error(`Failed to load history: HTTP ${res.status}`);
      }
      const data = await res.json();
      setHistoryItems(Array.isArray(data) ? data : []);
    } catch (err) {
      setError(err.message || 'Failed to connect to history service.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, [deviceId]);

  // Compute or fetch insights whenever history or roleFilter changes
  useEffect(() => {
    const fetchInsights = async () => {
      try {
        const queryRole = roleFilter !== 'ALL' ? `&role=${encodeURIComponent(roleFilter)}` : '';
        const res = await fetch(`/history/insights?device_id=${encodeURIComponent(deviceId)}${queryRole}`);
        if (res.ok) {
          const ins = await res.json();
          setInsights(ins);
        }
      } catch {
        // Non-blocking fallback
      }
    };
    if (historyItems.length > 0) {
      fetchInsights();
    } else {
      setInsights(null);
    }
  }, [deviceId, historyItems, roleFilter]);

  // Roles present in history
  const availableRoles = useMemo(() => {
    const set = new Set();
    historyItems.forEach(it => {
      if (it.role) set.add(it.role);
    });
    return Array.from(set);
  }, [historyItems]);

  // Filtered items (newest first)
  const filteredItems = useMemo(() => {
    if (roleFilter === 'ALL') return historyItems;
    return historyItems.filter(it => it.role?.toLowerCase() === roleFilter.toLowerCase());
  }, [historyItems, roleFilter]);

  // Items for chart (chronological, oldest to newest)
  const chartItems = useMemo(() => {
    return [...filteredItems].reverse();
  }, [filteredItems]);

  // Open report
  const handleOpenReport = async (sessionId) => {
    try {
      const res = await fetch(`/history/${encodeURIComponent(sessionId)}?device_id=${encodeURIComponent(deviceId)}`);
      if (!res.ok) {
        throw new Error(`Failed to fetch report: HTTP ${res.status}`);
      }
      const data = await res.json();
      setSelectedReport(data);
    } catch (err) {
      alert(`Could not load report: ${err.message}`);
    }
  };

  // Delete item with confirmation
  const handleDeleteItem = async (sessionId) => {
    const confirmed = window.confirm(
      'Are you sure you want to delete this practice session? This will remove all scores, transcripts, reports, and audio.'
    );
    if (!confirmed) return;

    setDeletingId(sessionId);
    setDeleteError(null);
    try {
      const res = await fetch(`/history/${encodeURIComponent(sessionId)}?device_id=${encodeURIComponent(deviceId)}`, {
        method: 'DELETE'
      });
      if (!res.ok) {
        throw new Error(`Failed to delete session: HTTP ${res.status}`);
      }
      // Refresh list
      setHistoryItems(prev => prev.filter(it => it.session_id !== sessionId));
      if (selectedReport && selectedReport.session_id === sessionId) {
        setSelectedReport(null);
      }
    } catch (err) {
      setDeleteError(err.message || 'Deletion failed.');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="app-container practice-history-container" data-testid="practice-history-screen" style={{ width: '100%', maxWidth: '860px', margin: '0 auto', padding: '16px 12px' }}>
      <div className="header-bar">
        <span className="app-name">MockMitra</span>
        <span className="screen-label">HISTORY</span>
      </div>
      {/* Top Navigation */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '8px' }}>
        <button
          type="button"
          onClick={onBack}
          className="btn-secondary"
          style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '8px 14px', fontSize: '0.9rem' }}
          aria-label="Back to setup"
          data-testid="history-back-btn"
        >
          ← Back to Setup
        </button>

        {availableRoles.length > 1 && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <label htmlFor="role-filter-select" style={{ fontSize: '0.85rem', color: '#94A3B8' }}>Filter Role:</label>
            <select
              id="role-filter-select"
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              className="role-filter-select"
              style={{ background: '#1E293B', color: '#F1F5F9', border: '1px solid #334155', borderRadius: '6px', padding: '6px 10px', fontSize: '0.85rem' }}
              aria-label="Filter practice sessions by target role"
            >
              <option value="ALL">All Roles ({historyItems.length})</option>
              {availableRoles.map(r => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Header & Anonymous Device Notice */}
      <div style={{ marginBottom: '20px' }}>
        <h1 style={{ fontSize: '1.6rem', fontWeight: 700, margin: '0 0 6px 0', color: '#F1F5F9' }}>
          My Practice History & Progress
        </h1>
        <p style={{ margin: '0 0 8px 0', color: '#94A3B8', fontSize: '0.92rem' }}>
          Review your mock interview attempts, track score trajectories, and identify areas for improvement.
        </p>
        <div
          className="anonymous-device-note"
          data-testid="anonymous-device-note"
          style={{
            background: 'rgba(30, 41, 59, 0.7)',
            border: '1px solid #334155',
            borderRadius: '6px',
            padding: '8px 12px',
            fontSize: '0.8rem',
            color: '#CBD5E1',
            lineHeight: 1.4
          }}
        >
          <span style={{ color: '#2DD4BF', fontWeight: 600 }}>Note:</span> Sessions are saved locally to this browser using an anonymous device ID. This is not secure multi-user authentication; clearing browser data will reset your history.
        </div>
      </div>

      {deleteError && (
        <div style={{ background: '#7F1D1D', color: '#FCA5A5', padding: '10px', borderRadius: '6px', marginBottom: '16px' }} role="alert">
          {deleteError}
        </div>
      )}

      {loading && (
        <div style={{ textAlign: 'center', padding: '40px', color: '#94A3B8' }} role="status">
          <div className="spinner-large" style={{ margin: '0 auto 12px auto' }} aria-hidden="true" />
          Loading practice records...
        </div>
      )}

      {error && !loading && (
        <div style={{ background: 'rgba(239, 68, 68, 0.1)', border: '1px solid #EF4444', color: '#EF4444', padding: '16px', borderRadius: '8px' }} role="alert">
          {error}
        </div>
      )}

      {/* EMPTY STATE */}
      {!loading && !error && historyItems.length === 0 && (
        <div
          className="empty-history-card"
          data-testid="empty-history-state"
          style={{
            textAlign: 'center',
            padding: '48px 20px',
            background: '#1E293B',
            borderRadius: '12px',
            border: '1px dashed #334155'
          }}
        >
          <div style={{ fontSize: '2.5rem', marginBottom: '12px' }} aria-hidden="true">📈</div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600, color: '#F8FAFC', marginBottom: '8px' }}>
            No practice sessions yet
          </h2>
          <p style={{ color: '#94A3B8', maxWidth: '440px', margin: '0 auto 20px auto', fontSize: '0.92rem' }}>
            Complete your first mock interview to view structured feedback, track score progress over time, and compare attempts.
          </p>
          <button
            type="button"
            className="btn-primary"
            onClick={onBack}
            style={{ display: 'inline-flex', width: 'auto', padding: '10px 20px', fontSize: '0.95rem' }}
            aria-label="Start your first practice interview"
          >
            Start Your First Interview
          </button>
        </div>
      )}

      {/* ACTIVE CONTENT (when attempts exist) */}
      {!loading && !error && historyItems.length > 0 && (
        <>
          {/* Progress Insights Card */}
          {insights && insights.has_attempts && (
            <div
              className="insights-card"
              data-testid="progress-insights-card"
              style={{
                background: '#1E293B',
                border: '1px solid #334155',
                borderRadius: '10px',
                padding: '16px',
                marginBottom: '20px'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px' }}>
                <span style={{ fontSize: '0.82rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', color: '#2DD4BF' }}>
                  Progress Insights &bull; {insights.role}
                </span>
                <span style={{ fontSize: '0.82rem', color: '#94A3B8' }}>
                  {insights.total_attempts} attempt{insights.total_attempts === 1 ? '' : 's'}
                </span>
              </div>
              <ul style={{ margin: 0, paddingLeft: '20px', color: '#E2E8F0', fontSize: '0.92rem', lineHeight: 1.6 }}>
                {insights.summary_lines.map((line, idx) => (
                  <li key={idx} style={{ marginBottom: '4px' }}>
                    {line}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Inline-SVG Trend Chart */}
          {chartItems.length > 0 && (
            <div
              className="trend-chart-card"
              data-testid="trend-chart-card"
              style={{
                background: '#1E293B',
                border: '1px solid #334155',
                borderRadius: '10px',
                padding: '16px',
                marginBottom: '20px'
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
                <h2 style={{ fontSize: '1rem', fontWeight: 600, color: '#F1F5F9', margin: 0 }}>
                  Headline Score Trend ({chartItems.length} attempt{chartItems.length === 1 ? '' : 's'})
                </h2>
                <span style={{ fontSize: '0.78rem', color: '#94A3B8' }}>Scale: 0 – 100</span>
              </div>

              {/* Responsive SVG Chart */}
              <div style={{ width: '100%', overflow: 'hidden' }}>
                <svg
                  viewBox="0 0 500 160"
                  style={{ width: '100%', height: 'auto', display: 'block' }}
                  role="img"
                  aria-label={`Trend chart displaying headline score trajectory across ${chartItems.length} attempts`}
                  data-testid="headline-trend-svg"
                >
                  {/* Grid Lines */}
                  {[0, 25, 50, 75, 100].map(val => {
                    const y = 140 - (val / 100) * 110;
                    return (
                      <g key={val}>
                        <line x1="40" y1={y} x2="480" y2={y} stroke="#334155" strokeWidth="1" strokeDasharray="3 3" />
                        <text x="32" y={y + 4} fill="#64748B" fontSize="9" textAnchor="end">{val}</text>
                      </g>
                    );
                  })}

                  {/* Polyline connecting points */}
                  {chartItems.length > 1 && (
                    <polyline
                      fill="none"
                      stroke="#2DD4BF"
                      strokeWidth="2.5"
                      points={chartItems.map((item, idx) => {
                        const x = 50 + (idx / (chartItems.length - 1)) * 410;
                        const y = 140 - (Math.max(0, Math.min(100, item.headline)) / 100) * 110;
                        return `${x},${y}`;
                      }).join(' ')}
                    />
                  )}

                  {/* Circles and Data Labels */}
                  {chartItems.map((item, idx) => {
                    const x = chartItems.length === 1 ? 260 : 50 + (idx / (chartItems.length - 1)) * 410;
                    const y = 140 - (Math.max(0, Math.min(100, item.headline)) / 100) * 110;
                    const isProv = item.provisional;
                    return (
                      <g key={item.session_id || idx} data-testid={`chart-point-${idx}`}>
                        <circle
                          cx={x}
                          cy={y}
                          r={isProv ? 5.5 : 5}
                          fill={isProv ? '#F59E0B' : '#2DD4BF'}
                          stroke="#0F172A"
                          strokeWidth="2"
                        />
                        <text
                          x={x}
                          y={y - 8}
                          fill={isProv ? '#FBBF24' : '#E2E8F0'}
                          fontSize="10"
                          fontWeight="600"
                          textAnchor="middle"
                        >
                          {item.headline}{isProv ? '*' : ''}
                        </text>
                        <text
                          x={x}
                          y="155"
                          fill="#64748B"
                          fontSize="9"
                          textAnchor="middle"
                        >
                          #{idx + 1}
                        </text>
                      </g>
                    );
                  })}
                </svg>
              </div>
              <div style={{ display: 'flex', gap: '16px', marginTop: '8px', fontSize: '0.78rem', color: '#94A3B8' }}>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                  <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#2DD4BF', display: 'inline-block' }} /> Verified Score
                </span>
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                  <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#F59E0B', display: 'inline-block' }} /> * Provisional Score
                </span>
              </div>
            </div>
          )}

          {/* Attempts List */}
          <div className="attempts-list-section">
            <h2 style={{ fontSize: '1.15rem', fontWeight: 600, color: '#F1F5F9', marginBottom: '12px' }}>
              Past Attempts ({filteredItems.length})
            </h2>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {filteredItems.map((item, idx) => {
                const dateStr = item.date_utc || item.date;
                const formattedDate = dateStr
                  ? new Date(dateStr).toLocaleString(undefined, {
                      year: 'numeric',
                      month: 'short',
                      day: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit'
                    })
                  : 'Recent Attempt';
                const dims = item.dimension_scores || {};
                const isDeleting = deletingId === item.session_id;

                return (
                  <div
                    key={item.session_id}
                    className="attempt-row-card"
                    data-testid={`attempt-card-${idx}`}
                    style={{
                      background: '#1E293B',
                      border: '1px solid #334155',
                      borderRadius: '8px',
                      padding: '14px',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '10px'
                    }}
                  >
                    {/* Top Row: Role, Mode, Date, Headline */}
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '8px' }}>
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                          <span style={{ fontWeight: 600, fontSize: '1rem', color: '#F8FAFC' }}>
                            {item.role}
                          </span>
                          <span
                            style={{
                              background: '#334155',
                              color: '#CBD5E1',
                              fontSize: '0.75rem',
                              padding: '2px 7px',
                              borderRadius: '4px',
                              textTransform: 'capitalize'
                            }}
                          >
                            {item.difficulty_mode}
                          </span>
                          {item.provisional && (
                            <span
                              style={{
                                background: '#78350F',
                                color: '#FDE68A',
                                fontSize: '0.72rem',
                                padding: '2px 6px',
                                borderRadius: '4px',
                                fontWeight: 600
                              }}
                            >
                              PROVISIONAL
                            </span>
                          )}
                        </div>
                        <div style={{ fontSize: '0.8rem', color: '#64748B', marginTop: '3px' }}>
                          {formattedDate} &bull; {item.n_answered} of {item.n_planned} questions answered
                        </div>
                      </div>

                      {/* Headline Score Pill */}
                      <div style={{ textAlign: 'right' }}>
                        <div
                          style={{
                            fontSize: '1.25rem',
                            fontWeight: 700,
                            color: item.headline >= 80 ? '#2DD4BF' : item.headline >= 60 ? '#FBBF24' : '#F87171'
                          }}
                        >
                          {item.headline}
                          <span style={{ fontSize: '0.8rem', color: '#64748B' }}> / 100</span>
                        </div>
                      </div>
                    </div>

                    {/* Dimension Mini Scores */}
                    <div
                      style={{
                        display: 'grid',
                        gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
                        gap: '8px',
                        background: '#0F172A',
                        padding: '8px 12px',
                        borderRadius: '6px'
                      }}
                    >
                      <div style={{ fontSize: '0.78rem' }}>
                        <span style={{ color: '#64748B' }}>Relevance: </span>
                        <strong style={{ color: '#E2E8F0' }}>{dims.relevance ?? '-'} / 10</strong>
                      </div>
                      <div style={{ fontSize: '0.78rem' }}>
                        <span style={{ color: '#64748B' }}>Depth: </span>
                        <strong style={{ color: '#E2E8F0' }}>{dims.depth_and_evidence ?? '-'} / 10</strong>
                      </div>
                      <div style={{ fontSize: '0.78rem' }}>
                        <span style={{ color: '#64748B' }}>Structure: </span>
                        <strong style={{ color: '#E2E8F0' }}>{dims.structure_and_clarity ?? '-'} / 10</strong>
                      </div>
                      <div style={{ fontSize: '0.78rem' }}>
                        <span style={{ color: '#64748B' }}>Professionalism: </span>
                        <strong style={{ color: '#E2E8F0' }}>{dims.professionalism ?? '-'} / 10</strong>
                      </div>
                    </div>

                    {/* Action Buttons */}
                    <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '8px', marginTop: '4px' }}>
                      <button
                        type="button"
                        onClick={() => handleOpenReport(item.session_id)}
                        className="btn-secondary"
                        style={{ padding: '6px 12px', fontSize: '0.82rem' }}
                        aria-label={`Open report for ${item.role} session on ${formattedDate}`}
                        data-testid={`open-report-btn-${idx}`}
                      >
                        📄 View Report
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteItem(item.session_id)}
                        disabled={isDeleting}
                        style={{
                          background: 'transparent',
                          color: '#EF4444',
                          border: '1px solid #7F1D1D',
                          borderRadius: '6px',
                          padding: '6px 12px',
                          fontSize: '0.82rem',
                          cursor: isDeleting ? 'not-allowed' : 'pointer'
                        }}
                        aria-label={`Delete practice session for ${item.role} on ${formattedDate}`}
                        data-testid={`delete-attempt-btn-${idx}`}
                      >
                        {isDeleting ? 'Deleting...' : '🗑 Delete'}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </>
      )}

      {/* Selected Report Modal / Viewer */}
      {selectedReport && (
        <div
          className="report-modal-backdrop"
          data-testid="report-viewer-modal"
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.85)',
            backdropFilter: 'blur(4px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: '16px'
          }}
        >
          <div
            style={{
              background: '#1E293B',
              border: '1px solid #334155',
              borderRadius: '12px',
              width: '100%',
              maxWidth: '720px',
              maxHeight: '90vh',
              display: 'flex',
              flexDirection: 'column',
              boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.5)'
            }}
          >
            {/* Modal Header */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '16px', borderBottom: '1px solid #334155' }}>
              <div>
                <h3 style={{ margin: 0, fontSize: '1.15rem', color: '#F8FAFC' }}>
                  Interview Assessment Report
                </h3>
                <span style={{ fontSize: '0.8rem', color: '#94A3B8' }}>
                  Session: {selectedReport.session_id}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setSelectedReport(null)}
                style={{ background: 'transparent', border: 'none', color: '#94A3B8', fontSize: '1.4rem', cursor: 'pointer', padding: '4px 8px' }}
                aria-label="Close report viewer"
                data-testid="close-report-modal"
              >
                ✕
              </button>
            </div>

            {/* Modal Body: Markdown content */}
            <div
              style={{
                padding: '20px',
                overflowY: 'auto',
                color: '#E2E8F0',
                fontSize: '0.92rem',
                lineHeight: 1.6,
                fontFamily: 'inherit',
                whiteSpace: 'pre-wrap'
              }}
              data-testid="report-modal-content"
            >
              {selectedReport.report_markdown || selectedReport.report || '*No markdown report available.*'}
            </div>

            {/* Modal Footer */}
            <div style={{ padding: '12px 16px', borderTop: '1px solid #334155', display: 'flex', justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="btn-secondary"
                onClick={() => setSelectedReport(null)}
                aria-label="Close report dialog"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
