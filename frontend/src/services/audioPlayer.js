/**
 * Audio Player Service
 * Decodes and sequences streamed TTS audio chunks (base64 MP3) via Web Audio API.
 * Connects playback through an AnalyserNode to calculate real-time playback loudness
 * for driving the speaking wave on the visualizer.
 * Supports instantaneous cutoff (<10ms) on candidate interruption.
 */

export class AudioPlayer {
  constructor(options = {}) {
    this.onLoudness = options.onLoudness || (() => {});
    this.onPlaybackComplete = options.onPlaybackComplete || (() => {});
    this.onAudioStarted = options.onAudioStarted || null;
    this.onError = options.onError || (() => {});

    this.audioCtx = null;
    this.analyser = null;
    this.animFrame = null;
    this.queue = [];
    this.activeSources = [];
    this.isPlaying = false;
    this.isCancelled = false;
    this.pendingLastChunk = false;
    this.activeTurnId = 0;
    this.nextScheduleTime = 0;
    this.playbackLog = [];
  }

  _initContext() {
    if (!this.audioCtx || this.audioCtx.state === 'closed') {
      const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      this.audioCtx = new AudioCtxClass();
      this.analyser = this.audioCtx.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.smoothingTimeConstant = 0.3;
      this.analyser.connect(this.audioCtx.destination);
    }
    if (this.audioCtx.state === 'suspended') {
      this.audioCtx.resume().catch(() => {});
    }
  }

  setActiveTurn(turnId) {
    if (turnId && turnId > this.activeTurnId) {
      console.log(`[AudioPlayer] Advancing active turn from ${this.activeTurnId} to ${turnId}. Clearing older audio.`);
      this.activeTurnId = turnId;
      this.clearQueue();
    }
  }

  clearQueue() {
    this.queue = [];
    this.pendingLastChunk = false;
    this.nextScheduleTime = 0;
    for (const src of this.activeSources) {
      try {
        src.stop();
        src.disconnect();
      } catch (e) {}
    }
    this.activeSources = [];
    this.isPlaying = false;
    this._stopLoudnessTracking();
  }

  async queueChunk({ audioBase64, sentenceIdx, isLast, turnId, isAck }) {
    if (this.isCancelled) return;
    if (turnId && this.activeTurnId && turnId < this.activeTurnId) {
      console.log(`[AudioPlayer] Dropping stale audio chunk from turn ${turnId} (current active turn is ${this.activeTurnId}).`);
      return;
    }
    if (turnId && turnId > this.activeTurnId) {
      this.activeTurnId = turnId;
    }

    this._initContext();

    if (isLast) {
      this.pendingLastChunk = true;
    }

    try {
      const arrayBuffer = this._base64ToArrayBuffer(audioBase64);
      const audioBuffer = await this.audioCtx.decodeAudioData(arrayBuffer);
      
      if (this.isCancelled) return;
      if (turnId && turnId < this.activeTurnId) return;

      this.queue.push({
        buffer: audioBuffer,
        sentenceIdx,
        isLast: Boolean(isLast),
        turnId: turnId || this.activeTurnId,
        isAck: Boolean(isAck)
      });

      this._scheduleQueue();
    } catch (err) {
      console.warn('[AudioPlayer] Error decoding audio chunk:', err);
      this.onError(err);
    }
  }

  _scheduleQueue() {
    if (this.isCancelled || this.queue.length === 0) return;

    this.isPlaying = true;
    this._startLoudnessTracking();

    const now = this.audioCtx.currentTime;
    let scheduledTime = Math.max(now, this.nextScheduleTime);

    while (this.queue.length > 0) {
      const item = this.queue.shift();
      const source = this.audioCtx.createBufferSource();
      source.buffer = item.buffer;
      source.connect(this.analyser);

      const startTime = scheduledTime;
      const duration = item.buffer.duration;
      const endTime = startTime + duration;

      source.start(startTime);
      this.activeSources.push(source);

      const playDelayMs = Math.max(0, (startTime - now) * 1000);
      const physicalStartTime = performance.now() + playDelayMs;

      if (this.onAudioStarted) {
        try {
          this.onAudioStarted({
            turnId: item.turnId,
            sentenceIdx: item.sentenceIdx,
            isAck: Boolean(item.isAck),
            physicalStartTime,
            scheduledStart: startTime,
            duration
          });
        } catch (e) {
          console.warn('[AudioPlayer] Error in onAudioStarted callback:', e);
        }
      }

      this.playbackLog.push({
        sentenceIdx: item.sentenceIdx,
        turnId: item.turnId,
        isAck: Boolean(item.isAck),
        scheduledStart: startTime,
        duration: duration,
        scheduledEnd: endTime,
        physicalStartTime
      });

      scheduledTime = endTime;
      this.nextScheduleTime = scheduledTime;

      source.onended = () => {
        const idx = this.activeSources.indexOf(source);
        if (idx !== -1) {
          this.activeSources.splice(idx, 1);
        }
        if (this.activeSources.length === 0 && this.queue.length === 0) {
          this.isPlaying = false;
          this.nextScheduleTime = 0;
          this._stopLoudnessTracking();
          if (this.pendingLastChunk) {
            this.pendingLastChunk = false;
            this.onPlaybackComplete();
          }
        }
      };
    }
  }

  _startLoudnessTracking() {
    if (this.animFrame) return;

    const dataArray = new Uint8Array(this.analyser.frequencyBinCount);

    const track = () => {
      if (!this.isPlaying || this.isCancelled) {
        this._stopLoudnessTracking();
        return;
      }

      this.analyser.getByteFrequencyData(dataArray);
      let sum = 0;
      for (let i = 0; i < dataArray.length; i++) {
        sum += dataArray[i];
      }
      const avg = sum / dataArray.length;
      // Normalize playback volume to [0, 1] range for speaking wave
      const normalized = Math.min(1.0, avg / 85.0);
      this.onLoudness(normalized);

      this.animFrame = requestAnimationFrame(track);
    };

    this.animFrame = requestAnimationFrame(track);
  }

  _stopLoudnessTracking() {
    if (this.animFrame) {
      cancelAnimationFrame(this.animFrame);
      this.animFrame = null;
    }
    this.onLoudness(0);
  }

  stop() {
    this.isCancelled = true;
    this.isPlaying = false;
    this.pendingLastChunk = false;
    this.queue = [];
    this.nextScheduleTime = 0;

    this._stopLoudnessTracking();

    for (const src of this.activeSources) {
      try {
        src.stop();
        src.disconnect();
      } catch (e) {}
    }
    this.activeSources = [];

    // Reset cancellation flag after 50ms so future sentences can play
    setTimeout(() => {
      this.isCancelled = false;
    }, 50);
  }

  _base64ToArrayBuffer(base64) {
    const binaryString = window.atob(base64);
    const len = binaryString.length;
    const bytes = new Uint8Array(len);
    for (let i = 0; i < len; i++) {
      bytes[i] = binaryString.charCodeAt(i);
    }
    return bytes.buffer;
  }
}
