import React, { useState, useEffect } from 'react';

export default function DashboardView({ token, user, onStartInterview, onLogout, onNavigateLogin }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchDashboard = async () => {
    if (!token) {
      if (onNavigateLogin) onNavigateLogin();
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const res = await fetch('/dashboard', {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      });

      if (res.status === 401) {
        if (onLogout) onLogout();
        throw new Error('Session expired. Please log in again.');
      }

      if (!res.ok) {
        throw new Error(`Failed to load dashboard: HTTP ${res.status}`);
      }

      const dashData = await res.json();
      setData(dashData);
    } catch (err) {
      setError(err.message || 'Could not load dashboard data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboard();
  }, [token]);

  const getScoreBadgeStyle = (score) => {
    const s = Number(score) || 0;
    if (s >= 70) {
      return {
        bg: 'rgba(34, 197, 94, 0.15)',
        color: '#22c55e',
        border: '1px solid rgba(34, 197, 94, 0.35)'
      };
    }
    if (s >= 50) {
      return {
        bg: 'rgba(234, 179, 8, 0.15)',
        color: '#eab308',
        border: '1px solid rgba(234, 179, 8, 0.35)'
      };
    }
    return {
      bg: 'rgba(239, 68, 68, 0.15)',
      color: '#ef4444',
      border: '1px solid rgba(239, 68, 68, 0.35)'
    };
  };

  // SVG Line Chart Helpers
  const renderTrendChart = (trend) => {
    if (!trend || trend.length === 0) {
      return (
        <div style={{
          padding: '36px 16px',
          textAlign: 'center',
          color: 'var(--text-muted, #94A3B8)',
          background: 'var(--bg-surface-elevated, #1B2337)',
          borderRadius: '10px'
        }}>
          📈 No interview score trend yet. Take your first interview to see progress!
        </div>
      );
    }

    const svgWidth = 600;
    const svgHeight = 220;
    const padding = { top: 30, right: 35, bottom: 40, left: 45 };
    const chartW = svgWidth - padding.left - padding.right;
    const chartH = svgHeight - padding.top - padding.bottom;

    const yForScore = (s) => padding.top + chartH - (Math.min(Math.max(s, 0), 100) / 100) * chartH;
    const xForIdx = (idx) => {
      if (trend.length === 1) return padding.left + chartW / 2;
      return padding.left + (idx / (trend.length - 1)) * chartW;
    };

    const points = trend.map((pt, idx) => ({
      x: xForIdx(idx),
      y: yForScore(pt.score),
      score: pt.score,
      date: pt.date
    }));

    const pathData = points.reduce((acc, pt, i) => `${acc} ${i === 0 ? 'M' : 'L'} ${pt.x} ${pt.y}`, '');
    const areaData = points.length > 1
      ? `${pathData} L ${points[points.length - 1].x} ${padding.top + chartH} L ${points[0].x} ${padding.top + chartH} Z`
      : '';

    return (
      <div style={{ width: '100%', overflowX: 'auto' }}>
        <svg
          viewBox={`0 0 ${svgWidth} ${svgHeight}`}
          style={{ width: '100%', height: 'auto', maxHeight: '240px', display: 'block' }}
        >
          <defs>
            <linearGradient id="scoreFillGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#6C63FF" stopOpacity="0.4" />
              <stop offset="100%" stopColor="#6C63FF" stopOpacity="0.0" />
            </linearGradient>
          </defs>

          {/* Grid lines & Y labels */}
          {[0, 25, 50, 75, 100].map((tick) => {
            const y = yForScore(tick);
            return (
              <g key={tick}>
                <line
                  x1={padding.left}
                  y1={y}
                  x2={svgWidth - padding.right}
                  y2={y}
                  stroke="#2A3349"
                  strokeDasharray="4 4"
                />
                <text
                  x={padding.left - 10}
                  y={y + 4}
                  textAnchor="end"
                  fill="#9CA3AF"
                  fontSize="11"
                  fontFamily="sans-serif"
                >
                  {tick}
                </text>
              </g>
            );
          })}

          {/* Area fill */}
          {areaData && <path d={areaData} fill="url(#scoreFillGrad)" />}

          {/* Line stroke */}
          {pathData && (
            <path
              d={pathData}
              fill="none"
              stroke="#6C63FF"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* Data Points & Score Labels */}
          {points.map((pt, i) => (
            <g key={i}>
              <circle
                cx={pt.x}
                cy={pt.y}
                r="6"
                fill="#6C63FF"
                stroke="#FFFFFF"
                strokeWidth="2"
              />
              <text
                x={pt.x}
                y={pt.y - 12}
                textAnchor="middle"
                fill="#FFFFFF"
                fontSize="12"
                fontWeight="700"
                fontFamily="sans-serif"
              >
                {pt.score}
              </text>
              <text
                x={pt.x}
                y={padding.top + chartH + 20}
                textAnchor="middle"
                fill="#9CA3AF"
                fontSize="10"
                fontFamily="sans-serif"
              >
                {pt.date.slice(5)}
              </text>
            </g>
          ))}
        </svg>
      </div>
    );
  };

  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-secondary, #9CA3AF)' }}>
        <div className="spinner-large" style={{ margin: '0 auto 16px auto' }} />
        <h2>Loading your candidate dashboard...</h2>
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ maxWidth: '500px', margin: '40px auto', textAlign: 'center' }}>
        <div style={{
          background: 'rgba(239, 68, 68, 0.12)',
          border: '1px solid rgba(239, 68, 68, 0.3)',
          color: '#F87171',
          padding: '16px',
          borderRadius: '10px',
          marginBottom: '16px'
        }}>
          ⚠️ {error}
        </div>
        <button
          onClick={fetchDashboard}
          style={{
            padding: '10px 20px',
            background: '#6C63FF',
            color: '#FFFFFF',
            border: 'none',
            borderRadius: '8px',
            cursor: 'pointer',
            fontWeight: 600
          }}
        >
          Retry
        </button>
      </div>
    );
  }

  const candidateName = data?.user?.name || user?.name || 'Candidate';
  const totalInterviews = data?.user?.total_interviews || 0;
  const avgScore = data?.user?.avg_score || 0;
  const recentSessions = data?.recent_sessions || [];
  const scoreTrend = data?.score_trend || [];
  const roleBreakdown = data?.role_breakdown || [];

  return (
    <div className="app-container dashboard-container" style={{ width: '100%', maxWidth: '840px', margin: '0 auto' }}>
      <div className="header-bar">
        <span className="app-name">MockMitra</span>
        <span className="screen-label">DASHBOARD</span>
      </div>
      {/* 1. Header Banner */}
      <div style={{
        background: 'var(--bg-surface, #121826)',
        border: '1px solid var(--border-subtle, #1E293B)',
        borderRadius: '16px',
        padding: '24px 28px',
        marginBottom: '24px',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '16px',
        boxShadow: '0 4px 20px rgba(0, 0, 0, 0.25)'
      }}>
        <div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 800, color: '#FFFFFF', marginBottom: '6px' }}>
            Namaste, {candidateName} 👋
          </h1>
          <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center' }}>
            <span style={{
              background: 'rgba(108, 99, 255, 0.15)',
              border: '1px solid rgba(108, 99, 255, 0.3)',
              color: '#A78BFA',
              padding: '4px 12px',
              borderRadius: '20px',
              fontSize: '0.85rem',
              fontWeight: 600
            }}>
              🎯 {totalInterviews} {totalInterviews === 1 ? 'Interview' : 'Interviews'} Completed
            </span>
            <span style={{
              background: 'rgba(45, 212, 191, 0.12)',
              border: '1px solid rgba(45, 212, 191, 0.3)',
              color: '#2DD4BF',
              padding: '4px 12px',
              borderRadius: '20px',
              fontSize: '0.85rem',
              fontWeight: 600
            }}>
              ⭐ Avg Score: {avgScore}%
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', gap: '10px' }}>
          <button
            type="button"
            onClick={onStartInterview}
            style={{
              padding: '12px 20px',
              background: '#6C63FF',
              color: '#FFFFFF',
              border: 'none',
              borderRadius: '8px',
              fontSize: '0.95rem',
              fontWeight: 700,
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              boxShadow: '0 4px 14px rgba(108, 99, 255, 0.4)'
            }}
          >
            🚀 Start New Interview
          </button>
          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              style={{
                padding: '12px 16px',
                background: 'transparent',
                border: '1px solid var(--border-subtle, #1E293B)',
                color: 'var(--text-secondary, #9CA3AF)',
                borderRadius: '8px',
                fontSize: '0.9rem',
                cursor: 'pointer'
              }}
            >
              Logout
            </button>
          )}
        </div>
      </div>

      {/* 2. Score Trend Section */}
      <div style={{
        background: 'var(--bg-surface, #121826)',
        border: '1px solid var(--border-subtle, #1E293B)',
        borderRadius: '16px',
        padding: '24px',
        marginBottom: '24px'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px' }}>
          <h2 style={{ fontSize: '1.2rem', fontWeight: 700, color: '#FFFFFF' }}>
            📈 Performance Score Trajectory
          </h2>
          <span style={{ fontSize: '0.82rem', color: 'var(--text-muted, #94A3B8)' }}>
            Overall scores over time (0 - 100)
          </span>
        </div>
        {renderTrendChart(scoreTrend)}
      </div>

      {/* 3. Recent Interviews (Last 5) */}
      <div style={{
        background: 'var(--bg-surface, #121826)',
        border: '1px solid var(--border-subtle, #1E293B)',
        borderRadius: '16px',
        padding: '24px',
        marginBottom: '24px'
      }}>
        <h2 style={{ fontSize: '1.2rem', fontWeight: 700, color: '#FFFFFF', marginBottom: '16px' }}>
          🕒 Recent Mock Interviews (Last 5)
        </h2>
        {recentSessions.length === 0 ? (
          <div style={{
            padding: '28px 16px',
            textAlign: 'center',
            color: 'var(--text-muted, #94A3B8)',
            background: 'var(--bg-surface-elevated, #1B2337)',
            borderRadius: '10px'
          }}>
            No recent sessions recorded. Click "Start New Interview" to begin your first session!
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {recentSessions.map((sess, idx) => {
              const badge = getScoreBadgeStyle(sess.headline_score);
              return (
                <div
                  key={sess.session_id || idx}
                  style={{
                    background: 'var(--bg-primary, #0B0F17)',
                    border: '1px solid var(--border-subtle, #1E293B)',
                    borderRadius: '10px',
                    padding: '14px 18px',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    flexWrap: 'wrap',
                    gap: '12px'
                  }}
                >
                  <div>
                    <div style={{ fontWeight: 700, color: '#FFFFFF', fontSize: '1rem', textTransform: 'capitalize' }}>
                      {sess.role}
                    </div>
                    <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary, #9CA3AF)', marginTop: '3px' }}>
                      📅 {sess.date} &bull; Mode: <span style={{ textTransform: 'capitalize' }}>{sess.difficulty}</span> &bull; Status: {sess.status}
                    </div>
                  </div>

                  <div style={{
                    padding: '6px 14px',
                    borderRadius: '20px',
                    background: badge.bg,
                    color: badge.color,
                    border: badge.border,
                    fontWeight: 700,
                    fontSize: '0.95rem'
                  }}>
                    {sess.headline_score}%
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* 4. Role Breakdown */}
      {roleBreakdown.length > 0 && (
        <div style={{
          background: 'var(--bg-surface, #121826)',
          border: '1px solid var(--border-subtle, #1E293B)',
          borderRadius: '16px',
          padding: '24px',
          marginBottom: '24px'
        }}>
          <h2 style={{ fontSize: '1.2rem', fontWeight: 700, color: '#FFFFFF', marginBottom: '16px' }}>
            📊 Role Mastery Breakdown
          </h2>
          <div style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: '14px'
          }}>
            {roleBreakdown.map((r, i) => (
              <div
                key={i}
                style={{
                  background: 'var(--bg-primary, #0B0F17)',
                  border: '1px solid var(--border-subtle, #1E293B)',
                  borderRadius: '10px',
                  padding: '16px'
                }}
              >
                <div style={{ fontWeight: 700, color: '#FFFFFF', fontSize: '1rem', textTransform: 'capitalize', marginBottom: '8px' }}>
                  {r.role}
                </div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary, #9CA3AF)', marginBottom: '4px' }}>
                  Attempts: <strong style={{ color: '#FFFFFF' }}>{r.attempts}</strong>
                </div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary, #9CA3AF)', marginBottom: '4px' }}>
                  Best Score: <strong style={{ color: '#22c55e' }}>{r.best_score}%</strong>
                </div>
                <div style={{ fontSize: '0.85rem', color: 'var(--text-secondary, #9CA3AF)' }}>
                  Average: <strong style={{ color: '#A78BFA' }}>{r.avg_score}%</strong>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 5. Start New Interview Call To Action */}
      <div style={{ textAlign: 'center', padding: '16px 0 32px 0' }}>
        <button
          type="button"
          onClick={onStartInterview}
          style={{
            padding: '16px 36px',
            background: '#6C63FF',
            color: '#FFFFFF',
            border: 'none',
            borderRadius: '12px',
            fontSize: '1.1rem',
            fontWeight: 800,
            cursor: 'pointer',
            boxShadow: '0 6px 24px rgba(108, 99, 255, 0.45)',
            transition: 'transform 0.15s, box-shadow 0.15s'
          }}
        >
          🚀 Practice Another Interview
        </button>
      </div>
    </div>
  );
}
