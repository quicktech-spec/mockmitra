/**
 * Audio Recorder Service
 * Captures microphone audio with noise suppression and echo cancellation,
 * converts audio to 16,000 Hz 16-bit linear PCM, streams audio chunks over WebSocket,
 * and computes real-time RMS loudness to drive the visualizer dots.
 */

export class AudioRecorder {
  constructor(options = {}) {
    this.targetSampleRate = options.targetSampleRate || 16000;
    this.bufferSize = options.bufferSize || 4096;
    this.onAudioChunk = options.onAudioChunk || (() => {});
    this.onLoudness = options.onLoudness || (() => {});
    this.onError = options.onError || (() => {});

    this.stream = null;
    this.audioCtx = null;
    this.sourceNode = null;
    this.processorNode = null;
    this.isStreaming = false;
    this.isActive = false;
    this.isMuted = false;
    this.preRollBuffer = [];
  }

  setMuted(muted) {
    this.isMuted = Boolean(muted);
  }

  async start() {
    if (this.isActive) return;

    try {
      if (!navigator?.mediaDevices?.getUserMedia) {
        const notSupportedErr = new Error(
          'Microphone API is not available. If you opened the site via a local IP address (e.g. 192.168.x.x), please use http://localhost:5173/ or HTTPS.'
        );
        notSupportedErr.name = 'NotSupportedError';
        throw notSupportedErr;
      }

      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1
        }
      });

      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      this.audioCtx = new AudioContextClass();
      
      if (this.audioCtx.state === 'suspended') {
        await this.audioCtx.resume();
      }

      const inputSampleRate = this.audioCtx.sampleRate;
      this.sourceNode = this.audioCtx.createMediaStreamSource(this.stream);

      // ScriptProcessorNode for wide browser compatibility and sample downsampling
      this.processorNode = this.audioCtx.createScriptProcessor(this.bufferSize, 1, 1);

      this.processorNode.onaudioprocess = (event) => {
        if (this.isMuted) {
          this.onLoudness(0);
          return;
        }
        const inputData = event.inputBuffer.getChannelData(0);
        
        // 1. Calculate RMS volume
        let sumSquares = 0;
        for (let i = 0; i < inputData.length; i++) {
          sumSquares += inputData[i] * inputData[i];
        }
        const rms = Math.sqrt(sumSquares / inputData.length);
        // Normalize RMS to [0, 1] range with human-friendly curve
        const normalizedLoudness = Math.min(1.0, rms * 4.5);
        this.onLoudness(normalizedLoudness);

        // 2. Downsample to 16kHz PCM16 and stream
        const pcm16Buffer = this._downsampleToPcm16(inputData, inputSampleRate, this.targetSampleRate);
        if (this.isStreaming) {
          if (this.preRollBuffer && this.preRollBuffer.length > 0) {
            // Flush pre-roll buffer to prevent clipping of the initial words
            for (const chunk of this.preRollBuffer) {
              this.onAudioChunk(chunk);
            }
            this.preRollBuffer = [];
          }
          this.onAudioChunk(pcm16Buffer);
        } else {
          // Circular ring buffer of the last ~350ms before active listening starts
          if (!this.preRollBuffer) this.preRollBuffer = [];
          this.preRollBuffer.push(pcm16Buffer);
          if (this.preRollBuffer.length > 3) {
            this.preRollBuffer.shift();
          }
        }
      };

      this.sourceNode.connect(this.processorNode);
      this.processorNode.connect(this.audioCtx.destination);
      this.isActive = true;

    } catch (err) {
      console.warn('[AudioRecorder] Microphone capture failed:', err);
      let errCode = 'MICROPHONE_ERROR';
      let errMsg = 'Could not access microphone.';

      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        errCode = 'PERMISSION_DENIED';
        errMsg = 'Microphone access was denied. Please allow microphone permissions in your browser to proceed.';
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
        errCode = 'NO_MICROPHONE';
        errMsg = 'No microphone device was detected on your system. Please connect a microphone.';
      } else if (err.name === 'NotSupportedError') {
        errCode = 'NOT_SUPPORTED';
        errMsg = err.message;
      }

      this.onError({ code: errCode, message: errMsg, error: err });
      this.stop();
      throw err;
    }
  }

  setStreaming(streaming) {
    this.isStreaming = Boolean(streaming);
  }

  async stopStreamingAndFlush() {
    // Prompt 8: Flush the last audio chunk before signaling end_answer
    this.isStreaming = false;
    await new Promise((resolve) => setTimeout(resolve, 60));
  }

  _downsampleToPcm16(inputBuffer, inputSampleRate, targetSampleRate) {
    if (targetSampleRate === inputSampleRate) {
      const pcm16 = new Int16Array(inputBuffer.length);
      for (let i = 0; i < inputBuffer.length; i++) {
        const s = Math.max(-1, Math.min(1, inputBuffer[i]));
        pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
      }
      return pcm16.buffer;
    }

    const ratio = inputSampleRate / targetSampleRate;
    const targetLength = Math.round(inputBuffer.length / ratio);
    const pcm16 = new Int16Array(targetLength);

    for (let i = 0; i < targetLength; i++) {
      const originIdx = Math.round(i * ratio);
      const s = Math.max(-1, Math.min(1, inputBuffer[originIdx] || 0));
      pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7FFF;
    }

    return pcm16.buffer;
  }

  stop() {
    this.isActive = false;
    this.isStreaming = false;

    if (this.processorNode) {
      try {
        this.processorNode.disconnect();
      } catch (e) {}
      this.processorNode = null;
    }

    if (this.sourceNode) {
      try {
        this.sourceNode.disconnect();
      } catch (e) {}
      this.sourceNode = null;
    }

    if (this.stream) {
      try {
        this.stream.getTracks().forEach((track) => track.stop());
      } catch (e) {}
      this.stream = null;
    }

    if (this.audioCtx && this.audioCtx.state !== 'closed') {
      try {
        this.audioCtx.close().catch(() => {});
      } catch (e) {}
      this.audioCtx = null;
    }

    this.onLoudness(0);
  }
}
