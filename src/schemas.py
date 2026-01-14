"""
Pydantic schemas for structured extraction from course materials.
Two distinct schemas: Lectures (slides) vs Exams (questions).
"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


# ============================================================================
# ENUMS
# ============================================================================

class QuestionType(str, Enum):
    CALCULATION = "calculation"
    EXPLANATION = "explanation"
    DERIVATION = "derivation"
    MULTI_PART = "multi-part"
    TRUE_FALSE = "true-false"
    DEFINITION = "definition"


class DifficultyProxy(str, Enum):
    SINGLE_STEP = "single-step"
    MULTI_STEP = "multi-step"
    SYNTHESIS = "synthesis"


class DocumentType(str, Enum):
    LECTURE = "lecture"
    TUTORIAL = "tutorial"
    TUTORIAL_SOLUTION = "tutorial-solution"
    EXAM = "exam"
    EXAM_SOLUTION = "exam-solution"
    FEEDBACK = "feedback"


# ============================================================================
# LECTURE SLIDE SCHEMA
# ============================================================================

class Formula(BaseModel):
    """A mathematical formula extracted from a slide."""
    latex: str = Field(description="LaTeX representation of the formula")
    name: Optional[str] = Field(default=None, description="Common name for this formula (e.g., 'CAPM Equation')")
    variables: list[str] = Field(default_factory=list, description="Key variables in the formula")


class Definition(BaseModel):
    """A term definition extracted from a slide."""
    term: str = Field(description="The term being defined")
    definition: str = Field(description="The definition text")


class VisualElements(BaseModel):
    """Visual content on a slide (graphs, diagrams, tables)."""
    has_graph: bool = Field(default=False)
    has_table: bool = Field(default=False)
    has_diagram: bool = Field(default=False)
    graph_description: Optional[str] = Field(default=None, description="What the graph shows")
    table_description: Optional[str] = Field(default=None, description="What the table contains")
    diagram_description: Optional[str] = Field(default=None, description="What the diagram illustrates")


class SlideContent(BaseModel):
    """Core content extracted from a lecture slide."""
    title: Optional[str] = Field(default=None, description="Slide title/header")
    formulas: list[Formula] = Field(default_factory=list)
    definitions: list[Definition] = Field(default_factory=list)
    key_concepts: list[str] = Field(default_factory=list, description="Important concepts mentioned")
    bullet_points: list[str] = Field(default_factory=list, description="Main bullet points")
    visual_elements: VisualElements = Field(default_factory=VisualElements)


class LectureSlide(BaseModel):
    """Complete schema for a single lecture slide."""
    slide_id: str = Field(description="Unique identifier (e.g., 'Lecture_4_Slide_12')")
    lecture_number: int = Field(description="Which lecture this is from")
    slide_number: int = Field(description="Slide number within the lecture")
    topic: str = Field(description="Main topic of this slide")
    content: SlideContent
    emphasis_score: int = Field(
        ge=1, le=10,
        description="Visual emphasis score (1-10) based on formatting cues"
    )
    raw_text: str = Field(description="All visible text on the slide")


# ============================================================================
# EXAM QUESTION SCHEMA
# ============================================================================

class ExamQuestion(BaseModel):
    """Schema for a single exam question."""
    exam_id: str = Field(description="Exam identifier (e.g., '2024-25_Midterm')")
    question_number: int = Field(description="Question number in the exam")
    question_text: str = Field(description="The actual question text")
    question_type: QuestionType
    marks: Optional[int] = Field(default=None, description="Marks allocated to this question")
    topic_tags: list[str] = Field(default_factory=list, description="Topics this question covers")
    requires_formula: bool = Field(default=False)
    formulas_needed: list[str] = Field(default_factory=list, description="Names of formulas needed")
    subtopics: list[str] = Field(default_factory=list, description="Specific subtopics tested")
    difficulty_proxy: DifficultyProxy = Field(default=DifficultyProxy.SINGLE_STEP)
    has_parts: bool = Field(default=False)
    part_count: Optional[int] = Field(default=None, description="Number of sub-parts if multi-part")


class ExamPaper(BaseModel):
    """Schema for a complete exam paper."""
    exam_id: str
    academic_year: str = Field(description="e.g., '2024-25'")
    exam_type: str = Field(description="'midterm' or 'final' or 'mock'")
    total_marks: Optional[int] = Field(default=None)
    questions: list[ExamQuestion] = Field(default_factory=list)


# ============================================================================
# DOCUMENT CLASSIFICATION
# ============================================================================

class DocumentMetadata(BaseModel):
    """Metadata about a source document."""
    filename: str
    document_type: DocumentType
    lecture_number: Optional[int] = None
    tutorial_number: Optional[int] = None
    exam_year: Optional[str] = None
    exam_type: Optional[str] = None
    page_count: int = 0


# ============================================================================
# STATISTICAL OUTPUT SCHEMAS
# ============================================================================

class TopicFrequency(BaseModel):
    """Frequency statistics for a single topic."""
    topic: str
    lecture_mentions: int = 0
    exam_appearances: int = 0
    total_marks: int = 0
    question_types: dict[str, int] = Field(default_factory=dict)
    co_occurring_topics: list[str] = Field(default_factory=list)


class StatsReport(BaseModel):
    """Complete statistical analysis report."""
    topic_frequencies: list[TopicFrequency]
    high_yield_topics: list[str] = Field(description="Top topics by exam frequency")
    low_yield_topics: list[str] = Field(description="Topics in lectures but rarely tested")
    formula_frequency: dict[str, int] = Field(default_factory=dict)
    question_type_distribution: dict[str, int] = Field(default_factory=dict)
