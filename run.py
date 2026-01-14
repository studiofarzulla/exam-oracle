#!/usr/bin/env python3
"""
Exam Oracle CLI - Course Material Analysis System

Usage:
    python run.py ingest          # Convert PDFs to images
    python run.py parse           # Run VLM on images
    python run.py stats           # Run statistical analysis
    python run.py generate        # Generate study materials
    python run.py all             # Run entire pipeline
"""

import typer
from pathlib import Path
from rich.console import Console
from rich.panel import Panel

app = typer.Typer(help="Exam Oracle - Course Material Analysis System")
console = Console()

# Project paths
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
IMAGES_DIR = DATA_DIR / "images"
PARSED_DIR = DATA_DIR / "parsed"
OUTPUT_DIR = DATA_DIR / "output"


@app.command()
def ingest(dpi: int = 300):
    """Convert PDFs to high-res PNG images."""
    from src.ingestion import process_raw_directory, get_document_inventory

    console.print(Panel.fit("[bold cyan]Stage 1: Ingestion[/bold cyan]"))

    # Show inventory first
    inventory = get_document_inventory(RAW_DIR)
    for doc_type, docs in inventory.items():
        if docs:
            console.print(f"  {doc_type.value}: {len(docs)} files")

    # Process
    results = process_raw_directory(RAW_DIR, IMAGES_DIR, dpi=dpi)
    console.print(f"\n[green]Converted {len(results)} PDFs to images[/green]")


@app.command()
def parse(
    vlm_url: str = "http://192.168.2.20:1234/v1",
    vlm_model: str = "qwen/qwen3-vl-30b"
):
    """Run VLM parsing on images."""
    from src.vlm_parser import VLMParser, process_lecture_images, process_exam_images

    console.print(Panel.fit("[bold cyan]Stage 2: VLM Parsing[/bold cyan]"))
    PARSED_DIR.mkdir(exist_ok=True)

    parser = VLMParser(base_url=vlm_url, model_name=vlm_model)

    # Process lectures
    slides = process_lecture_images(parser, IMAGES_DIR, PARSED_DIR)
    console.print(f"[green]Parsed {len(slides)} lecture slides[/green]")

    # Process exams
    questions = process_exam_images(parser, IMAGES_DIR, PARSED_DIR)
    console.print(f"[green]Parsed {len(questions)} exam questions[/green]")


@app.command()
def stats():
    """Run statistical analysis on parsed data."""
    from src.stats_engine import run_analysis

    console.print(Panel.fit("[bold cyan]Stage 3: Statistical Analysis[/bold cyan]"))
    OUTPUT_DIR.mkdir(exist_ok=True)

    run_analysis(PARSED_DIR, OUTPUT_DIR)


@app.command()
def generate(
    llm_url: str = "http://localhost:1234/v1",
    llm_model: str = "deepseek-r1-distill-llama-70b"
):
    """Generate study materials using LLM."""
    from src.generator import generate_all_materials

    console.print(Panel.fit("[bold cyan]Stage 4: Generation[/bold cyan]"))

    generate_all_materials(
        PARSED_DIR,
        OUTPUT_DIR,
        llm_base_url=llm_url,
        llm_model=llm_model
    )


@app.command()
def all(
    dpi: int = 300,
    vlm_url: str = "http://localhost:1234/v1",
    vlm_model: str = "qwen2.5-vl-7b-instruct",
    llm_url: str = "http://localhost:1234/v1",
    llm_model: str = "deepseek-r1-distill-llama-70b"
):
    """Run entire pipeline: ingest -> parse -> stats -> generate"""
    console.print(Panel.fit(
        "[bold magenta]EXAM ORACLE - Full Pipeline[/bold magenta]\n"
        "Running all stages sequentially",
        title="Starting"
    ))

    # Stage 1
    ingest(dpi=dpi)

    # Stage 2
    parse(vlm_url=vlm_url, vlm_model=vlm_model)

    # Stage 3
    stats()

    # Stage 4
    generate(llm_url=llm_url, llm_model=llm_model)

    console.print(Panel.fit(
        f"[bold green]Pipeline Complete![/bold green]\n"
        f"Output files in: {OUTPUT_DIR}",
        title="Done"
    ))


@app.command()
def inventory():
    """Show document inventory without processing."""
    from src.ingestion import get_document_inventory

    inventory = get_document_inventory(RAW_DIR)

    console.print("\n[bold]Document Inventory[/bold]\n")
    for doc_type, docs in inventory.items():
        if docs:
            console.print(f"[cyan]{doc_type.value}[/cyan] ({len(docs)} files)")
            for doc in docs:
                console.print(f"  • {doc.filename}")


if __name__ == "__main__":
    app()
