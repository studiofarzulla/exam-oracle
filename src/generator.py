"""
Generator: LLM-powered output generation for study materials.
Creates high-yield cards, predicted questions, and topic summaries.
"""

import json
from pathlib import Path
from datetime import datetime
from openai import OpenAI
from rich.console import Console

from .schemas import StatsReport, LectureSlide, ExamQuestion

console = Console()


class StudyMaterialGenerator:
    """Generate study materials using local LLM."""

    def __init__(
        self,
        base_url: str = "http://localhost:1234/v1",
        model_name: str = "deepseek-r1-distill-llama-70b",
        api_key: str = "lm-studio"
    ):
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model_name = model_name

    def _generate(self, system: str, user: str, max_tokens: int = 4000) -> str:
        """Generate text from the LLM."""
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user}
                ],
                temperature=0.7,
                max_tokens=max_tokens
            )
            return response.choices[0].message.content
        except Exception as e:
            console.print(f"[red]LLM error: {e}[/red]")
            return ""

    def generate_high_yield_cards(
        self,
        report: StatsReport,
        slides: list[LectureSlide],
        questions: list[ExamQuestion]
    ) -> str:
        """Generate high-yield concept cards in markdown."""
        # Gather context for top topics
        topic_context = {}
        for topic in report.high_yield_topics[:10]:
            freq = next((f for f in report.topic_frequencies if f.topic == topic), None)
            if freq:
                topic_context[topic] = {
                    "exam_appearances": freq.exam_appearances,
                    "marks": freq.total_marks,
                    "question_types": freq.question_types,
                    "co_occurring": freq.co_occurring_topics
                }

        # Find relevant formulas
        formulas = []
        for slide in slides:
            for f in slide.content.formulas:
                if f.name:
                    formulas.append({"name": f.name, "latex": f.latex})

        system = """You are creating study materials for a finance exam.
Generate concise, high-yield concept cards in markdown format.

For each concept card, include:
1. **The Core Idea** - One sentence explanation
2. **The Formula** (if applicable) - In LaTeX format
3. **Intuition** - Why this matters / what it really means
4. **Common Mistakes** - What students get wrong
5. **Exam Tip** - How it typically appears in questions

Keep each card focused and scannable. Use bullet points liberally."""

        user = f"""Create high-yield study cards for these top 10 exam topics:

Topics (ranked by exam frequency):
{json.dumps(topic_context, indent=2)}

Available formulas from lectures:
{json.dumps(formulas[:20], indent=2)}

Generate a markdown document with one card per topic. Start with a brief intro, then the cards."""

        return self._generate(system, user, max_tokens=6000)

    def generate_predicted_questions(
        self,
        report: StatsReport,
        questions: list[ExamQuestion]
    ) -> str:
        """Generate predicted exam questions based on patterns."""
        # Analyze question patterns
        patterns = {}
        for q in questions:
            for tag in q.topic_tags:
                if tag not in patterns:
                    patterns[tag] = {"types": [], "marks": [], "examples": []}
                patterns[tag]["types"].append(q.question_type.value)
                if q.marks:
                    patterns[tag]["marks"].append(q.marks)
                if len(patterns[tag]["examples"]) < 2:
                    patterns[tag]["examples"].append(q.question_text[:200])

        system = """You are an expert finance examiner who has analyzed years of past papers.
Generate realistic exam questions that follow the patterns you've observed.

For each question:
1. State the topic and expected marks
2. Write the question exactly as it would appear on an exam
3. Provide a brief outline of the expected answer structure

Focus on the HIGH YIELD topics - the ones that appear most frequently."""

        user = f"""Based on this analysis of past exam patterns, generate 8-10 predicted questions:

Question patterns by topic:
{json.dumps(patterns, indent=2)}

High-yield topics to focus on:
{report.high_yield_topics[:8]}

Question type distribution:
{report.question_type_distribution}

Generate questions that match these patterns. Include a mix of calculation and explanation questions."""

        return self._generate(system, user, max_tokens=5000)

    def generate_bottleneck_concepts(
        self,
        report: StatsReport,
        slides: list[LectureSlide]
    ) -> str:
        """Identify bottleneck concepts that cascade into errors."""
        # Find concepts that co-occur frequently and carry high marks
        bottleneck_candidates = []
        for freq in report.topic_frequencies:
            if freq.exam_appearances >= 2 and freq.total_marks >= 10:
                if freq.co_occurring_topics:
                    bottleneck_candidates.append({
                        "topic": freq.topic,
                        "marks_at_stake": freq.total_marks,
                        "dependencies": freq.co_occurring_topics
                    })

        system = """You are a learning scientist analyzing a finance course.
Identify 'bottleneck concepts' - ideas that, if misunderstood, cause cascading errors across multiple topics.

For each bottleneck:
1. **The Concept** - What it is
2. **Why It's a Bottleneck** - What else breaks if you get this wrong
3. **The Fix** - How to solidify understanding
4. **Self-Test** - A quick question to check your understanding"""

        user = f"""Analyze these high-stakes concepts and identify which are bottlenecks:

{json.dumps(bottleneck_candidates, indent=2)}

High-yield topics for context:
{report.high_yield_topics[:10]}

Key formulas:
{list(report.formula_frequency.keys())[:10]}

Generate a markdown document identifying the critical bottleneck concepts."""

        return self._generate(system, user, max_tokens=4000)

    def generate_topic_summary(
        self,
        report: StatsReport,
        slides: list[LectureSlide],
        questions: list[ExamQuestion]
    ) -> str:
        """Generate per-topic breakdown."""
        # Group slides and questions by topic
        topic_data = {}
        for topic in report.high_yield_topics[:12]:
            topic_data[topic] = {
                "lectures": [],
                "question_types": [],
                "marks": []
            }

            # Find relevant slides
            for slide in slides:
                if topic.lower() in slide.topic.lower():
                    topic_data[topic]["lectures"].append(f"Lecture {slide.lecture_number}")

            # Find relevant questions
            for q in questions:
                if any(topic.lower() in t.lower() for t in q.topic_tags):
                    topic_data[topic]["question_types"].append(q.question_type.value)
                    if q.marks:
                        topic_data[topic]["marks"].append(q.marks)

            # Dedupe lectures
            topic_data[topic]["lectures"] = list(set(topic_data[topic]["lectures"]))

        system = """Create a concise topic summary table for exam revision.
For each topic, show:
- Which lectures cover it
- How it's typically tested (question types)
- Typical mark allocation
- Priority level (High/Medium/Low based on frequency)

Use markdown tables where appropriate. Keep it scannable."""

        user = f"""Generate a topic summary for these exam topics:

{json.dumps(topic_data, indent=2)}

Include a quick "study order" recommendation at the end - which topics to tackle first."""

        return self._generate(system, user, max_tokens=3000)


def generate_all_materials(
    parsed_dir: Path,
    output_dir: Path,
    llm_base_url: str = "http://localhost:1234/v1",
    llm_model: str = "deepseek-r1-distill-llama-70b"
):
    """Generate all study materials."""
    # Load data - stats_report is in output_dir (from stats stage)
    stats_file = output_dir / "stats_report.json"
    if not stats_file.exists():
        stats_file = parsed_dir / "stats_report.json"  # fallback
    with open(stats_file) as f:
        report = StatsReport.model_validate(json.load(f))

    slides = []
    if (parsed_dir / "lectures_parsed.json").exists():
        with open(parsed_dir / "lectures_parsed.json") as f:
            slides = [LectureSlide.model_validate(d) for d in json.load(f)]

    questions = []
    if (parsed_dir / "exams_parsed.json").exists():
        with open(parsed_dir / "exams_parsed.json") as f:
            questions = [ExamQuestion.model_validate(d) for d in json.load(f)]

    generator = StudyMaterialGenerator(llm_base_url, llm_model)
    output_dir.mkdir(exist_ok=True)

    console.print("[cyan]Generating high-yield cards...[/cyan]")
    high_yield = generator.generate_high_yield_cards(report, slides, questions)
    with open(output_dir / "high_yield.md", "w") as f:
        f.write(f"# High-Yield Concept Cards\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*\n\n")
        f.write(high_yield)
    console.print("[green]✓ high_yield.md[/green]")

    console.print("[cyan]Generating predicted questions...[/cyan]")
    predicted = generator.generate_predicted_questions(report, questions)
    with open(output_dir / "predicted_questions.md", "w") as f:
        f.write(f"# Predicted Exam Questions\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*\n\n")
        f.write(predicted)
    console.print("[green]✓ predicted_questions.md[/green]")

    console.print("[cyan]Generating bottleneck analysis...[/cyan]")
    bottlenecks = generator.generate_bottleneck_concepts(report, slides)
    with open(output_dir / "bottlenecks.md", "w") as f:
        f.write(f"# Bottleneck Concepts\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*\n\n")
        f.write(bottlenecks)
    console.print("[green]✓ bottlenecks.md[/green]")

    console.print("[cyan]Generating topic summary...[/cyan]")
    summary = generator.generate_topic_summary(report, slides, questions)
    with open(output_dir / "topic_summary.md", "w") as f:
        f.write(f"# Topic Summary\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}*\n\n")
        f.write(summary)
    console.print("[green]✓ topic_summary.md[/green]")

    console.print(f"\n[bold green]All materials generated in {output_dir}[/bold green]")


if __name__ == "__main__":
    project_root = Path(__file__).parent.parent
    parsed_dir = project_root / "data" / "parsed"
    output_dir = project_root / "data" / "output"

    generate_all_materials(parsed_dir, output_dir)
