import sys
import os
import yaml
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, ConfigDict, model_validator, field_validator
from dotenv import dotenv_values, load_dotenv

class Settings(BaseModel):
    model_config = ConfigDict(validate_assignment=True)
    groq_api_key: str = Field(..., description="Groq Cloud API Key")
    groq_api_key_2: str = Field(default="", description="Secondary Groq API Key")
    groq_api_key_3: str = Field(default="", description="Tertiary Groq API Key")
    gemini_api_key: str = Field(default="", description="Google Gemini API Key")
    gemini_api_key_2: str = Field(default="", description="Secondary Gemini API Key")
    gemini_api_key_3: str = Field(default="", description="Tertiary Gemini API Key")
    live_chat_model: str = Field(default="qwen/qwen3.8-27b", description="Primary conversational chat model")
    fallback_chat_model: str = Field(default="openai/gpt-oss-20b", description="Secondary Groq chat fallback")
    gemini_fallback_model: str = Field(default="gemini-3.8-flash", description="Gemini fallback chat model")
    evaluator_provider: str = Field(default="groq", description="Evaluator provider: groq or gemini")
    evaluator_model: str = Field(default="qwen/qwen3.8-27b", description="Evaluator model")
    per_answer_model: str = Field(default="qwen/qwen3.8-27b", description="Fast per-answer scoring model")
    evaluation_model: str = Field(default="openai/gpt-oss-120b", description="Evaluation and scoring model")
    planner_model: str = Field(default="qwen/qwen3.8-27b", description="Plan generation model")
    stt_model: str = Field(default="whisper-large-v3-turbo", description="Speech-to-text model")
    tts_voice_en: str = Field(default="en-IN-NeerjaNeural", description="English TTS voice")
    tts_voice_hi: str = Field(default="hi-IN-SwaraNeural", description="Hindi/Hinglish TTS voice")
    tts_engine: str = Field(default="kokoro", description="TTS engine: kokoro or edge")
    tts_voice: str = Field(default="af_heart", description="Default pinned TTS voice")
    tts_style_preset: str = Field(default="neutral", description="TTS style preset: neutral or warm")
    tts_speed: float = Field(default=1.0, description="TTS playback speed")
    tts_model_type: str = Field(default="fp32", description="Kokoro model type: fp32 or int8")
    gemini_timeout_s: float = Field(default=10.0, description="Gemini call timeout in seconds")
    t_low: float = Field(default=50.0, description="Decision engine low threshold")
    t_high: float = Field(default=72.0, description="Decision engine high threshold")
    evaluator_thresholds: Dict[str, Dict[str, Any]] = Field(
        default_factory=dict,
        description="Per-model calibrated decision thresholds"
    )
    vad_backend: str = Field(default="silero_onnx", description="VAD engine: silero_onnx or webrtcvad")
    end_of_speech_silence_s: float = Field(default=3.0, ge=1.0, le=8.0, description="Silence after speech to trigger end-of-speech")
    vad_silence_after_speech_s: float = Field(default=3.0, ge=1.0, le=8.0, description="Alias for end_of_speech_silence_s")
    turn_processing_timeout_s: float = Field(default=20.0, ge=1.0, le=120.0, description="Overall cap on THINKING/turn processing")
    speculative_start_s: float = Field(default=1.5, ge=0.5, le=5.0, description="Silence duration to trigger speculative background processing")
    no_speech_timeout_s: float = Field(default=10.0, ge=3.0, le=30.0, description="Timeout before repeat prompt if no speech detected")
    vad_no_speech_timeout_s: float = Field(default=10.0, ge=3.0, le=30.0, description="Alias for no_speech_timeout_s")
    max_answer_s: float = Field(default=180.0, ge=30.0, le=600.0, description="Maximum recording duration before hard stop")
    vad_max_answer_duration_s: float = Field(default=180.0, ge=30.0, le=600.0, description="Alias for max_answer_s")
    vad_min_speech_duration_s: float = Field(default=0.3, description="Minimum speech duration to count as an utterance")
    vad_speech_threshold: float = Field(default=0.5, description="Silero speech probability threshold")
    vad_energy_floor: float = Field(default=0.001, description="RMS energy floor above which audio chunk triggers candidate speech start")
    cross_question_grace_s: float = Field(default=5.0, description="Mandatory pre-speech grace period for cross-questions in seconds")
    max_role_length: int = Field(default=100, description="Max allowed characters for target role")
    max_jd_length: int = Field(default=6000, description="Max allowed characters for job description")
    max_resume_length: int = Field(default=6000, description="Max allowed characters for candidate resume")
    max_candidate_answer_chars: int = Field(default=2500, description="Max allowed characters for candidate answer")
    max_audio_duration_seconds: float = Field(default=120.0, description="Max audio recording duration in seconds")
    max_ws_message_bytes: int = Field(default=10 * 1024 * 1024, description="Max WebSocket message size in bytes")
    max_audio_chunk_bytes: int = Field(default=512 * 1024, description="Max audio chunk size in bytes")
    max_concurrent_sessions_per_device: int = Field(default=3, description="Max concurrent sessions per device_id or IP")
    max_session_starts_per_ip_per_minute: int = Field(default=10, description="Max session starts per IP per minute")
    jwt_secret: str = Field(default="dev-secret-change-in-prod", description="JWT secret key for auth tokens")
    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:3000",
            "http://127.0.0.1:3000"
        ],
        description="Allowed CORS origins"
    )
    daily_cost_cap_usd: float = Field(default=5.0, description="Max daily spend limit across all models in USD")
    rate_limit_token_budget_60s: int = Field(default=5000, description="Rolling 60s estimated-token budget per key (default: 5000 for qwen)")
    max_concurrent_evaluators: int = Field(default=2, description="Cap of concurrent background evaluator calls")
    routing: Dict[str, List[Dict[str, str]]] = Field(
        default_factory=lambda: {
            "evaluator": [
                {"provider": "groq", "model": "qwen/qwen3.8-27b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ],
            "cross_question": [
                {"provider": "groq", "model": "openai/gpt-oss-20b"},
                {"provider": "groq", "model": "qwen/qwen3.8-27b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ],
            "report_text": [
                {"provider": "groq", "model": "openai/gpt-oss-120b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ]
        },
        description="Per-call-type model routing orders"
    )

    @model_validator(mode="after")
    def validate_speculative_silence(self):
        if self.speculative_start_s >= self.end_of_speech_silence_s:
            raise ValueError(f"speculative_start_s ({self.speculative_start_s}s) must be less than end_of_speech_silence_s ({self.end_of_speech_silence_s}s)")
        return self

    @field_validator("tts_engine", mode="before")
    @classmethod
    def validate_tts_engine(cls, v: str) -> str:
        clean = (v or "").strip().lower()
        if clean not in {"kokoro", "edge"}:
            raise ValueError(f"tts_engine must be either 'kokoro' or 'edge', got '{v}'")
        return clean

    @field_validator("tts_style_preset", mode="before")
    @classmethod
    def validate_tts_style_preset(cls, v: str) -> str:
        clean = (v or "").strip().lower()
        if clean not in {"neutral", "warm"}:
            raise ValueError(f"tts_style_preset must be either 'neutral' or 'warm', got '{v}'")
        return clean

    groq_timeout_s: float = Field(default=12.0, description="Groq API timeout in seconds")
    edge_tts_timeout_s: float = Field(default=10.0, description="Edge-TTS timeout in seconds")
    retention_audio_days: int = Field(default=7, ge=1, le=365, description="Audio retention duration in days")
    weights: Dict[str, float] = Field(
        default_factory=lambda: {
            "relevance": 0.30,
            "depth_and_evidence": 0.30,
            "structure_and_clarity": 0.20,
            "professionalism": 0.20
        },
        description="Scoring dimension weights"
    )

    @property
    def scoring_weights(self) -> Dict[str, float]:
        return self.weights

    @scoring_weights.setter
    def scoring_weights(self, val: Dict[str, float]):
        self.weights = val

def load_settings(env_path: Optional[str] = None) -> Settings:
    """
    Loads configuration settings.
    Non-secret settings and thresholds are loaded from config.yaml.
    Secrets (API keys) are loaded strictly from .env per AGENTS.md rule 10.
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_yaml_path = os.path.join(base_dir, "config.yaml")

    yaml_data = {}
    if os.path.exists(config_yaml_path):
        try:
            with open(config_yaml_path, "r", encoding="utf-8") as f:
                yaml_data = yaml.safe_load(f) or {}
        except Exception as e:
            yaml_data = {}

    models_cfg = yaml_data.get("models", {})
    thresholds_cfg = yaml_data.get("thresholds", {})
    vad_cfg = dict(yaml_data.get("vad", {}))

    # Support live backend override from backend/config.yaml or backend/.env when not in test suite
    is_pytest = "PYTEST_CURRENT_TEST" in os.environ or any("pytest" in str(arg).lower() for arg in sys.argv)
    if not is_pytest:
        backend_cfg_path = os.path.join(base_dir, "backend", "config.yaml")
        if os.path.exists(backend_cfg_path):
            try:
                with open(backend_cfg_path, "r", encoding="utf-8") as f_b:
                    b_data = yaml.safe_load(f_b) or {}
                    b_vad = b_data.get("vad", {})
                    vad_cfg.update(b_vad)
            except Exception:
                pass
        backend_env_path = os.path.join(base_dir, "backend", ".env")
        if os.path.exists(backend_env_path):
            load_dotenv(backend_env_path, override=True)
        if os.getenv("END_OF_SPEECH_SILENCE_S"):
            try:
                val = float(os.getenv("END_OF_SPEECH_SILENCE_S"))
                vad_cfg["end_of_speech_silence_s"] = val
                vad_cfg["silence_after_speech_s"] = val
            except ValueError:
                pass
        if os.getenv("NO_SPEECH_TIMEOUT_S"):
            try:
                val = float(os.getenv("NO_SPEECH_TIMEOUT_S"))
                vad_cfg["no_speech_timeout_s"] = val
                vad_cfg["vad_no_speech_timeout_s"] = val
            except ValueError:
                pass
    limits_cfg = yaml_data.get("limits", {})
    security_cfg = yaml_data.get("security", {})
    weights_cfg = yaml_data.get("scoring_weights", {
        "relevance": 0.30,
        "depth_and_evidence": 0.30,
        "structure_and_clarity": 0.20,
        "professionalism": 0.20
    })

    tts_cfg = yaml_data.get("tts", {})
    if env_path:
        env_dict = dotenv_values(env_path)
        groq_key = (env_dict.get("GROQ_API_KEY") or "").strip()
        groq_key_2 = (env_dict.get("GROQ_API_KEY_2") or "").strip()
        groq_key_3 = (env_dict.get("GROQ_API_KEY_3") or "").strip()
        gemini_key = (env_dict.get("GEMINI_API_KEY") or "").strip()
        gemini_key_2 = (env_dict.get("GEMINI_API_KEY_2") or "").strip()
        gemini_key_3 = (env_dict.get("GEMINI_API_KEY_3") or "").strip()
        live_chat = (env_dict.get("LIVE_CHAT_MODEL") or models_cfg.get("live_chat_model") or "qwen/qwen3.8-27b").strip()
        fallback_chat = (env_dict.get("FALLBACK_CHAT_MODEL") or models_cfg.get("fallback_chat_model") or "openai/gpt-oss-20b").strip()
        gemini_fallback = (env_dict.get("GEMINI_FALLBACK_MODEL") or models_cfg.get("gemini_fallback_model") or "gemini-3.8-flash").strip()
        eval_prov = (env_dict.get("EVALUATOR_PROVIDER") or models_cfg.get("evaluator_provider") or "groq").strip()
        eval_mod = (env_dict.get("EVALUATOR_MODEL") or models_cfg.get("evaluator_model") or models_cfg.get("per_answer_model") or "qwen/qwen3.8-27b").strip()
        per_answer = (env_dict.get("PER_ANSWER_MODEL") or models_cfg.get("per_answer_model") or "qwen/qwen3.8-27b").strip()
        eval_model = (env_dict.get("EVALUATION_MODEL") or models_cfg.get("evaluation_model") or "openai/gpt-oss-120b").strip()
        planner_model = (env_dict.get("PLANNER_MODEL") or models_cfg.get("planner_model") or "qwen/qwen3.8-27b").strip()
        stt = (env_dict.get("STT_MODEL") or models_cfg.get("stt_model") or "whisper-large-v3-turbo").strip()
        tts_en = (env_dict.get("TTS_VOICE_EN") or models_cfg.get("tts_voice_en") or "en-IN-NeerjaNeural").strip()
        tts_hi = (env_dict.get("TTS_VOICE_HI") or models_cfg.get("tts_voice_hi") or "hi-IN-SwaraNeural").strip()
        tts_engine = (env_dict.get("TTS_ENGINE") or tts_cfg.get("engine") or "kokoro").strip()
        tts_voice = (env_dict.get("TTS_VOICE") or tts_cfg.get("voice") or "af_heart").strip()
        tts_style_preset = (env_dict.get("TTS_STYLE_PRESET") or tts_cfg.get("style_preset") or "neutral").strip()
        tts_speed = float(env_dict.get("TTS_SPEED") or tts_cfg.get("speed") or 1.0)
        tts_model_type = (env_dict.get("TTS_MODEL_TYPE") or tts_cfg.get("model_type") or "fp32").strip()
        gemini_timeout = float(env_dict.get("GEMINI_TIMEOUT_S") or models_cfg.get("gemini_timeout_s") or 3.0)
    else:
        default_env = os.path.join(base_dir, ".env")
        load_dotenv(default_env, override=False)
        groq_key = os.getenv("GROQ_API_KEY", "").strip()
        groq_key_2 = os.getenv("GROQ_API_KEY_2", "").strip()
        groq_key_3 = os.getenv("GROQ_API_KEY_3", "").strip()
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        gemini_key_2 = os.getenv("GEMINI_API_KEY_2", "").strip()
        gemini_key_3 = os.getenv("GEMINI_API_KEY_3", "").strip()
        live_chat = os.getenv("LIVE_CHAT_MODEL", models_cfg.get("live_chat_model") or "qwen/qwen3.8-27b").strip()
        fallback_chat = os.getenv("FALLBACK_CHAT_MODEL", models_cfg.get("fallback_chat_model") or "openai/gpt-oss-20b").strip()
        gemini_fallback = os.getenv("GEMINI_FALLBACK_MODEL", models_cfg.get("gemini_fallback_model") or "gemini-3.8-flash").strip()
        eval_prov = os.getenv("EVALUATOR_PROVIDER", models_cfg.get("evaluator_provider") or "groq").strip()
        eval_mod = os.getenv("EVALUATOR_MODEL", models_cfg.get("evaluator_model") or models_cfg.get("per_answer_model") or "qwen/qwen3.8-27b").strip()
        per_answer = os.getenv("PER_ANSWER_MODEL", models_cfg.get("per_answer_model") or "qwen/qwen3.8-27b").strip()
        eval_model = os.getenv("EVALUATION_MODEL", models_cfg.get("evaluation_model") or "openai/gpt-oss-120b").strip()
        planner_model = os.getenv("PLANNER_MODEL", models_cfg.get("planner_model") or "qwen/qwen3.8-27b").strip()
        stt = os.getenv("STT_MODEL", models_cfg.get("stt_model") or "whisper-large-v3-turbo").strip()
        tts_en = os.getenv("TTS_VOICE_EN", models_cfg.get("tts_voice_en") or "en-IN-NeerjaNeural").strip()
        tts_hi = os.getenv("TTS_VOICE_HI", models_cfg.get("tts_voice_hi") or "hi-IN-SwaraNeural").strip()
        tts_engine = os.getenv("TTS_ENGINE", tts_cfg.get("engine") or "kokoro").strip()
        tts_voice = os.getenv("TTS_VOICE", tts_cfg.get("voice") or "af_heart").strip()
        tts_style_preset = os.getenv("TTS_STYLE_PRESET", tts_cfg.get("style_preset") or "neutral").strip()
        tts_speed = float(os.getenv("TTS_SPEED", str(tts_cfg.get("speed") or 1.0)).strip())
        tts_model_type = os.getenv("TTS_MODEL_TYPE", tts_cfg.get("model_type") or "fp32").strip()
        gemini_timeout = float(os.getenv("GEMINI_TIMEOUT_S", str(models_cfg.get("gemini_timeout_s") or 3.0)).strip())

    if not groq_key:
        raise ValueError("GROQ_API_KEY is missing or empty. Please set it in your .env file.")

    retention_cfg = yaml_data.get("retention", {})
    retention_audio_days = int(os.getenv("RETENTION_AUDIO_DAYS", str(retention_cfg.get("audio_days", 7))).strip())
    t_low = float(thresholds_cfg.get("t_low", 50.0))
    t_high = float(thresholds_cfg.get("t_high", 72.0))

    return Settings(
        groq_api_key=groq_key,
        groq_api_key_2=groq_key_2,
        groq_api_key_3=groq_key_3,
        gemini_api_key=gemini_key,
        gemini_api_key_2=gemini_key_2,
        gemini_api_key_3=gemini_key_3,
        live_chat_model=live_chat,
        fallback_chat_model=fallback_chat,
        gemini_fallback_model=gemini_fallback,
        evaluator_provider=eval_prov,
        evaluator_model=eval_mod,
        per_answer_model=per_answer,
        evaluation_model=eval_model,
        planner_model=planner_model,
        stt_model=stt,
        tts_voice_en=tts_en,
        tts_voice_hi=tts_hi,
        tts_engine=tts_engine,
        tts_voice=tts_voice,
        tts_style_preset=tts_style_preset,
        tts_speed=tts_speed,
        tts_model_type=tts_model_type,
        gemini_timeout_s=gemini_timeout,
        t_low=t_low,
        t_high=t_high,
        evaluator_thresholds=yaml_data.get("evaluator_thresholds", {}),
        vad_backend=str(vad_cfg.get("backend", "silero_onnx")),
        end_of_speech_silence_s=float(vad_cfg.get("end_of_speech_silence_s", vad_cfg.get("silence_after_speech_s", 3.0))),
        vad_silence_after_speech_s=float(vad_cfg.get("end_of_speech_silence_s", vad_cfg.get("silence_after_speech_s", 3.0))),
        turn_processing_timeout_s=float(yaml_data.get("interview", {}).get("turn_processing_timeout_s", 20.0)),
        speculative_start_s=float(vad_cfg.get("speculative_start_s", 1.5)),
        no_speech_timeout_s=float(vad_cfg.get("no_speech_timeout_s", 10.0)),
        vad_no_speech_timeout_s=float(vad_cfg.get("no_speech_timeout_s", 10.0)),
        max_answer_s=float(vad_cfg.get("max_answer_s", vad_cfg.get("max_answer_duration_s", 180.0))),
        vad_max_answer_duration_s=float(vad_cfg.get("max_answer_s", vad_cfg.get("max_answer_duration_s", 180.0))),
        vad_min_speech_duration_s=float(vad_cfg.get("min_speech_duration_s", 0.3)),
        vad_speech_threshold=float(vad_cfg.get("speech_threshold", 0.5)),
        vad_energy_floor=float(vad_cfg.get("vad_energy_floor", 0.001)),
        cross_question_grace_s=float(yaml_data.get("cross_question_grace_s", vad_cfg.get("cross_question_grace_s", 5.0))),
        max_role_length=int(limits_cfg.get("max_role_length", 100)),
        max_jd_length=int(limits_cfg.get("max_jd_length", 6000)),
        max_resume_length=int(limits_cfg.get("max_resume_length", 6000)),
        max_candidate_answer_chars=int(limits_cfg.get("max_candidate_answer_chars", 2500)),
        max_audio_duration_seconds=float(limits_cfg.get("max_audio_duration_seconds", 120.0)),
        max_ws_message_bytes=int(limits_cfg.get("max_ws_message_bytes", 10 * 1024 * 1024)),
        max_audio_chunk_bytes=int(limits_cfg.get("max_audio_chunk_bytes", 512 * 1024)),
        max_concurrent_sessions_per_device=int(limits_cfg.get("max_concurrent_sessions_per_device", 3)),
        max_session_starts_per_ip_per_minute=int(limits_cfg.get("max_session_starts_per_ip_per_minute", 10)),
        cors_origins=security_cfg.get("cors_origins") or [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            "http://localhost:3000",
            "http://127.0.0.1:3000"
        ],
        daily_cost_cap_usd=float(limits_cfg.get("daily_cost_cap_usd", 5.0)),
        groq_timeout_s=float(limits_cfg.get("groq_timeout_s", 12.0)),
        edge_tts_timeout_s=float(limits_cfg.get("edge_tts_timeout_s", 10.0)),
        weights=weights_cfg,
        retention_audio_days=retention_audio_days,
        routing=yaml_data.get("routing") or {
            "evaluator": [
                {"provider": "groq", "model": "qwen/qwen3.8-27b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ],
            "cross_question": [
                {"provider": "groq", "model": "openai/gpt-oss-20b"},
                {"provider": "groq", "model": "qwen/qwen3.8-27b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ],
            "report_text": [
                {"provider": "groq", "model": "openai/gpt-oss-120b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ]
        },
    )
