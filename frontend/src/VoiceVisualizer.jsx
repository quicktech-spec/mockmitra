import React, { useEffect, useRef } from 'react';
import { INTERVIEW_STATES, STATE_METADATA } from './interviewState';

const NUM_DOTS = 27;
const BASE_DOT_RADIUS = 3.5; // Capsule radius (width = 7px)
const MIN_HEIGHT = 7;        // Round dot at rest (equal to diameter)
const MAX_HEIGHT = 64;       // Maximum height on peak volume
const LERP_FACTOR = 0.08;    // Color and height interpolation speed

export default function VoiceVisualizer({ state = INTERVIEW_STATES.IDLE, level = 0 }) {
  const canvasRef = useRef(null);
  const animFrameRef = useRef(null);

  // Animation and interpolation state references
  const currentRgbRef = useRef([...STATE_METADATA[INTERVIEW_STATES.IDLE].colorRgb]);
  const heightsRef = useRef(new Array(NUM_DOTS).fill(MIN_HEIGHT));
  const timeRef = useRef(0);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');

    // Check prefers-reduced-motion media query
    const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
    let reducedMotion = mediaQuery.matches;

    const handleMotionChange = (e) => {
      reducedMotion = e.matches;
    };
    mediaQuery.addEventListener('change', handleMotionChange);

    const render = () => {
      const dpr = window.devicePixelRatio || 1;
      const rect = canvas.getBoundingClientRect();

      if (rect.width <= 0 || rect.height <= 0) {
        return;
      }

      // Ensure crisp high-DPI rendering
      if (canvas.width !== Math.round(rect.width * dpr) || canvas.height !== Math.round(rect.height * dpr)) {
        canvas.width = Math.round(rect.width * dpr);
        canvas.height = Math.round(rect.height * dpr);
      }

      ctx.save();
      ctx.scale(dpr, dpr);
      ctx.clearRect(0, 0, rect.width, rect.height);

      // Target color from state metadata
      const targetMeta = STATE_METADATA[state] || STATE_METADATA[INTERVIEW_STATES.IDLE];
      const targetRgb = targetMeta.colorRgb;

      // Smooth color fade over ~300ms (LERP)
      const currentRgb = currentRgbRef.current;
      for (let c = 0; c < 3; c++) {
        currentRgb[c] += (targetRgb[c] - currentRgb[c]) * LERP_FACTOR;
      }
      const currentColor = `rgb(${Math.round(currentRgb[0])}, ${Math.round(currentRgb[1])}, ${Math.round(currentRgb[2])})`;

      // Advance time for continuous movement
      const speedMultiplier = reducedMotion ? 0.3 : 1.0;
      timeRef.current += 0.04 * speedMultiplier;
      const t = timeRef.current;

      const centerX = rect.width / 2;
      const centerY = rect.height / 2;

      // Spacing configuration
      const totalWidth = Math.max(40, Math.min(rect.width - 24, 460));
      const dotSpacing = totalWidth / (NUM_DOTS - 1);
      const startX = centerX - totalWidth / 2;
      const midIndex = (NUM_DOTS - 1) / 2;

      // Soft glow backdrop
      const glowRadius = Math.max(10, totalWidth / 2);
      const gradient = ctx.createRadialGradient(centerX, centerY, 5, centerX, centerY, glowRadius);
      gradient.addColorStop(0, `rgba(${Math.round(currentRgb[0])}, ${Math.round(currentRgb[1])}, ${Math.round(currentRgb[2])}, 0.22)`);
      gradient.addColorStop(1, 'rgba(11, 15, 23, 0)');
      ctx.fillStyle = gradient;
      ctx.fillRect(0, 0, rect.width, rect.height);

      ctx.fillStyle = currentColor;

      // Calculate and draw each capsule
      for (let i = 0; i < NUM_DOTS; i++) {
        // Bell-shaped envelope: Gaussian weighting centered at middle dot
        const distFromCenter = Math.abs(i - midIndex);
        const envelope = Math.exp(-Math.pow(distFromCenter / 6.2, 2));

        let targetH = MIN_HEIGHT;
        const normalizedLevel = Math.max(0, Math.min(1, level));

        switch (state) {
          case INTERVIEW_STATES.IDLE: {
            // Gentle breathing wave
            const breathe = Math.sin(t * 1.6 + i * 0.18);
            targetH = MIN_HEIGHT + (breathe * 3.5 + 3.5) * envelope * (reducedMotion ? 0.4 : 1.0);
            break;
          }
          case INTERVIEW_STATES.LISTENING: {
            // Heights follow real microphone loudness with envelope
            const dynamicNoise = Math.sin(t * 7.0 + i * 0.5) * 4.0;
            const micBoost = normalizedLevel * (MAX_HEIGHT - MIN_HEIGHT);
            targetH = MIN_HEIGHT + (micBoost + dynamicNoise * (normalizedLevel > 0.05 ? 1 : 0.2)) * envelope;
            break;
          }
          case INTERVIEW_STATES.THINKING: {
            // Travelling wave from left to right
            const wave = Math.sin(t * 4.5 - i * 0.45);
            targetH = MIN_HEIGHT + (wave * 0.5 + 0.5) * 26 * envelope * (reducedMotion ? 0.3 : 1.0);
            break;
          }
          case INTERVIEW_STATES.SPEAKING: {
            // Heights follow audio playback loudness with speech dynamics
            const speechJitter = Math.cos(t * 9.0 + i * 0.8) * 6.0;
            const audioBoost = normalizedLevel * (MAX_HEIGHT - MIN_HEIGHT);
            targetH = MIN_HEIGHT + (audioBoost + speechJitter * (normalizedLevel > 0.05 ? 1 : 0.1)) * envelope;
            break;
          }
          case INTERVIEW_STATES.ERROR:
          default: {
            // Flat short dots
            targetH = MIN_HEIGHT;
            break;
          }
        }

        // Smooth height transition
        heightsRef.current[i] += (targetH - heightsRef.current[i]) * 0.22;
        const currentH = Math.max(MIN_HEIGHT, heightsRef.current[i]);

        const x = startX + i * dotSpacing;
        const topY = centerY - currentH / 2;
        const radius = BASE_DOT_RADIUS;

        // Draw rounded capsule
        ctx.beginPath();
        ctx.moveTo(x - radius, topY + radius);
        ctx.arc(x, topY + radius, radius, Math.PI, 0, false);
        ctx.lineTo(x + radius, topY + currentH - radius);
        ctx.arc(x, topY + currentH - radius, radius, 0, Math.PI, false);
        ctx.closePath();
        ctx.fill();
      }

      ctx.restore();
      animFrameRef.current = requestAnimationFrame(render);
    };

    animFrameRef.current = requestAnimationFrame(render);

    return () => {
      if (animFrameRef.current) {
        cancelAnimationFrame(animFrameRef.current);
      }
      mediaQuery.removeEventListener('change', handleMotionChange);
    };
  }, [state, level]);

  return (
    <div className="voice-visualizer-container">
      <canvas
        ref={canvasRef}
        className="voice-visualizer-canvas"
        style={{ width: '100%', height: '140px' }}
      />
    </div>
  );
}
