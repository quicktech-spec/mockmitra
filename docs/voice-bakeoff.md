# Voice Bake-Off Report: Indian Accent & Emotional Naturalness

## 1. Executive Summary & Candidates Discovered
This report analyzes voice candidates for live technical and professional practice interviews with natural Indian accent fit and emotional expressiveness.
**Production Baseline Notice:** The production default voice (`af_heart`) remains untouched. No subjective quality judgments are claimed as facts: final preference is designated **NEEDS HUMAN**.

### Candidate Voices Discovered & Evaluated
| Engine | Voice ID | Gender | Locale | Style / Prosody Description |
| :--- | :--- | :---: | :---: | :--- |
| `edge_tts` | `en-IN-NeerjaNeural` | Female | `en-IN` | Standard Indian English neural |
| `edge_tts` | `en-IN-NeerjaExpressiveNeural` | Female | `en-IN` | Expressive Indian English neural |
| `edge_tts` | `en-IN-PrabhatNeural` | Male | `en-IN` | Standard Indian English male |
| `edge_tts` | `hi-IN-SwaraNeural` | Female | `hi-IN` | Indian Hindi/Hinglish female |
| `edge_tts` | `en-IN-NeerjaExpressiveNeural_warm` | Female | `en-IN` | Warm & empathetic prosody: rate -4%, pitch +2Hz |
| `kokoro` | `af_heart` | Female | `en-US` | Production baseline (American Female) |
| `kokoro` | `hf_alpha` | Female | `hi/Indic` | Kokoro Hindi-named female voice Alpha |
| `kokoro` | `hf_beta` | Female | `hi/Indic` | Kokoro Hindi-named female voice Beta |
| `kokoro` | `hm_omega` | Male | `hi/Indic` | Kokoro Hindi-named male voice Omega |
| `kokoro` | `hm_psi` | Male | `hi/Indic` | Kokoro Hindi-named male voice Psi |
| `kokoro` | `bf_emma` | Female | `en-GB` | British female (Commonwealth English) |
| `kokoro` | `bm_george` | Male | `en-GB` | British male (Commonwealth English) |
| `kokoro` | `hf_alpha_warm` | Female | `hi/Indic` | Calm & empathetic pacing: speed 0.92 |
| `kokoro` | `af_heart_warm` | Female | `en-US` | Calm & empathetic pacing: speed 0.92 |

### Note on Additional Engine Exploration: Piper TTS
- `piper-tts 1.8.0` was installed and verified in the environment.
- Piper's official voice registry (`rhasspy/piper-voices`) was scanned. While it offers Hindi (`hi_IN`), it contains **zero English-Indian (`en_IN`) voices**. Because this project targets English/Hinglish practice interviews, Piper was omitted from live sample generation in favor of native Indian-English neural engines.

---

## 2. Objective Performance Metrics (Aggregated per Voice)
*Live readiness criteria: Mean RTF <= 1.0 (faster than real-time on CPU) AND Mean Time to First Audio Chunk <= 1.0 s.*

| Voice Candidate | Engine | Mean Synth (s) | Mean Audio (s) | Mean RTF | Mean First Chunk (s) | Mean RMS (dBFS) | Clipping % | Live Suitability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `en-IN-NeerjaNeural` | `edge_tts` | 4.28s | 8.92s | 0.53 | 2.43s | -22.0 | 0.00% | **too slow for live** |
| `en-IN-NeerjaExpressiveNeural` | `edge_tts` | 2.89s | 8.66s | 0.37 | 1.77s | -20.9 | 0.00% | **too slow for live** |
| `en-IN-PrabhatNeural` | `edge_tts` | 2.52s | 9.44s | 0.33 | 1.52s | -17.4 | 0.00% | **too slow for live** |
| `hi-IN-SwaraNeural` | `edge_tts` | 3.73s | 9.28s | 0.46 | 2.15s | -22.4 | 0.00% | **too slow for live** |
| `en-IN-NeerjaExpressiveNeural_warm` | `edge_tts` | 2.47s | 9.01s | 0.33 | 1.57s | -20.9 | 0.00% | **too slow for live** |
| `af_heart` | `kokoro` | 3.31s | 7.48s | 0.46 | 3.31s | -24.2 | 0.00% | **too slow for live** |
| `hf_alpha` | `kokoro` | 3.24s | 7.62s | 0.45 | 3.24s | -17.7 | 0.00% | **too slow for live** |
| `hf_beta` | `kokoro` | 3.07s | 7.07s | 0.46 | 3.07s | -19.0 | 0.00% | **too slow for live** |
| `hm_omega` | `kokoro` | 3.36s | 7.88s | 0.45 | 3.36s | -18.6 | 0.00% | **too slow for live** |
| `hm_psi` | `kokoro` | 3.34s | 7.85s | 0.45 | 3.34s | -20.2 | 0.00% | **too slow for live** |
| `bf_emma` | `kokoro` | 3.03s | 6.91s | 0.45 | 3.03s | -22.7 | 0.00% | **too slow for live** |
| `bm_george` | `kokoro` | 3.32s | 7.99s | 0.43 | 3.32s | -22.6 | 0.00% | **too slow for live** |
| `hf_alpha_warm` | `kokoro` | 3.41s | 8.01s | 0.45 | 3.41s | -17.7 | 0.00% | **too slow for live** |
| `af_heart_warm` | `kokoro` | 2.97s | 7.92s | 0.39 | 2.97s | -24.2 | 0.00% | **too slow for live** |

---

## 3. Detailed Line-by-Line Objective Metrics
The bake-off synthesized 8 standardized lines covering the entire interview lifecycle:
1. `01_greeting`: Warm introductory greeting
2. `02_planned_question`: Technical open-ended domain question
3. `03_cross_question`: Targeted follow-up / probe on technical trade-offs
4. `04_neutral_ack`: Single brief acknowledgement token ("Mm-hm.")
5. `05_encouragement`: Warm positive feedback
6. `06_mild_challenge`: Situational counter-question under stress
7. `07_closing`: Concluding wrap-up
8. `08_acronyms_numbers`: 40-word complex paragraph containing SLA, CRM, Rs. 4.5 lakh, percentages, and latencies.

| Voice | Line | Synth (s) | Dur (s) | RTF | 1st Chunk (s) | Peak dBFS | RMS dBFS | Clip % | Lead Sil (ms) | Trail Sil (ms) | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `en-IN-NeerjaNeural` | 01_greeting | 3.82 | 8.50 | 0.45 | 1.53 | -4.9 | -22.0 | 0.00% | 260 | 876 | too slow for live |
| `en-IN-NeerjaNeural` | 02_planned_question | 5.26 | 7.03 | 0.75 | 4.10 | -5.1 | -21.1 | 0.00% | 260 | 872 | too slow for live |
| `en-IN-NeerjaNeural` | 03_cross_question | 4.12 | 10.56 | 0.39 | 1.96 | -5.1 | -21.5 | 0.00% | 250 | 860 | too slow for live |
| `en-IN-NeerjaNeural` | 04_neutral_ack | 1.47 | 1.87 | 0.78 | 1.25 | -5.0 | -26.2 | 0.00% | 250 | 1072 | too slow for live |
| `en-IN-NeerjaNeural` | 05_encouragement | 4.47 | 7.92 | 0.56 | 2.18 | -3.6 | -22.1 | 0.00% | 250 | 870 | too slow for live |
| `en-IN-NeerjaNeural` | 06_mild_challenge | 4.46 | 9.46 | 0.47 | 3.17 | -4.8 | -21.1 | 0.00% | 250 | 936 | too slow for live |
| `en-IN-NeerjaNeural` | 07_closing | 3.79 | 8.04 | 0.47 | 2.57 | -4.7 | -21.6 | 0.00% | 250 | 850 | too slow for live |
| `en-IN-NeerjaNeural` | 08_acronyms_numbers | 6.83 | 17.95 | 0.38 | 2.67 | -5.2 | -20.7 | 0.00% | 250 | 852 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 01_greeting | 2.42 | 8.57 | 0.28 | 1.43 | -3.3 | -21.1 | 0.00% | 190 | 918 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 02_planned_question | 2.29 | 6.74 | 0.34 | 1.83 | -4.3 | -20.6 | 0.00% | 190 | 874 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 03_cross_question | 2.10 | 10.22 | 0.20 | 1.13 | -4.3 | -20.1 | 0.00% | 170 | 894 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 04_neutral_ack | 1.32 | 1.87 | 0.70 | 1.07 | -4.1 | -23.5 | 0.00% | 180 | 1052 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 05_encouragement | 3.09 | 7.75 | 0.40 | 1.61 | -4.0 | -21.1 | 0.00% | 190 | 952 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 06_mild_challenge | 2.90 | 8.74 | 0.33 | 2.37 | -3.4 | -20.2 | 0.00% | 180 | 886 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 07_closing | 3.12 | 7.92 | 0.39 | 1.96 | -3.2 | -21.1 | 0.00% | 240 | 860 | too slow for live |
| `en-IN-NeerjaExpressiveNeural` | 08_acronyms_numbers | 5.91 | 17.42 | 0.34 | 2.79 | -3.5 | -19.4 | 0.00% | 180 | 924 | too slow for live |
| `en-IN-PrabhatNeural` | 01_greeting | 3.48 | 9.12 | 0.38 | 1.80 | -2.3 | -17.6 | 0.00% | 190 | 880 | too slow for live |
| `en-IN-PrabhatNeural` | 02_planned_question | 2.85 | 7.03 | 0.41 | 2.29 | -2.5 | -17.1 | 0.00% | 180 | 922 | too slow for live |
| `en-IN-PrabhatNeural` | 03_cross_question | 1.84 | 11.02 | 0.17 | 1.06 | -2.3 | -16.5 | 0.00% | 150 | 966 | too slow for live |
| `en-IN-PrabhatNeural` | 04_neutral_ack | 1.29 | 1.87 | 0.69 | 0.90 | -4.2 | -21.1 | 0.00% | 160 | 1232 | live-ready |
| `en-IN-PrabhatNeural` | 05_encouragement | 3.13 | 7.80 | 0.40 | 1.43 | -2.5 | -17.8 | 0.00% | 160 | 820 | too slow for live |
| `en-IN-PrabhatNeural` | 06_mild_challenge | 2.01 | 10.15 | 0.20 | 1.47 | -2.0 | -16.4 | 0.00% | 160 | 822 | too slow for live |
| `en-IN-PrabhatNeural` | 07_closing | 2.10 | 8.90 | 0.23 | 1.38 | -2.3 | -17.0 | 0.00% | 190 | 874 | too slow for live |
| `en-IN-PrabhatNeural` | 08_acronyms_numbers | 3.50 | 19.66 | 0.18 | 1.86 | -2.0 | -16.0 | 0.00% | 150 | 856 | too slow for live |
| `hi-IN-SwaraNeural` | 01_greeting | 3.06 | 8.86 | 0.35 | 1.25 | -5.4 | -22.3 | 0.00% | 260 | 886 | too slow for live |
| `hi-IN-SwaraNeural` | 02_planned_question | 6.02 | 7.18 | 0.84 | 4.90 | -5.2 | -21.2 | 0.00% | 290 | 896 | too slow for live |
| `hi-IN-SwaraNeural` | 03_cross_question | 4.39 | 10.75 | 0.41 | 1.68 | -4.8 | -21.8 | 0.00% | 250 | 982 | too slow for live |
| `hi-IN-SwaraNeural` | 04_neutral_ack | 1.44 | 1.87 | 0.77 | 1.19 | -6.0 | -26.8 | 0.00% | 250 | 1072 | too slow for live |
| `hi-IN-SwaraNeural` | 05_encouragement | 3.41 | 8.14 | 0.42 | 1.79 | -5.0 | -22.4 | 0.00% | 250 | 886 | too slow for live |
| `hi-IN-SwaraNeural` | 06_mild_challenge | 3.10 | 9.58 | 0.32 | 2.14 | -4.5 | -21.3 | 0.00% | 260 | 1016 | too slow for live |
| `hi-IN-SwaraNeural` | 07_closing | 2.02 | 8.42 | 0.24 | 1.16 | -4.7 | -21.9 | 0.00% | 260 | 934 | too slow for live |
| `hi-IN-SwaraNeural` | 08_acronyms_numbers | 6.43 | 19.44 | 0.33 | 3.14 | -4.5 | -21.4 | 0.00% | 250 | 940 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 01_greeting | 2.72 | 8.93 | 0.30 | 1.52 | -3.4 | -21.1 | 0.00% | 200 | 958 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 02_planned_question | 3.09 | 7.01 | 0.44 | 2.54 | -4.0 | -20.6 | 0.00% | 190 | 888 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 03_cross_question | 3.46 | 10.66 | 0.33 | 1.59 | -4.3 | -20.1 | 0.00% | 180 | 936 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 04_neutral_ack | 1.28 | 1.87 | 0.69 | 1.04 | -4.1 | -23.3 | 0.00% | 190 | 1022 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 05_encouragement | 2.13 | 8.09 | 0.26 | 1.24 | -4.1 | -21.2 | 0.00% | 190 | 998 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 06_mild_challenge | 1.99 | 9.10 | 0.22 | 1.56 | -3.5 | -20.2 | 0.00% | 190 | 916 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 07_closing | 2.39 | 8.26 | 0.29 | 1.50 | -3.5 | -21.2 | 0.00% | 240 | 906 | too slow for live |
| `en-IN-NeerjaExpressiveNeural_warm` | 08_acronyms_numbers | 2.68 | 18.14 | 0.15 | 1.56 | -3.6 | -19.4 | 0.00% | 190 | 954 | too slow for live |
| `af_heart` | 01_greeting | 2.88 | 6.21 | 0.46 | 2.88 | -8.2 | -24.1 | 0.00% | 60 | 98 | too slow for live |
| `af_heart` | 02_planned_question | 2.48 | 5.70 | 0.43 | 2.48 | -7.9 | -24.4 | 0.00% | 40 | 176 | too slow for live |
| `af_heart` | 03_cross_question | 3.61 | 8.75 | 0.41 | 3.61 | -7.3 | -24.3 | 0.00% | 70 | 97 | too slow for live |
| `af_heart` | 04_neutral_ack | 0.64 | 1.15 | 0.56 | 0.64 | -10.4 | -23.7 | 0.00% | 100 | 272 | live-ready |
| `af_heart` | 05_encouragement | 2.80 | 6.25 | 0.45 | 2.80 | -7.6 | -24.4 | 0.00% | 70 | 101 | too slow for live |
| `af_heart` | 06_mild_challenge | 3.57 | 8.32 | 0.43 | 3.57 | -7.6 | -24.4 | 0.00% | 50 | 110 | too slow for live |
| `af_heart` | 07_closing | 3.64 | 6.32 | 0.58 | 3.64 | -7.2 | -24.3 | 0.00% | 110 | 105 | too slow for live |
| `af_heart` | 08_acronyms_numbers | 6.84 | 17.17 | 0.40 | 6.84 | -6.7 | -24.3 | 0.00% | 30 | 103 | too slow for live |
| `hf_alpha` | 01_greeting | 2.77 | 6.40 | 0.43 | 2.77 | -4.1 | -17.8 | 0.00% | 40 | 110 | too slow for live |
| `hf_alpha` | 02_planned_question | 2.68 | 6.23 | 0.43 | 2.68 | -1.1 | -17.9 | 0.00% | 30 | 169 | too slow for live |
| `hf_alpha` | 03_cross_question | 3.75 | 8.88 | 0.42 | 3.75 | -3.2 | -18.0 | 0.00% | 40 | 165 | too slow for live |
| `hf_alpha` | 04_neutral_ack | 0.72 | 1.22 | 0.60 | 0.72 | -5.8 | -16.1 | 0.00% | 80 | 86 | live-ready |
| `hf_alpha` | 05_encouragement | 2.85 | 6.38 | 0.45 | 2.85 | -2.5 | -17.8 | 0.00% | 30 | 89 | too slow for live |
| `hf_alpha` | 06_mild_challenge | 3.54 | 8.40 | 0.42 | 3.54 | -5.0 | -18.2 | 0.00% | 30 | 85 | too slow for live |
| `hf_alpha` | 07_closing | 2.79 | 6.55 | 0.43 | 2.79 | -4.9 | -17.8 | 0.00% | 50 | 89 | too slow for live |
| `hf_alpha` | 08_acronyms_numbers | 6.83 | 16.90 | 0.40 | 6.83 | -2.2 | -18.3 | 0.00% | 30 | 106 | too slow for live |
| `hf_beta` | 01_greeting | 2.61 | 5.82 | 0.45 | 2.61 | -3.2 | -19.1 | 0.00% | 40 | 104 | too slow for live |
| `hf_beta` | 02_planned_question | 2.64 | 5.82 | 0.45 | 2.64 | -4.0 | -19.2 | 0.00% | 40 | 144 | too slow for live |
| `hf_beta` | 03_cross_question | 3.53 | 8.51 | 0.41 | 3.53 | -4.1 | -19.5 | 0.00% | 30 | 152 | too slow for live |
| `hf_beta` | 04_neutral_ack | 0.72 | 1.11 | 0.65 | 0.72 | -1.7 | -16.2 | 0.00% | 40 | 79 | live-ready |
| `hf_beta` | 05_encouragement | 2.54 | 5.78 | 0.44 | 2.54 | -1.8 | -19.1 | 0.00% | 30 | 91 | too slow for live |
| `hf_beta` | 06_mild_challenge | 3.49 | 8.02 | 0.43 | 3.49 | -3.0 | -19.5 | 0.00% | 40 | 141 | too slow for live |
| `hf_beta` | 07_closing | 2.70 | 6.12 | 0.44 | 2.70 | -3.5 | -19.2 | 0.00% | 50 | 83 | too slow for live |
| `hf_beta` | 08_acronyms_numbers | 6.31 | 15.36 | 0.41 | 6.31 | -2.6 | -19.9 | 0.00% | 30 | 120 | too slow for live |
| `hm_omega` | 01_greeting | 2.95 | 6.68 | 0.44 | 2.95 | -4.2 | -18.8 | 0.00% | 50 | 137 | too slow for live |
| `hm_omega` | 02_planned_question | 2.71 | 6.27 | 0.43 | 2.71 | -3.0 | -18.8 | 0.00% | 40 | 162 | too slow for live |
| `hm_omega` | 03_cross_question | 3.96 | 9.30 | 0.42 | 3.96 | -2.2 | -19.1 | 0.00% | 40 | 171 | too slow for live |
| `hm_omega` | 04_neutral_ack | 0.72 | 1.17 | 0.61 | 0.72 | -3.5 | -15.7 | 0.00% | 30 | 93 | live-ready |
| `hm_omega` | 05_encouragement | 2.87 | 6.63 | 0.43 | 2.87 | -2.8 | -18.6 | 0.00% | 20 | 115 | too slow for live |
| `hm_omega` | 06_mild_challenge | 3.79 | 8.85 | 0.43 | 3.79 | -3.6 | -19.1 | 0.00% | 40 | 143 | too slow for live |
| `hm_omega` | 07_closing | 2.82 | 6.59 | 0.43 | 2.82 | -3.9 | -18.7 | 0.00% | 50 | 102 | too slow for live |
| `hm_omega` | 08_acronyms_numbers | 7.03 | 17.52 | 0.40 | 7.03 | -4.0 | -19.6 | 0.00% | 30 | 105 | too slow for live |
| `hm_psi` | 01_greeting | 2.94 | 6.46 | 0.45 | 2.94 | -6.0 | -20.4 | 0.00% | 50 | 104 | too slow for live |
| `hm_psi` | 02_planned_question | 2.72 | 6.29 | 0.43 | 2.72 | -3.9 | -20.4 | 0.00% | 40 | 113 | too slow for live |
| `hm_psi` | 03_cross_question | 3.81 | 9.30 | 0.41 | 3.81 | -3.8 | -20.7 | 0.00% | 30 | 111 | too slow for live |
| `hm_psi` | 04_neutral_ack | 0.68 | 1.11 | 0.62 | 0.68 | -5.9 | -17.4 | 0.00% | 80 | 89 | live-ready |
| `hm_psi` | 05_encouragement | 2.84 | 6.55 | 0.43 | 2.84 | -4.2 | -20.3 | 0.00% | 30 | 109 | too slow for live |
| `hm_psi` | 06_mild_challenge | 3.75 | 8.92 | 0.42 | 3.75 | -6.1 | -20.8 | 0.00% | 20 | 107 | too slow for live |
| `hm_psi` | 07_closing | 2.81 | 6.53 | 0.43 | 2.81 | -5.7 | -20.4 | 0.00% | 50 | 88 | too slow for live |
| `hm_psi` | 08_acronyms_numbers | 7.14 | 17.66 | 0.40 | 7.14 | -4.1 | -21.3 | 0.00% | 30 | 104 | too slow for live |
| `bf_emma` | 01_greeting | 2.54 | 5.74 | 0.44 | 2.54 | -7.0 | -22.5 | 0.00% | 50 | 79 | too slow for live |
| `bf_emma` | 02_planned_question | 2.48 | 5.63 | 0.44 | 2.48 | -6.5 | -22.8 | 0.00% | 30 | 92 | too slow for live |
| `bf_emma` | 03_cross_question | 3.50 | 8.15 | 0.43 | 3.50 | -6.4 | -22.9 | 0.00% | 40 | 79 | too slow for live |
| `bf_emma` | 04_neutral_ack | 0.71 | 1.32 | 0.54 | 0.71 | -5.7 | -21.8 | 0.00% | 70 | 283 | live-ready |
| `bf_emma` | 05_encouragement | 2.52 | 5.65 | 0.45 | 2.52 | -5.6 | -22.6 | 0.00% | 40 | 93 | too slow for live |
| `bf_emma` | 06_mild_challenge | 3.31 | 7.47 | 0.44 | 3.31 | -6.7 | -23.1 | 0.00% | 30 | 87 | too slow for live |
| `bf_emma` | 07_closing | 2.61 | 5.65 | 0.46 | 2.61 | -7.4 | -22.8 | 0.00% | 70 | 73 | too slow for live |
| `bf_emma` | 08_acronyms_numbers | 6.56 | 15.68 | 0.42 | 6.56 | -5.5 | -23.3 | 0.00% | 30 | 80 | too slow for live |
| `bm_george` | 01_greeting | 2.86 | 6.74 | 0.42 | 2.86 | -8.0 | -22.6 | 0.00% | 40 | 111 | too slow for live |
| `bm_george` | 02_planned_question | 2.76 | 6.59 | 0.42 | 2.76 | -7.6 | -22.6 | 0.00% | 50 | 112 | too slow for live |
| `bm_george` | 03_cross_question | 3.79 | 9.28 | 0.41 | 3.79 | -8.5 | -23.0 | 0.00% | 40 | 120 | too slow for live |
| `bm_george` | 04_neutral_ack | 0.72 | 1.28 | 0.56 | 0.72 | -8.3 | -21.8 | 0.00% | 40 | 110 | live-ready |
| `bm_george` | 05_encouragement | 2.75 | 6.59 | 0.42 | 2.75 | -9.1 | -22.7 | 0.00% | 40 | 92 | too slow for live |
| `bm_george` | 06_mild_challenge | 3.83 | 9.15 | 0.42 | 3.83 | -6.3 | -22.8 | 0.00% | 30 | 102 | too slow for live |
| `bm_george` | 07_closing | 2.85 | 6.66 | 0.43 | 2.85 | -6.3 | -22.6 | 0.00% | 50 | 86 | too slow for live |
| `bm_george` | 08_acronyms_numbers | 7.06 | 17.66 | 0.40 | 7.06 | -8.6 | -23.0 | 0.00% | 40 | 104 | too slow for live |
| `hf_alpha_warm` | 01_greeting | 2.88 | 6.70 | 0.43 | 2.88 | -3.7 | -17.8 | 0.00% | 40 | 119 | too slow for live |
| `hf_alpha_warm` | 02_planned_question | 2.93 | 6.49 | 0.45 | 2.93 | -0.6 | -17.8 | 0.00% | 30 | 105 | too slow for live |
| `hf_alpha_warm` | 03_cross_question | 3.97 | 9.43 | 0.42 | 3.97 | -2.6 | -17.9 | 0.00% | 40 | 179 | too slow for live |
| `hf_alpha_warm` | 04_neutral_ack | 0.75 | 1.28 | 0.59 | 0.75 | -6.5 | -16.2 | 0.00% | 50 | 80 | live-ready |
| `hf_alpha_warm` | 05_encouragement | 2.91 | 6.61 | 0.44 | 2.91 | -2.6 | -17.8 | 0.00% | 30 | 93 | too slow for live |
| `hf_alpha_warm` | 06_mild_challenge | 3.88 | 9.11 | 0.43 | 3.88 | -4.9 | -18.2 | 0.00% | 20 | 89 | too slow for live |
| `hf_alpha_warm` | 07_closing | 3.00 | 6.76 | 0.44 | 3.00 | -4.7 | -17.8 | 0.00% | 90 | 103 | too slow for live |
| `hf_alpha_warm` | 08_acronyms_numbers | 6.92 | 17.73 | 0.39 | 6.92 | -1.9 | -18.2 | 0.00% | 20 | 108 | too slow for live |
| `af_heart_warm` | 01_greeting | 2.41 | 6.53 | 0.37 | 2.41 | -8.4 | -24.1 | 0.00% | 70 | 138 | too slow for live |
| `af_heart_warm` | 02_planned_question | 2.27 | 6.06 | 0.38 | 2.27 | -7.8 | -24.3 | 0.00% | 30 | 99 | too slow for live |
| `af_heart_warm` | 03_cross_question | 3.55 | 9.43 | 0.38 | 3.55 | -7.9 | -24.2 | 0.00% | 70 | 119 | too slow for live |
| `af_heart_warm` | 04_neutral_ack | 0.58 | 1.22 | 0.47 | 0.58 | -11.3 | -23.8 | 0.00% | 100 | 286 | live-ready |
| `af_heart_warm` | 05_encouragement | 2.46 | 6.57 | 0.38 | 2.46 | -8.9 | -24.5 | 0.00% | 70 | 91 | too slow for live |
| `af_heart_warm` | 06_mild_challenge | 3.39 | 8.79 | 0.39 | 3.39 | -8.4 | -24.3 | 0.00% | 50 | 129 | too slow for live |
| `af_heart_warm` | 07_closing | 2.39 | 6.59 | 0.36 | 2.39 | -7.8 | -24.2 | 0.00% | 130 | 112 | too slow for live |
| `af_heart_warm` | 08_acronyms_numbers | 6.70 | 18.20 | 0.37 | 6.70 | -6.7 | -24.3 | 0.00% | 50 | 97 | too slow for live |

---

## 4. How to Listen & Blind Evaluation Protocol

### Listening Environment Requirements
1. **Equipment**: Use quality over-ear headphones or in-ear monitors. Avoid laptop speakers or open phone speakers.
2. **Volume Calibration**: Set your system volume once using line `01_greeting` of `af_heart` to a comfortable conversational loudness (~65 dBA). Do **not** adjust volume between different samples.
3. **Double-Blind Evaluation**:
   - To eliminate brand/engine bias, evaluate the samples using `data/voice_bakeoff/shuffled_order.csv`.
   - The sample IDs (`SAMPLE_001` through `SAMPLE_112`) map to randomized files without revealing the voice name upfront.

### Scoring Rubric (1 to 5 scale)
- **Naturalness (1-5)**: 1 = highly robotic/choppy, 3 = intelligible but artificial cadence, 5 = indistinguishable from human speaker.
- **Indian Accent Fit (1-5)**: 1 = foreign/unnatural prosody for an Indian workplace, 3 = neutral global, 5 = authentic, professional Indian English / Hinglish cadence.
- **Emotional Expressiveness (1-5)**: 1 = flat monotone, 3 = appropriate baseline inflection, 5 = warm, engaging, and genuinely conversational.
- **Clarity & Pronunciation (1-5)**: 1 = garbled acronyms/numbers, 3 = understandable with effort, 5 = crisp articulation of "SLA", "CRM", "Rs. 4.5 lakh", and decimal numbers.

### Human Listening Sheet
- Blank evaluations sheet: `data/voice_bakeoff/listening_sheet.csv`
- Blind randomized listening order: `data/voice_bakeoff/shuffled_order.csv`
- Status: **NEEDS HUMAN** (listening and grading).
