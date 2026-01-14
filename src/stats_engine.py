"""
Statistical Analysis Engine: Topic frequency, co-occurrence, and yield analysis.
"""

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.table import Table

from .schemas import (
    LectureSlide, ExamQuestion, TopicFrequency, StatsReport
)

console = Console()


class StatsEngine:
    """Analyze parsed course materials for patterns and high-yield topics."""

    def __init__(self):
        self.slides: list[LectureSlide] = []
        self.questions: list[ExamQuestion] = []

    def load_parsed_data(self, parsed_dir: Path):
        """Load parsed JSON files."""
        lectures_file = parsed_dir / "lectures_parsed.json"
        exams_file = parsed_dir / "exams_parsed.json"

        if lectures_file.exists():
            with open(lectures_file) as f:
                data = json.load(f)
                self.slides = [LectureSlide.model_validate(d) for d in data]
            console.print(f"[cyan]Loaded {len(self.slides)} lecture slides[/cyan]")

        if exams_file.exists():
            with open(exams_file) as f:
                data = json.load(f)
                self.questions = [ExamQuestion.model_validate(d) for d in data]
            console.print(f"[cyan]Loaded {len(self.questions)} exam questions[/cyan]")

    def compute_topic_frequencies(self) -> dict[str, TopicFrequency]:
        """Compute frequency statistics for each topic."""
        topics: dict[str, TopicFrequency] = {}

        # Count lecture mentions
        for slide in self.slides:
            topic = slide.topic.lower().strip()
            if topic not in topics:
                topics[topic] = TopicFrequency(topic=topic)
            topics[topic].lecture_mentions += 1

            # Also count key concepts
            for concept in slide.content.key_concepts:
                c = concept.lower().strip()
                if c not in topics:
                    topics[c] = TopicFrequency(topic=c)
                topics[c].lecture_mentions += 1

        # Count exam appearances
        for question in self.questions:
            for tag in question.topic_tags:
                t = tag.lower().strip()
                if t not in topics:
                    topics[t] = TopicFrequency(topic=t)
                topics[t].exam_appearances += 1
                topics[t].total_marks += question.marks or 0

                # Track question types
                qt = question.question_type.value
                if qt not in topics[t].question_types:
                    topics[t].question_types[qt] = 0
                topics[t].question_types[qt] += 1

        return topics

    def compute_co_occurrence(self) -> dict[str, list[str]]:
        """Find which topics appear together in exam questions."""
        co_occurrence: dict[str, Counter] = defaultdict(Counter)

        for question in self.questions:
            tags = [t.lower().strip() for t in question.topic_tags]
            for i, tag1 in enumerate(tags):
                for tag2 in tags[i+1:]:
                    co_occurrence[tag1][tag2] += 1
                    co_occurrence[tag2][tag1] += 1

        # Convert to lists of top co-occurring topics
        result = {}
        for topic, counts in co_occurrence.items():
            top_3 = [t for t, _ in counts.most_common(3)]
            result[topic] = top_3

        return result

    def compute_formula_frequency(self) -> dict[str, int]:
        """Count how often each formula appears in lectures and is needed in exams."""
        formula_counts: Counter = Counter()

        # From lectures
        for slide in self.slides:
            for formula in slide.content.formulas:
                if formula.name:
                    formula_counts[formula.name.lower()] += 1

        # From exams (formulas needed)
        for question in self.questions:
            for formula in question.formulas_needed:
                formula_counts[formula.lower()] += 2  # Weight exam mentions higher

        return dict(formula_counts.most_common())

    def compute_question_type_distribution(self) -> dict[str, int]:
        """Distribution of question types across all exams."""
        counts: Counter = Counter()
        for question in self.questions:
            counts[question.question_type.value] += 1
        return dict(counts)

    def identify_high_yield_topics(self, topics: dict[str, TopicFrequency]) -> list[str]:
        """Identify topics with high exam frequency relative to lecture coverage."""
        # Score = exam_appearances * marks_weight / lecture_mentions
        scored = []
        for topic, freq in topics.items():
            if freq.exam_appearances > 0:
                # Avoid division by zero
                coverage_ratio = freq.exam_appearances / max(freq.lecture_mentions, 1)
                score = coverage_ratio * (1 + freq.total_marks / 10)
                scored.append((topic, score, freq.exam_appearances))

        # Sort by score descending
        scored.sort(key=lambda x: (-x[1], -x[2]))
        return [t for t, _, _ in scored[:15]]

    def identify_low_yield_topics(self, topics: dict[str, TopicFrequency]) -> list[str]:
        """Topics mentioned in lectures but rarely tested."""
        low_yield = []
        for topic, freq in topics.items():
            if freq.lecture_mentions >= 3 and freq.exam_appearances == 0:
                low_yield.append((topic, freq.lecture_mentions))

        low_yield.sort(key=lambda x: -x[1])
        return [t for t, _ in low_yield[:10]]

    def generate_report(self) -> StatsReport:
        """Generate complete statistical report."""
        topic_freqs = self.compute_topic_frequencies()
        co_occurrence = self.compute_co_occurrence()

        # Add co-occurrence data to topic frequencies
        for topic, freq in topic_freqs.items():
            freq.co_occurring_topics = co_occurrence.get(topic, [])

        return StatsReport(
            topic_frequencies=list(topic_freqs.values()),
            high_yield_topics=self.identify_high_yield_topics(topic_freqs),
            low_yield_topics=self.identify_low_yield_topics(topic_freqs),
            formula_frequency=self.compute_formula_frequency(),
            question_type_distribution=self.compute_question_type_distribution()
        )

    def print_summary(self, report: StatsReport):
        """Print a summary table to console."""
        console.print("\n[bold cyan]═══ HIGH YIELD TOPICS ═══[/bold cyan]")
        table = Table(show_header=True, header_style="bold")
        table.add_column("Topic", style="green")
        table.add_column("Exam Appearances", justify="right")
        table.add_column("Total Marks", justify="right")
        table.add_column("Co-occurring", style="dim")

        for topic in report.high_yield_topics[:10]:
            freq = next((f for f in report.topic_frequencies if f.topic == topic), None)
            if freq:
                co_topics = ", ".join(freq.co_occurring_topics[:3]) or "-"
                table.add_row(
                    topic,
                    str(freq.exam_appearances),
                    str(freq.total_marks),
                    co_topics
                )

        console.print(table)

        console.print("\n[bold yellow]═══ LOW YIELD (Skip These) ═══[/bold yellow]")
        for topic in report.low_yield_topics[:5]:
            console.print(f"  [dim]• {topic}[/dim]")

        console.print("\n[bold magenta]═══ QUESTION TYPE DISTRIBUTION ═══[/bold magenta]")
        for qt, count in report.question_type_distribution.items():
            bar = "█" * (count * 2)
            console.print(f"  {qt:15} {bar} ({count})")

        console.print("\n[bold blue]═══ KEY FORMULAS ═══[/bold blue]")
        for formula, count in list(report.formula_frequency.items())[:8]:
            console.print(f"  • {formula}: {count} mentions")


def run_analysis(parsed_dir: Path, output_dir: Path) -> StatsReport:
    """Run full statistical analysis."""
    engine = StatsEngine()
    engine.load_parsed_data(parsed_dir)

    report = engine.generate_report()
    engine.print_summary(report)

    # Save report
    output_file = output_dir / "stats_report.json"
    with open(output_file, "w") as f:
        json.dump(report.model_dump(), f, indent=2)

    console.print(f"\n[green]Report saved to {output_file}[/green]")
    return report


if __name__ == "__main__":
    project_root = Path(__file__).parent.parent
    parsed_dir = project_root / "data" / "parsed"
    output_dir = project_root / "data" / "output"
    output_dir.mkdir(exist_ok=True)

    run_analysis(parsed_dir, output_dir)
