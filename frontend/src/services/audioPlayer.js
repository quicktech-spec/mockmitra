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
    this.onError = options.onError || (() => {});

    this.audioCtx = null;
    this.analyser = null;
    this.animFrame = null;
    this.queue = [];
    this.currentSource = null;
    this.isPlaying = false;
    this.isCancelled = false;
    this.pendingLastChunk = false;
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

  async queueChunk({ audioBase64, sentenceIdx, isLast }) {
    if (this.isCancelled) return;
    this._initContext();

    if (isLast) {
      this.pendingLastChunk = true;
    }

    try {
      const arrayBuffer = this._base64ToArrayBuffer(audioBase64);
      const audioBuffer = await this.audioCtx.decodeAudioData(arrayBuffer);
      
      if (this.isCancelled) return;

      this.queue.push({
        buffer: audioBuffer,
        sentenceIdx,
        isLast: Boolean(isLast)
      });

      if (!this.isPlaying) {
        this._playNext();
      }
    } catch (err) {
      console.warn('[AudioPlayer] Error decoding audio chunk:', err);
      this.onError(err);
    }
  }

  _playNext() {
    if (this.isCancelled) return;

    if (this.queue.length === 0) {
      this.isPlaying = false;
      this._stopLoudnessTracking();
      if (this.pendingLastChunk) {
        this.pendingLastChunk = false;
        this.onPlaybackComplete();
      }
      return;
    }

    this.isPlaying = true;
    const item = this.queue.shift();

    try {
      const source = this.audioCtx.createBufferSource();
      source.buffer = item.buffer;
      source.connect(this.analyser);
      this.currentSource = source;

      this._startLoudnessTracking();

      source.onended = () => {
        if (this.currentSource === source) {
          this.currentSource = null;
          this._playNext();
        }
      };

      source.start(0);
    } catch (err) {
      console.warn('[AudioPlayer] Playback error:', err);
      this.currentSource = null;
      this._playNext();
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

    this._stopLoudnessTracking();

    if (this.currentSource) {
      try {
        this.currentSource.stop();
        this.currentSource.disconnect();
      } catch (e) {}
      this.currentSource = null;
    }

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
