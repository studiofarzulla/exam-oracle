"""
VLM Parser: Structured extraction using Qwen2.5-VL.
Connects to local VLM via OpenAI-compatible API (LM Studio).
"""

import base64
import json
import re
from pathlib import Path
from typing import Optional
from openai import OpenAI
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .schemas import (
    LectureSlide, ExamQuestion, DocumentType,
    SlideContent, Formula, Definition, VisualElements,
    QuestionType, DifficultyProxy
)

console = Console()


# ============================================================================
# SYSTEM PROMPTS
# ============================================================================

LECTURE_SLIDE_PROMPT = """You are a precise data extraction assistant analyzing finance lecture slides.

Extract structured information from this slide and output ONLY valid JSON matching this schema:
{
  "slide_id": "string (e.g., 'Lecture_4_Slide_12')",
  "lecture_number": int,
  "slide_number": int,
  "topic": "main topic of this slide",
  "content": {
    "title": "slide title or null",
    "formulas": [
      {"latex": "LaTeX formula string", "name": "formula name if known", "variables": ["var1", "var2"]}
    ],
    "definitions": [
      {"term": "term being defined", "definition": "the definition"}
    ],
    "key_concepts": ["concept1", "concept2"],
    "bullet_points": ["point1", "point2"],
    "visual_elements": {
      "has_graph": boolean,
      "has_table": boolean,
      "has_diagram": boolean,
      "graph_description": "what the graph shows" or null,
      "table_description": "what the table contains" or null,
      "diagram_description": "what the diagram illustrates" or null
    }
  },
  "emphasis_score": int 1-10 (based on font size, colors, boxes, highlighting),
  "raw_text": "all visible text on slide"
}

IMPORTANT:
- For formulas, use proper LaTeX notation (e.g., "E(R_i) = R_f + \\beta_i(E(R_m) - R_f)")
- Identify finance-specific terms: CAPM, beta, alpha, Sharpe ratio, duration, convexity, etc.
- Score emphasis higher for: bold text, colored boxes, "Important" labels, starred items
- Output ONLY the JSON, no markdown formatting or explanations."""


EXAM_QUESTION_PROMPT = """You are a precise data extraction assistant analyzing finance exam papers.

Extract structured information about each question visible on this page. Output ONLY valid JSON as a list:
[
  {
    "question_number": int,
    "question_text": "the full question text",
    "question_type": "calculation" | "explanation" | "derivation" | "multi-part" | "true-false" | "definition",
    "marks": int or null if not specified,
    "topic_tags": ["CAPM", "beta", etc.],
    "requires_formula": boolean,
    "formulas_needed": ["CAPM Equation", "Sharpe Ratio", etc.],
    "subtopics": ["specific subtopic1", "specific subtopic2"],
    "difficulty_proxy": "single-step" | "multi-step" | "synthesis",
    "has_parts": boolean,
    "part_count": int or null
  }
]

IMPORTANT:
- Identify the question type based on keywords: "calculate", "explain", "derive", "discuss"
- Tag topics based on finance concepts: Portfolio Theory, CAPM, APT, EMH, Fixed Income, Duration, Options, etc.
- Multi-step: requires sequential calculations. Synthesis: requires combining multiple concepts.
- If no questions visible (e.g., cover page), return empty list: []
- Output ONLY the JSON, no markdown formatting or explanations."""


# ============================================================================
# VLM CLIENT
# ============================================================================

class VLMParser:
    """Parser that uses Qwen2.5-VL for structured extraction."""

    def __init__(
        self,
        base_url: str = "http://localhost:1234/v1",
        model_name: str = "qwen2.5-vl-7b-instruct",
        api_key: str = "lm-studio"
    ):
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model_name = model_name

    def _encode_image(self, image_path: Path) -> str:
        """Encode image to base64."""
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    def _extract_json(self, response_text: str) -> Optional[dict | list]:
        """Extract JSON from response, handling markdown code blocks."""
        # Strip markdown code blocks if present
        text = response_text.strip()
        text = re.sub(r'^```json\s*', '', text)
        text = re.sub(r'^```\s*', '', text)
        text = re.sub(r'\s*```$', '', text)

        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            console.print(f"[yellow]JSON parse warning: {e}[/yellow]")
            # Try to find JSON in the response
            json_match = re.search(r'[\[{].*[\]}]', text, re.DOTALL)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except:
                    pass
            return None

    def parse_lecture_slide(
        self,
        image_path: Path,
        lecture_number: int,
        slide_number: int
    ) -> Optional[LectureSlide]:
        """Parse a single lecture slide image."""
        encoded = self._encode_image(image_path)

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": LECTURE_SLIDE_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"Analyze this slide from Lecture {lecture_number}, Slide {slide_number}."
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{encoded}"}
                            }
                        ]
                    }
                ],
                temperature=0.1,
                max_tokens=2000
            )

            content = response.choices[0].message.content
            data = self._extract_json(content)

            if data:
                # Ensure required fields
                data["slide_id"] = f"Lecture_{lecture_number}_Slide_{slide_number}"
                data["lecture_number"] = lecture_number
                data["slide_number"] = slide_number
                return LectureSlide.model_validate(data)

        except Exception as e:
            console.print(f"[red]VLM error on {image_path.name}: {e}[/red]")

        return None

    def parse_exam_page(
        self,
        image_path: Path,
        exam_id: str
    ) -> list[ExamQuestion]:
        """Parse exam questions from a page image."""
        encoded = self._encode_image(image_path)

        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": EXAM_QUESTION_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": f"Extract all exam questions from this page. Exam ID: {exam_id}"
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{encoded}"}
                            }
                        ]
                    }
                ],
                temperature=0.1,
                max_tokens=3000
            )

            content = response.choices[0].message.content
            data = self._extract_json(content)

            if data and isinstance(data, list):
                questions = []
                for q in data:
                    q["exam_id"] = exam_id
                    # Convert string enums to proper types
                    if isinstance(q.get("question_type"), str):
                        try:
                            q["question_type"] = QuestionType(q["question_type"])
                        except ValueError:
                            q["question_type"] = QuestionType.MULTI_PART
                    if isinstance(q.get("difficulty_proxy"), str):
                        try:
                            q["difficulty_proxy"] = DifficultyProxy(q["difficulty_proxy"])
                        except ValueError:
                            q["difficulty_proxy"] = DifficultyProxy.SINGLE_STEP
                    try:
                        questions.append(ExamQuestion.model_validate(q))
                    except Exception as e:
                        console.print(f"[yellow]Question parse warning: {e}[/yellow]")
                return questions

        except Exception as e:
            console.print(f"[red]VLM error on {image_path.name}: {e}[/red]")

        return []


def process_lecture_images(
    parser: VLMParser,
    images_dir: Path,
    output_dir: Path
) -> list[LectureSlide]:
    """Process all lecture slide images."""
    lecture_dir = images_dir / "lecture"
    if not lecture_dir.exists():
        console.print("[yellow]No lecture images found[/yellow]")
        return []

    all_slides = []
    image_files = sorted(lecture_dir.glob("*.png"))

    console.print(f"[cyan]Processing {len(image_files)} lecture slides...[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Parsing slides...", total=len(image_files))

        for img_path in image_files:
            # Extract lecture and slide number from filename
            match = re.search(r'Lecture[_\s]*(\d+).*page[_\s]*(\d+)', img_path.stem, re.IGNORECASE)
            if match:
                lecture_num = int(match.group(1))
                slide_num = int(match.group(2))
            else:
                # Fallback parsing
                lecture_num = 1
                slide_num = int(re.search(r'(\d+)', img_path.stem).group(1)) if re.search(r'(\d+)', img_path.stem) else 0

            slide = parser.parse_lecture_slide(img_path, lecture_num, slide_num)
            if slide:
                all_slides.append(slide)
                progress.console.print(f"  [green]✓[/green] {img_path.name}")

            progress.advance(task)

    # Save to JSON
    output_file = output_dir / "lectures_parsed.json"
    with open(output_file, "w") as f:
        json.dump([s.model_dump() for s in all_slides], f, indent=2)

    console.print(f"[green]Saved {len(all_slides)} slides to {output_file}[/green]")
    return all_slides


def process_exam_images(
    parser: VLMParser,
    images_dir: Path,
    output_dir: Path
) -> list[ExamQuestion]:
    """Process all exam page images."""
    exam_dir = images_dir / "exam"
    if not exam_dir.exists():
        console.print("[yellow]No exam images found[/yellow]")
        return []

    all_questions = []
    image_files = sorted(exam_dir.glob("*.png"))

    console.print(f"[cyan]Processing {len(image_files)} exam pages...[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Parsing exams...", total=len(image_files))

        for img_path in image_files:
            # Build exam ID from filename
            exam_id = img_path.stem.split("_page_")[0]

            questions = parser.parse_exam_page(img_path, exam_id)
            all_questions.extend(questions)

            if questions:
                progress.console.print(f"  [green]✓[/green] {img_path.name}: {len(questions)} questions")
            else:
                progress.console.print(f"  [dim]○[/dim] {img_path.name}: no questions (cover/instructions?)")

            progress.advance(task)

    # Save to JSON
    output_file = output_dir / "exams_parsed.json"
    with open(output_file, "w") as f:
        json.dump([q.model_dump() for q in all_questions], f, indent=2, default=str)

    console.print(f"[green]Saved {len(all_questions)} questions to {output_file}[/green]")
    return all_questions


if __name__ == "__main__":
    # Quick test
    parser = VLMParser()
    project_root = Path(__file__).parent.parent
    images_dir = project_root / "data" / "images"
    parsed_dir = project_root / "data" / "parsed"
    parsed_dir.mkdir(exist_ok=True)

    # Test on first lecture image if exists
    lecture_dir = images_dir / "lecture"
    if lecture_dir.exists():
        test_images = list(lecture_dir.glob("*.png"))[:1]
        if test_images:
            console.print(f"Testing on {test_images[0].name}...")
            result = parser.parse_lecture_slide(test_images[0], 1, 0)
            if result:
                console.print(json.dumps(result.model_dump(), indent=2))
