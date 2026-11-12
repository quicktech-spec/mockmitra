import React, { useState, useRef, useEffect } from 'react';

export default function LoginView({ onLoginSuccess, onSkip }) {
  const [phone, setPhone] = useState('');
  const [name, setName] = useState('');
  const [step, setStep] = useState('PHONE'); // 'PHONE' | 'OTP'
  const [otpValues, setOtpValues] = useState(['', '', '', '', '', '']);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [infoMessage, setInfoMessage] = useState(null);

  const otpInputsRef = useRef([]);

  // Auto-focus first OTP input when transitioning to OTP step
  useEffect(() => {
    if (step === 'OTP' && otpInputsRef.current[0]) {
      otpInputsRef.current[0].focus();
    }
  }, [step]);

  const handlePhoneChange = (e) => {
    const raw = e.target.value.replace(/\D/g, '');
    if (raw.length <= 10) {
      setPhone(raw);
      setError(null);
    }
  };

  const handleRequestOtp = async (e) => {
    if (e) e.preventDefault();
    if (phone.length !== 10) {
      setError('Please enter a valid 10-digit mobile number.');
      return;
    }

    setLoading(true);
    setError(null);
    setInfoMessage(null);

    const fullPhone = `+91${phone}`;

    try {
      const res = await fetch('/auth/request-otp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone: fullPhone })
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to request OTP');
      }

      setStep('OTP');
      setInfoMessage(`OTP sent to +91 ${phone}! (Printed to local server terminal)`);
    } catch (err) {
      setError(err.message || 'Error connecting to auth service.');
    } finally {
      setLoading(false);
    }
  };

  const handleOtpChange = (index, value) => {
    const digit = value.replace(/\D/g, '').slice(-1);
    const newOtp = [...otpValues];
    newOtp[index] = digit;
    setOtpValues(newOtp);
    setError(null);

    // Auto-advance to next input
    if (digit && index < 5 && otpInputsRef.current[index + 1]) {
      otpInputsRef.current[index + 1].focus();
    }
  };

  const handleKeyDown = (index, e) => {
    if (e.key === 'Backspace' && !otpValues[index] && index > 0 && otpInputsRef.current[index - 1]) {
      otpInputsRef.current[index - 1].focus();
    }
  };

  const handlePaste = (e) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;

    const newOtp = [...otpValues];
    for (let i = 0; i < pasted.length; i++) {
      newOtp[i] = pasted[i];
    }
    setOtpValues(newOtp);

    // Focus last filled or next empty input
    const nextIdx = Math.min(pasted.length, 5);
    if (otpInputsRef.current[nextIdx]) {
      otpInputsRef.current[nextIdx].focus();
    }
  };

  const handleVerifyOtp = async (e) => {
    if (e) e.preventDefault();
    const fullOtp = otpValues.join('');
    if (fullOtp.length !== 6) {
      setError('Please enter the complete 6-digit OTP.');
      return;
    }

    setLoading(true);
    setError(null);

    const fullPhone = `+91${phone}`;

    try {
      const res = await fetch('/auth/verify-otp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          phone: fullPhone,
          otp: fullOtp,
          name: name.trim() || undefined
        })
      });

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'OTP verification failed');
      }

      // Store in localStorage
      if (data.token) {
        localStorage.setItem('auth_token', data.token);
      }
      localStorage.setItem('user_info', JSON.stringify({
        user_id: data.user_id,
        name: data.name,
        phone: data.phone
      }));

      if (onLoginSuccess) {
        onLoginSuccess(data.token, data);
      }
    } catch (err) {
      setError(err.message || 'Invalid or expired OTP.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="login-screen-wrapper" style={{
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      flex: 1,
      padding: '40px 16px'
    }}>
      <div className="login-card" style={{
        background: 'var(--bg-surface, #121826)',
        border: '1px solid var(--border-subtle, #1E293B)',
        borderRadius: '16px',
        padding: '36px 28px',
        maxWidth: '440px',
        width: '100%',
        boxShadow: '0 8px 32px rgba(0, 0, 0, 0.45)',
        textAlign: 'center'
      }}>
        {/* Logo / Badge */}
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
          {step === 'PHONE' ? '📱' : '🔐'}
        </div>

        <h1 style={{ fontSize: '1.6rem', fontWeight: 700, color: '#FFFFFF', marginBottom: '8px' }}>
          {step === 'PHONE' ? 'Candidate Login' : 'Enter Verification Code'}
        </h1>
        <p style={{ fontSize: '0.9rem', color: 'var(--text-secondary, #9CA3AF)', marginBottom: '24px', lineHeight: 1.5 }}>
          {step === 'PHONE'
            ? 'Sign in with your mobile number to view your practice dashboard, track scores, and monitor progress.'
            : `Enter the 6-digit code sent to +91 ${phone}`}
        </p>

        {/* Info Banner */}
        {infoMessage && (
          <div style={{
            background: 'rgba(108, 99, 255, 0.1)',
            border: '1px solid rgba(108, 99, 255, 0.3)',
            color: '#B4B0FF',
            padding: '10px 14px',
            borderRadius: '8px',
            fontSize: '0.85rem',
            marginBottom: '16px',
            textAlign: 'left'
          }}>
            ℹ️ {infoMessage}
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
            marginBottom: '16px',
            textAlign: 'left'
          }}>
            ⚠️ {error}
          </div>
        )}

        {step === 'PHONE' ? (
          <form onSubmit={handleRequestOtp} style={{ textAlign: 'left' }}>
            <div style={{ marginBottom: '16px' }}>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary, #F3F4F6)', marginBottom: '6px' }}>
                Full Name (Optional)
              </label>
              <input
                type="text"
                placeholder="e.g. Aarav Sharma"
                value={name}
                onChange={(e) => setName(e.target.value)}
                style={{
                  width: '100%',
                  padding: '12px 14px',
                  background: 'var(--bg-primary, #0B0F17)',
                  border: '1px solid var(--border-subtle, #1E293B)',
                  borderRadius: '8px',
                  color: '#FFFFFF',
                  fontSize: '0.95rem'
                }}
              />
            </div>

            <div style={{ marginBottom: '22px' }}>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, color: 'var(--text-primary, #F3F4F6)', marginBottom: '6px' }}>
                Mobile Number
              </label>
              <div style={{ display: 'flex', alignItems: 'center' }}>
                <span style={{
                  padding: '12px 14px',
                  background: 'var(--bg-surface-elevated, #1B2337)',
                  border: '1px solid var(--border-subtle, #1E293B)',
                  borderRight: 'none',
                  borderTopLeftRadius: '8px',
                  borderBottomLeftRadius: '8px',
                  color: '#9CA3AF',
                  fontSize: '0.95rem',
                  fontWeight: 600
                }}>
                  +91
                </span>
                <input
                  type="tel"
                  placeholder="9876543210"
                  value={phone}
                  onChange={handlePhoneChange}
                  autoFocus
                  style={{
                    flex: 1,
                    padding: '12px 14px',
                    background: 'var(--bg-primary, #0B0F17)',
                    border: '1px solid var(--border-subtle, #1E293B)',
                    borderTopRightRadius: '8px',
                    borderBottomRightRadius: '8px',
                    color: '#FFFFFF',
                    fontSize: '1rem',
                    letterSpacing: '1px'
                  }}
                />
              </div>
              <span style={{ display: 'block', fontSize: '0.78rem', color: 'var(--text-muted, #94A3B8)', marginTop: '4px' }}>
                India mobile numbers only (10 digits)
              </span>
            </div>

            <button
              type="submit"
              disabled={loading || phone.length !== 10}
              style={{
                width: '100%',
                padding: '14px',
                background: phone.length === 10 ? '#6C63FF' : '#3B3A5A',
                color: '#FFFFFF',
                border: 'none',
                borderRadius: '8px',
                fontSize: '1rem',
                fontWeight: 600,
                cursor: phone.length === 10 && !loading ? 'pointer' : 'not-allowed',
                transition: 'background 0.2s',
                marginBottom: '16px'
              }}
            >
              {loading ? 'Sending OTP...' : 'Get OTP →'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyOtp}>
            <div
              onPaste={handlePaste}
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                gap: '8px',
                marginBottom: '22px'
              }}
            >
              {otpValues.map((val, idx) => (
                <input
                  key={idx}
                  ref={(el) => (otpInputsRef.current[idx] = el)}
                  type="text"
                  inputMode="numeric"
                  maxLength={1}
                  value={val}
                  onChange={(e) => handleOtpChange(idx, e.target.value)}
                  onKeyDown={(e) => handleKeyDown(idx, e)}
                  style={{
                    width: '46px',
                    height: '52px',
                    textAlign: 'center',
                    fontSize: '1.3rem',
                    fontWeight: 700,
                    background: 'var(--bg-primary, #0B0F17)',
                    border: val ? '2px solid #6C63FF' : '1px solid var(--border-subtle, #1E293B)',
                    borderRadius: '8px',
                    color: '#FFFFFF',
                    outline: 'none'
                  }}
                />
              ))}
            </div>

            <button
              type="submit"
              disabled={loading || otpValues.join('').length !== 6}
              style={{
                width: '100%',
                padding: '14px',
                background: otpValues.join('').length === 6 ? '#6C63FF' : '#3B3A5A',
                color: '#FFFFFF',
                border: 'none',
                borderRadius: '8px',
                fontSize: '1rem',
                fontWeight: 600,
                cursor: otpValues.join('').length === 6 && !loading ? 'pointer' : 'not-allowed',
                transition: 'background 0.2s',
                marginBottom: '14px'
              }}
            >
              {loading ? 'Verifying...' : 'Verify & Continue →'}
            </button>

            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.82rem', marginBottom: '16px' }}>
              <button
                type="button"
                onClick={handleRequestOtp}
                disabled={loading}
                style={{
                  background: 'none',
                  border: 'none',
                  color: '#6C63FF',
                  cursor: 'pointer',
                  padding: 0,
                  textDecoration: 'underline'
                }}
              >
                Resend OTP
              </button>
              <button
                type="button"
                onClick={() => {
                  setStep('PHONE');
                  setOtpValues(['', '', '', '', '', '']);
                  setError(null);
                  setInfoMessage(null);
                }}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--text-secondary, #9CA3AF)',
                  cursor: 'pointer',
                  padding: 0
                }}
              >
                Change Phone
              </button>
            </div>
          </form>
        )}

        {/* Skip for now Link */}
        <div style={{ borderTop: '1px solid var(--border-subtle, #1E293B)', paddingTop: '16px', marginTop: '12px' }}>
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
            Skip for now &rarr; Continue anonymously
          </button>
        </div>
      </div>
    </div>
  );
}
