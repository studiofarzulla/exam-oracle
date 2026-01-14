"""
Ingestion module: PDF extraction and image conversion.
Converts PDFs to high-res PNGs for VLM processing.
"""

import os
import re
from pathlib import Path
from pdf2image import convert_from_path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

from .schemas import DocumentType, DocumentMetadata

console = Console()


def classify_document(filename: str) -> DocumentMetadata:
    """
    Classify a document based on its filename.
    Returns metadata about document type, lecture/tutorial number, etc.
    """
    name = filename.lower()

    # Lecture files
    if "lecture" in name:
        match = re.search(r"lecture\s*(\d+)", name)
        lecture_num = int(match.group(1)) if match else None
        return DocumentMetadata(
            filename=filename,
            document_type=DocumentType.LECTURE,
            lecture_number=lecture_num
        )

    # Tutorial solutions
    if "tutorial" in name and "solution" in name:
        match = re.search(r"tutorial\s*(\d+)", name)
        tutorial_num = int(match.group(1)) if match else None
        return DocumentMetadata(
            filename=filename,
            document_type=DocumentType.TUTORIAL_SOLUTION,
            tutorial_number=tutorial_num
        )

    # Tutorial files
    if "tutorial" in name:
        match = re.search(r"tutorial\s*(\d+)", name)
        tutorial_num = int(match.group(1)) if match else None
        return DocumentMetadata(
            filename=filename,
            document_type=DocumentType.TUTORIAL,
            tutorial_number=tutorial_num
        )

    # Exam solutions/answers
    if ("exam" in name or "mid-term" in name or "midterm" in name) and ("answer" in name or "solution" in name):
        year_match = re.search(r"(\d{4}-\d{2})", name)
        exam_year = year_match.group(1) if year_match else None
        exam_type = "midterm" if "mid" in name else "final"
        if "mock" in name:
            exam_type = f"mock-{exam_type}"
        return DocumentMetadata(
            filename=filename,
            document_type=DocumentType.EXAM_SOLUTION,
            exam_year=exam_year,
            exam_type=exam_type
        )

    # Exam papers
    if "exam" in name or "mid-term" in name or "midterm" in name:
        year_match = re.search(r"(\d{4}-\d{2})", name)
        exam_year = year_match.group(1) if year_match else None
        exam_type = "midterm" if "mid" in name else "final"
        if "mock" in name:
            exam_type = f"mock-{exam_type}"
        return DocumentMetadata(
            filename=filename,
            document_type=DocumentType.EXAM,
            exam_year=exam_year,
            exam_type=exam_type
        )

    # Feedback documents
    if "feedback" in name:
        return DocumentMetadata(
            filename=filename,
            document_type=DocumentType.FEEDBACK
        )

    # Default fallback
    return DocumentMetadata(
        filename=filename,
        document_type=DocumentType.LECTURE  # Assume lecture if unknown
    )


def convert_pdf_to_images(
    pdf_path: Path,
    output_dir: Path,
    dpi: int = 300
) -> list[Path]:
    """
    Convert a PDF to high-res PNG images.
    Returns list of paths to generated images.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # Get base name for output files
    base_name = pdf_path.stem
    # Clean up the name for filesystem
    base_name = re.sub(r'[^\w\-]', '_', base_name)

    try:
        images = convert_from_path(pdf_path, dpi=dpi)
    except Exception as e:
        console.print(f"[red]Failed to convert {pdf_path.name}: {e}[/red]")
        return []

    output_paths = []
    for i, image in enumerate(images):
        output_path = output_dir / f"{base_name}_page_{i:03d}.png"
        image.save(output_path, "PNG")
        output_paths.append(output_path)

    return output_paths


def process_raw_directory(
    raw_dir: Path,
    images_dir: Path,
    dpi: int = 300
) -> dict[str, list[Path]]:
    """
    Process all PDFs in the raw directory.
    Returns mapping of document name -> list of image paths.
    """
    results = {}

    # Find all PDFs recursively
    pdf_files = list(raw_dir.rglob("*.pdf"))

    if not pdf_files:
        console.print("[yellow]No PDF files found in raw directory[/yellow]")
        return results

    console.print(f"[cyan]Found {len(pdf_files)} PDF files to process[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console
    ) as progress:
        task = progress.add_task("Converting PDFs...", total=len(pdf_files))

        for pdf_path in pdf_files:
            # Classify the document
            metadata = classify_document(pdf_path.name)

            # Create subdirectory based on document type
            type_dir = images_dir / metadata.document_type.value

            # Convert to images
            image_paths = convert_pdf_to_images(pdf_path, type_dir, dpi)

            if image_paths:
                # Update metadata with page count
                metadata.page_count = len(image_paths)
                results[pdf_path.name] = image_paths
                progress.console.print(
                    f"  [green]✓[/green] {pdf_path.name} -> {len(image_paths)} pages"
                )

            progress.advance(task)

    return results


def get_document_inventory(raw_dir: Path) -> dict[DocumentType, list[DocumentMetadata]]:
    """
    Get an inventory of all documents, classified by type.
    """
    inventory: dict[DocumentType, list[DocumentMetadata]] = {
        doc_type: [] for doc_type in DocumentType
    }

    for pdf_path in raw_dir.rglob("*.pdf"):
        metadata = classify_document(pdf_path.name)
        inventory[metadata.document_type].append(metadata)

    return inventory


if __name__ == "__main__":
    # Quick test
    project_root = Path(__file__).parent.parent
    raw_dir = project_root / "data" / "raw"
    images_dir = project_root / "data" / "images"

    inventory = get_document_inventory(raw_dir)
    for doc_type, docs in inventory.items():
        if docs:
            console.print(f"\n[bold]{doc_type.value}[/bold]: {len(docs)} files")
            for doc in docs:
                console.print(f"  - {doc.filename}")
