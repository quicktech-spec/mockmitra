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
    <div className="resume-upload-wrapper" style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      flex: 1,
      padding: '40px 16px'
    }}>
      <div className="resume-upload-card" style={{
        background: 'var(--bg-surface, #121826)',
        border: '1px solid var(--border-subtle, #1E293B)',
        borderRadius: '16px',
        padding: '36px 28px',
        maxWidth: '520px',
        width: '100%',
        boxShadow: '0 8px 32px rgba(0, 0, 0, 0.45)',
        textAlign: 'center'
      }}>
        {/* Header Icon */}
        <div style={{
          width: '56px',
          height: '56px',
          borderRadius: '50%',
          background: 'rgba(108, 99, 255, 0.12)',
          border: '1px solid rgba(108, 99, 255, 0.3)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontSize: '26px',
          margin: '0 auto 18px auto'
        }}>
          📄
        </div>

        <h1 style={{ fontSize: '1.5rem', fontWeight: 700, color: '#FFFFFF', marginBottom: '8px' }}>
          Upload your resume for personalized questions
        </h1>
        <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary, #9CA3AF)', marginBottom: '24px', lineHeight: 1.5 }}>
          We'll tailor questions to your experience and skills for <strong>{role}</strong>.
        </p>

        {/* Not Logged In Banner */}
        {!token && (
          <div style={{
            background: 'rgba(234, 179, 8, 0.12)',
            border: '1px solid rgba(234, 179, 8, 0.35)',
            color: '#FBBF24',
            padding: '12px',
            borderRadius: '8px',
            fontSize: '0.88rem',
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
                color: '#6C63FF',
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
            background: 'rgba(239, 68, 68, 0.12)',
            border: '1px solid rgba(239, 68, 68, 0.35)',
            color: '#F87171',
            padding: '10px 14px',
            borderRadius: '8px',
            fontSize: '0.85rem',
            marginBottom: '18px',
            textAlign: 'left'
          }}>
            ⚠️ {error}
          </div>
        )}

        {/* Existing Resume Block */}
        {existingResume && !parsedResult && (
          <div style={{
            background: 'var(--bg-surface-elevated, #1B2337)',
            border: '1px solid rgba(108, 99, 255, 0.3)',
            borderRadius: '12px',
            padding: '18px',
            marginBottom: '22px',
            textAlign: 'left'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
              <span style={{ fontSize: '1.2rem' }}>📎</span>
              <strong style={{ color: '#FFFFFF', fontSize: '0.95rem' }}>
                {existingResume.filename || 'Active Resume on File'}
              </strong>
            </div>
            <p style={{ fontSize: '0.85rem', color: 'var(--text-secondary, #9CA3AF)', marginBottom: '14px', lineHeight: 1.4 }}>
              Found: <strong>{existingResume.parsed_json?.total_experience_years || 0} years experience</strong>
              {existingResume.parsed_json?.skills?.length ? (
                <> &bull; Skills: {existingResume.parsed_json.skills.slice(0, 5).join(', ')}</>
              ) : null}
              {existingResume.parsed_json?.current_role ? (
                <> &bull; Role: {existingResume.parsed_json.current_role}</>
              ) : null}
            </p>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={() => onContinue && onContinue(existingResume.parsed_json)}
                style={{
                  padding: '10px 18px',
                  background: '#6C63FF',
                  color: '#FFFFFF',
                  border: 'none',
                  borderRadius: '8px',
                  fontWeight: 600,
                  fontSize: '0.9rem',
                  cursor: 'pointer'
                }}
              >
                Use existing resume →
              </button>
              <button
                type="button"
                onClick={() => setExistingResume(null)}
                style={{
                  padding: '10px 14px',
                  background: 'transparent',
                  border: '1px solid var(--border-subtle, #1E293B)',
                  color: 'var(--text-secondary, #9CA3AF)',
                  borderRadius: '8px',
                  fontSize: '0.85rem',
                  cursor: 'pointer'
                }}
              >
                Replace with new file
              </button>
            </div>
          </div>
        )}

        {/* Upload Success / Parsed Result Display */}
        {parsedResult ? (
          <div style={{
            background: 'rgba(34, 197, 94, 0.08)',
            border: '1px solid rgba(34, 197, 94, 0.3)',
            borderRadius: '12px',
            padding: '20px',
            marginBottom: '22px',
            textAlign: 'left'
          }}>
            <div style={{ color: '#22c55e', fontWeight: 700, fontSize: '1rem', marginBottom: '8px' }}>
              ✓ Resume Processed Successfully!
            </div>
            <p style={{ color: 'var(--text-primary, #F3F4F6)', fontSize: '0.9rem', lineHeight: 1.5, marginBottom: '16px' }}>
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
              onClick={() => onContinue && onContinue(parsedResult)}
              style={{
                width: '100%',
                padding: '14px',
                background: '#6C63FF',
                color: '#FFFFFF',
                border: 'none',
                borderRadius: '8px',
                fontWeight: 700,
                fontSize: '1rem',
                cursor: 'pointer'
              }}
            >
              Continue with personalized questions →
            </button>
          </div>
        ) : !existingResume ? (
          /* File Upload Box */
          <form onSubmit={handleUpload} style={{ marginBottom: '20px', textAlign: 'left' }}>
            <div
              onClick={() => fileInputRef.current?.click()}
              style={{
                border: '2px dashed var(--border-subtle, #1E293B)',
                borderRadius: '12px',
                padding: '28px 16px',
                textAlign: 'center',
                cursor: 'pointer',
                background: 'var(--bg-primary, #0B0F17)',
                marginBottom: '16px',
                transition: 'border-color 0.2s'
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.doc"
                onChange={handleFileChange}
                style={{ display: 'none' }}
              />
              <div style={{ fontSize: '2rem', marginBottom: '6px' }}>📁</div>
              <div style={{ color: '#FFFFFF', fontWeight: 600, fontSize: '0.95rem', marginBottom: '4px' }}>
                {selectedFile ? selectedFile.name : 'Click to select or drag PDF or DOCX file'}
              </div>
              <div style={{ color: 'var(--text-muted, #94A3B8)', fontSize: '0.8rem' }}>
                PDF or DOCX format (Max 5MB)
              </div>
            </div>

            <button
              type="submit"
              disabled={uploading || !selectedFile || !token}
              style={{
                width: '100%',
                padding: '14px',
                background: selectedFile && token ? '#6C63FF' : '#3B3A5A',
                color: '#FFFFFF',
                border: 'none',
                borderRadius: '8px',
                fontSize: '1rem',
                fontWeight: 600,
                cursor: selectedFile && token && !uploading ? 'pointer' : 'not-allowed',
                transition: 'background 0.2s'
              }}
            >
              {uploading ? 'Parsing Resume with AI...' : 'Upload & Analyze Resume →'}
            </button>
          </form>
        ) : null}

        {/* Skip Link */}
        <div style={{ borderTop: '1px solid var(--border-subtle, #1E293B)', paddingTop: '16px' }}>
          <button
            type="button"
            onClick={onSkip}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--text-muted, #94A3B8)',
              fontSize: '0.88rem',
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px'
            }}
          >
            Skip, use standard questions &rarr;
          </button>
        </div>
      </div>
    </div>
  );
}
