import React, { useState, useEffect, useRef } from 'react';

export default function ResumeUploadView({ token, role, onContinue, onSkip, onNavigateLogin }) {
  const [existingResume, setExistingResume] = useState(null);
  const [loadingExisting, setLoadingExisting] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [parsedResult, setParsedResult] = useState(null);
  const fileInputRef = useRef(null);

  // Check for existing active resume if authenticated
  useEffect(() => {
    if (!token) return;
    setLoadingExisting(true);
    fetch('/resume/me', {
      headers: { 'Authorization': `Bearer ${token}` }
    })
      .then(res => {
        if (res.ok) return res.json();
        return null;
      })
      .then(data => {
        if (data && data.parsed_json) {
          setExistingResume(data);
        }
      })
      .catch(() => {})
      .finally(() => setLoadingExisting(false));
  }, [token]);

  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    setError(null);
    if (!file) return;

    if (file.size > 5 * 1024 * 1024) {
      setError('File exceeds maximum allowed size of 5MB.');
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    const lower = file.name.toLowerCase();
    if (!lower.endsWith('.pdf') && !lower.endsWith('.docx') && !lower.endsWith('.doc')) {
      setError('Only PDF and DOCX documents are supported.');
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    setSelectedFile(file);
    setParsedResult(null);
  };

  const handleUpload = async (e) => {
    if (e) e.preventDefault();
    if (!selectedFile) {
      setError('Please select a PDF or DOCX file first.');
      return;
    }

    if (!token) {
      if (onNavigateLogin) {
        onNavigateLogin();
      } else {
        setError('Please log in with your phone number to upload a resume.');
      }
      return;
    }

    setUploading(true);
    setError(null);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
      const res = await fetch('/resume/upload', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`
        },
        body: formData
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Resume upload failed.');
      }

      setParsedResult(data.parsed_json);
      setExistingResume(null); // Updated
    } catch (err) {
      setError(err.message || 'Error uploading and processing resume.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="app-container" data-testid="resume-screen">
      <div className="header-bar">
        <span className="app-name">MockMitra</span>
        <span className="screen-label">RESUME</span>
      </div>

      <h1 className="screen-title">Upload Resume</h1>
      <p className="screen-subtitle">
        We'll tailor questions to your experience and skills for <strong>{role}</strong>.
      </p>

      {/* Not Logged In Banner */}
      {!token && (
        <div style={{
          background: 'rgba(255, 179, 71, 0.12)',
          border: '1px solid rgba(255, 179, 71, 0.35)',
          color: 'var(--warning)',
          padding: '12px',
          borderRadius: 'var(--radius-sm)',
          fontSize: '13px',
          marginBottom: '20px',
          textAlign: 'left'
        }}>
          ℹ️ Login required to save and personalize with your resume.{' '}
          <button
            type="button"
            onClick={onNavigateLogin}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--accent)',
              fontWeight: 700,
              cursor: 'pointer',
              textDecoration: 'underline',
              padding: 0
            }}
          >
            Sign In Here
          </button>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div style={{
          background: 'rgba(255, 107, 107, 0.12)',
          border: '1px solid rgba(255, 107, 107, 0.35)',
          color: 'var(--error)',
          padding: '10px 14px',
          borderRadius: 'var(--radius-sm)',
          fontSize: '13px',
          marginBottom: '18px',
          textAlign: 'left'
        }}>
          ⚠️ {error}
        </div>
      )}

      {/* Existing Resume Block */}
      {existingResume && !parsedResult && (
        <div style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: 'var(--radius-md)',
          padding: '18px',
          marginBottom: '20px',
          textAlign: 'left'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
            <span style={{ fontSize: '20px' }}>📎</span>
            <strong style={{ color: 'var(--text-primary)', fontSize: '14px' }}>
              {existingResume.filename || 'Active Resume on File'}
            </strong>
          </div>
          <p style={{ fontSize: '12px', color: 'var(--text-secondary)', marginBottom: '14px', lineHeight: 1.4 }}>
            Found: <strong>{existingResume.parsed_json?.total_experience_years || 0} years experience</strong>
            {existingResume.parsed_json?.skills?.length > 0 && (
              <> | {existingResume.parsed_json.skills.slice(0, 4).join(', ')}</>
            )}
          </p>
          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              type="button"
              className="btn-primary"
              onClick={() => onContinue && onContinue(existingResume.parsed_json)}
              style={{ flex: 1, marginTop: 0 }}
            >
              Use this resume →
            </button>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => setExistingResume(null)}
            >
              Replace
            </button>
          </div>
        </div>
      )}

      {/* Upload Success / Parsed Result Display */}
      {parsedResult ? (
        <div style={{
          background: 'rgba(76, 175, 125, 0.1)',
          border: '1px solid var(--success)',
          borderRadius: 'var(--radius-md)',
          padding: '20px',
          marginBottom: '20px',
          textAlign: 'left'
        }}>
          <div style={{ color: 'var(--success)', fontWeight: 700, fontSize: '15px', marginBottom: '8px' }}>
            ✓ Resume Processed Successfully!
          </div>
          <p style={{ color: 'var(--text-primary)', fontSize: '13px', lineHeight: 1.5, marginBottom: '16px' }}>
            <strong>Found:</strong> {parsedResult.total_experience_years} years experience
            {parsedResult.skills?.length > 0 && (
              <> | <strong>Skills:</strong> {parsedResult.skills.slice(0, 6).join(', ')}</>
            )}
            {parsedResult.current_role && (
              <> | <strong>Role:</strong> {parsedResult.current_role}</>
            )}
          </p>
          <button
            type="button"
            className="btn-primary"
            onClick={() => onContinue && onContinue(parsedResult)}
            style={{ marginTop: 0 }}
          >
            Continue with personalized questions →
          </button>
        </div>
      ) : !existingResume ? (
        /* File Upload Box */
        <form onSubmit={handleUpload} style={{ marginBottom: '20px' }}>
          <div className="upload-area" onClick={() => fileInputRef.current?.click()}>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.doc"
              onChange={handleFileChange}
              style={{ display: 'none' }}
            />
            <div className="upload-icon">📄</div>
            <div style={{ color: 'var(--text-primary)', fontWeight: 600, fontSize: '14px', marginBottom: '4px' }}>
              {selectedFile ? selectedFile.name : 'Click to select or drag PDF or DOCX file'}
            </div>
            <div style={{ color: 'var(--text-muted)', fontSize: '12px' }}>
              PDF or DOCX format (Max 5MB)
            </div>
          </div>

          <button
            type="submit"
            className="btn-primary"
            disabled={uploading || !selectedFile || !token}
            style={{ marginTop: '16px' }}
          >
            {uploading ? 'Parsing Resume with AI...' : 'Upload & Analyze Resume →'}
          </button>
        </form>
      ) : null}

      {/* Skip Button Below */}
      <button
        type="button"
        className="btn-secondary"
        onClick={onSkip}
        style={{ width: '100%', marginTop: '12px' }}
      >
        Skip, use standard questions →
      </button>
    </div>
  );
}
