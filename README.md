# Exam Oracle

**Reverse-engineer your professor's brain using VLMs and statistical analysis.**

Turn course materials (lecture slides, past exams, tutorials) into structured data, then statistically analyze what topics appear most frequently, which concepts co-occur, and what question types to expect. Generate high-yield study materials automatically.

## The Philosophy

Most students highlight textbooks and hope for osmosis. Exam Oracle treats exam preparation as a data science problem:

1. **Extract** structured information from PDFs using Vision Language Models
2. **Analyze** topic frequency, co-occurrence patterns, and mark allocation
3. **Generate** predicted questions and high-yield concept cards

## Features

- **VLM-powered parsing**: Extracts formulas, definitions, key concepts, and visual elements from lecture slides
- **Exam question classification**: Identifies question types (calculation, explanation, derivation, multi-part)
- **Statistical analysis**: Topic frequency, co-occurrence matrices, lecture→exam coverage mapping
- **LLM generation**: High-yield cards, predicted questions, bottleneck concept identification
- **Local execution**: Runs entirely on your hardware via LM Studio or any OpenAI-compatible API

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        EXAM ORACLE PIPELINE                         │
├─────────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐  │
│  │   INGESTION  │───▶│  VLM PARSER  │───▶│  STRUCTURED STORE    │  │
│  │  (PDF→PNG)   │    │ (Qwen/LLaVA) │    │  (JSON per doc)      │  │
│  └──────────────┘    └──────────────┘    └──────────────────────┘  │
│                                                   │                 │
│                                                   ▼                 │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    STATISTICAL ENGINE                         │  │
│  │  • Topic frequency across exams                               │  │
│  │  • Concept co-occurrence matrix                               │  │
│  │  • Lecture→Exam mapping                                       │  │
│  │  • Question type classification                               │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                   │                 │
│                                                   ▼                 │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │                    GENERATION LAYER (LLM)                     │  │
│  │  • High-yield concept cards                                   │  │
│  │  • Predicted exam questions                                   │  │
│  │  • Bottleneck concepts                                        │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                   │                 │
│                                                   ▼                 │
│                         📝 MARKDOWN OUTPUT                          │
└─────────────────────────────────────────────────────────────────────┘
```

## Installation

```bash
git clone https://github.com/studiofarzulla/exam-oracle.git
cd exam-oracle
pip install -r requirements.txt
```

**Dependencies:**
- `poppler-utils` (for PDF conversion): `sudo apt install poppler-utils`
- A local VLM server (LM Studio, vLLM, or llama.cpp with vision model)

## Usage

### 1. Prepare your materials

Put your course PDFs in `data/raw/`:
```
data/raw/
├── Lecture 1 - Introduction.pdf
├── Lecture 2 - Core Concepts.pdf
├── Midterm 2023.pdf
├── Final 2023.pdf
└── ...
```

### 2. Run the pipeline

```bash
# Convert PDFs to images
python run.py ingest

# Parse with VLM (requires running VLM server)
python run.py parse --vlm-url "http://localhost:1234/v1" --vlm-model "qwen2.5-vl-7b-instruct"

# Run statistical analysis
python run.py stats

# Generate study materials (requires running LLM server)
python run.py generate --llm-url "http://localhost:1234/v1" --llm-model "llama-3.3-70b-instruct"

# Or run everything at once
python run.py all
```

### 3. Review outputs

```
data/output/
├── high_yield.md         # Top concepts by exam frequency
├── predicted_questions.md # Generated practice questions
├── bottlenecks.md        # Concepts that cause cascading errors
├── topic_summary.md      # Per-topic breakdown
└── stats_report.json     # Raw statistical data
```

## Recommended Models

| Task | Model | VRAM |
|------|-------|------|
| VLM (parsing) | Qwen2.5-VL-7B-Instruct | ~16GB |
| VLM (better) | Qwen2.5-VL-72B (Q4) | ~42GB |
| LLM (generation) | Llama-3.3-70B-Instruct (Q4) | ~42GB |
| LLM (faster) | Llama-3.1-8B-Instruct | ~8GB |

## Customization

### Subject-specific schemas

Edit `src/schemas.py` to add domain-specific extraction:

- **Finance**: Formula extraction with LaTeX, definition parsing
- **Law**: Case citation extraction, legal principle identification
- **CS**: Code snippet extraction, algorithm classification
- **Medicine**: Diagnostic criteria, drug interaction warnings

### VLM prompts

Edit `src/vlm_parser.py` to customize extraction prompts for your subject matter.

## Limitations

- **OCR quality**: Handwritten notes or low-quality scans may not parse well
- **VLM hallucination**: Always spot-check extracted formulas against source
- **Professor variance**: New professors = new patterns. Historical data may not apply.
- **The Black Swan**: Just because a topic hasn't appeared in 5 years doesn't mean it won't

## License

MIT License - do whatever you want with it.

## Author

Built by [Farzulla](https://farzulla.com) while procrastinating on a finance exam he didn't need to study for.

## See Also

- [ASRI: Aggregated Systemic Risk Index](https://github.com/studiofarzulla/asri) - Real-time crypto systemic risk API
- [GJR-GARCH-X](https://github.com/studiofarzulla/gjr-garch-x) - Event study methodology for crypto markets
