"""CLI entry point for the investment thesis generator."""

import argparse
import asyncio
import sys

import structlog
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt
from rich.table import Table

from invest_club.config import get_config
from invest_club.orchestrator import InvestmentEngine
from invest_club.output.formatters import format_thesis_list, thesis_run_to_markdown, to_markdown
from invest_club.storage.repository import ThesisRepository

# Configure structured logging (minimal config for CLI)
structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.BoundLogger,
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

console = Console()


def cmd_generate(args: argparse.Namespace) -> int:
    """Generate a new investment thesis."""
    theme = args.theme

    # Fast mode: Sonnet, 1 round, 3 searches (cheaper & faster)
    mode = "FAST (Sonnet, 1 round, 3 searches)" if args.fast else "FULL (Opus, 2 rounds, 10 searches)"
    console.print(Panel(f"[bold blue]Generating Investment Thesis[/bold blue]\n\nTheme: {theme}\nMode: {mode}"))

    try:
        config = get_config()

        # Override config for fast mode
        if args.fast:
            config.default_model = "claude-sonnet-4-5-20250929"
            config.synthesis_model = "claude-sonnet-4-5-20250929"
            config.deliberation_rounds = 1
            config.max_searches_per_agent = 3

        engine = InvestmentEngine(config)
        repo = ThesisRepository()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("Initializing agents...", total=None)

            async def run_generation():
                progress.update(task, description="Research phase (this may take a minute)...")
                thesis_run = await engine.generate_thesis(theme)
                return thesis_run

            thesis_run = asyncio.run(run_generation())

            progress.update(task, description="Saving thesis...")
            repo.save(thesis_run)

        # Display the result
        console.print()
        console.print(Panel(f"[bold green]Thesis Generated Successfully[/bold green]"))
        console.print()

        md = Markdown(to_markdown(thesis_run.thesis))
        console.print(md)

        console.print()
        console.print(f"[dim]Thesis ID: {thesis_run.thesis_id}[/dim]")
        console.print(f"[dim]Use 'invest-club chat {thesis_run.thesis_id}' for follow-up questions[/dim]")

        # Optionally save to file
        if args.output:
            output_path = args.output
            with open(output_path, "w") as f:
                f.write(to_markdown(thesis_run.thesis))
            console.print(f"[dim]Saved to: {output_path}[/dim]")

        return 0

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        if args.verbose:
            console.print_exception()
        return 1


def cmd_list(args: argparse.Namespace) -> int:
    """List all saved theses."""
    try:
        repo = ThesisRepository()
        summaries = repo.list_all()

        if not summaries:
            console.print("[dim]No saved theses found.[/dim]")
            return 0

        table = Table(title="Saved Investment Theses")
        table.add_column("ID", style="cyan")
        table.add_column("Theme", style="white")
        table.add_column("Conviction", style="bold")
        table.add_column("Confidence", justify="right")
        table.add_column("Date", style="dim")

        for summary in summaries:
            conviction = summary.conviction.value.upper().replace("_", " ")
            conviction_color = {
                "STRONG BUY": "green",
                "BUY": "light_green",
                "NEUTRAL": "yellow",
                "SELL": "orange3",
                "STRONG SELL": "red",
            }.get(conviction, "white")

            table.add_row(
                summary.thesis_id,
                summary.theme[:40] + ("..." if len(summary.theme) > 40 else ""),
                f"[{conviction_color}]{conviction}[/{conviction_color}]",
                f"{summary.confidence_score:.0%}",
                summary.generated_at.strftime("%Y-%m-%d"),
            )

        console.print(table)
        return 0

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        return 1


def cmd_show(args: argparse.Namespace) -> int:
    """Show a saved thesis."""
    try:
        repo = ThesisRepository()
        thesis_run = repo.load(args.thesis_id)

        if args.raw:
            # Show raw CIO synthesis
            if thesis_run.raw_synthesis:
                console.print(Panel("[bold]Raw CIO Synthesis[/bold]"))
                console.print(Markdown(thesis_run.raw_synthesis))
            else:
                console.print("[dim]No raw synthesis stored (older run)[/dim]")
        else:
            md = Markdown(thesis_run_to_markdown(thesis_run, include_deliberation=args.full))
            console.print(md)

        return 0

    except FileNotFoundError:
        console.print(f"[bold red]Thesis not found:[/bold red] {args.thesis_id}")
        return 1
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        return 1


def cmd_chat(args: argparse.Namespace) -> int:
    """Interactive chat about a thesis."""
    try:
        config = get_config()
        engine = InvestmentEngine(config)
        repo = ThesisRepository()

        thesis_run = repo.load(args.thesis_id)

        console.print(Panel(
            f"[bold blue]Chat Mode[/bold blue]\n\n"
            f"Theme: {thesis_run.thesis.theme}\n"
            f"Conviction: {thesis_run.thesis.conviction.value}\n\n"
            f"[dim]Type 'exit' or 'quit' to end the conversation[/dim]"
        ))

        while True:
            try:
                question = Prompt.ask("\n[bold cyan]You[/bold cyan]")

                if question.lower() in ("exit", "quit", "q"):
                    console.print("[dim]Ending chat session.[/dim]")
                    break

                if not question.strip():
                    continue

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    console=console,
                    transient=True,
                ) as progress:
                    progress.add_task("Thinking...", total=None)
                    response = asyncio.run(engine.chat(thesis_run, question))

                console.print()
                console.print("[bold green]CIO:[/bold green]")
                console.print(Markdown(response))

            except KeyboardInterrupt:
                console.print("\n[dim]Ending chat session.[/dim]")
                break

        return 0

    except FileNotFoundError:
        console.print(f"[bold red]Thesis not found:[/bold red] {args.thesis_id}")
        return 1
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        return 1


def cmd_resynthesize(args: argparse.Namespace) -> int:
    """Re-run CIO synthesis on an existing thesis."""
    try:
        from invest_club.context import SharedContext

        config = get_config()
        engine = InvestmentEngine(config)
        repo = ThesisRepository()

        # Load existing run
        thesis_run = repo.load(args.thesis_id)
        console.print(Panel(
            f"[bold blue]Re-synthesizing Thesis[/bold blue]\n\n"
            f"Theme: {thesis_run.thesis.theme}\n"
            f"Findings: {len(thesis_run.findings)}\n"
            f"Messages: {len(thesis_run.messages)}"
        ))

        # Rebuild context from saved data
        context = SharedContext(theme=thesis_run.thesis.theme)
        for finding in thesis_run.findings:
            context.add_finding(finding)
        for message in thesis_run.messages:
            context.add_message(message)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            progress.add_task("Running CIO synthesis...", total=None)

            # Re-run synthesis
            new_thesis, raw_synthesis = asyncio.run(engine._synthesize_thesis(context))

        # Update the run with new thesis
        thesis_run.thesis = new_thesis
        thesis_run.raw_synthesis = raw_synthesis

        # Save updated run
        repo.save(thesis_run)

        console.print()
        console.print(Panel("[bold green]Re-synthesis Complete[/bold green]"))
        console.print()

        md = Markdown(to_markdown(new_thesis))
        console.print(md)

        console.print()
        console.print(f"[dim]Updated thesis: {thesis_run.thesis_id}[/dim]")
        console.print(f"[dim]View raw synthesis: invest-club show {thesis_run.thesis_id} --raw[/dim]")

        return 0

    except FileNotFoundError:
        console.print(f"[bold red]Thesis not found:[/bold red] {args.thesis_id}")
        return 1
    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        if args.verbose:
            console.print_exception()
        return 1


def cmd_delete(args: argparse.Namespace) -> int:
    """Delete a saved thesis."""
    try:
        repo = ThesisRepository()

        if not repo.exists(args.thesis_id):
            console.print(f"[bold red]Thesis not found:[/bold red] {args.thesis_id}")
            return 1

        if not args.force:
            confirm = Prompt.ask(
                f"Delete thesis '{args.thesis_id}'?",
                choices=["y", "n"],
                default="n",
            )
            if confirm != "y":
                console.print("[dim]Cancelled.[/dim]")
                return 0

        repo.delete(args.thesis_id)
        console.print(f"[green]Deleted:[/green] {args.thesis_id}")
        return 0

    except Exception as e:
        console.print(f"[bold red]Error:[/bold red] {e}")
        return 1


def main() -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="invest-club",
        description="Multi-agent investment thesis generator powered by Claude",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # Generate command
    gen_parser = subparsers.add_parser(
        "generate",
        help="Generate a new investment thesis",
        aliases=["gen", "g"],
    )
    gen_parser.add_argument(
        "theme",
        help="Investment theme to analyze (e.g., 'AI chips', 'Venezuela')",
    )
    gen_parser.add_argument(
        "-o", "--output",
        help="Save markdown output to file",
    )
    gen_parser.add_argument(
        "-f", "--fast",
        action="store_true",
        help="Fast mode: use Sonnet + 1 deliberation round (cheaper, ~$1-2)",
    )
    gen_parser.set_defaults(func=cmd_generate)

    # List command
    list_parser = subparsers.add_parser(
        "list",
        help="List all saved theses",
        aliases=["ls", "l"],
    )
    list_parser.set_defaults(func=cmd_list)

    # Show command
    show_parser = subparsers.add_parser(
        "show",
        help="Show a saved thesis",
        aliases=["s"],
    )
    show_parser.add_argument(
        "thesis_id",
        help="ID of the thesis to show",
    )
    show_parser.add_argument(
        "-f", "--full",
        action="store_true",
        help="Include full deliberation history",
    )
    show_parser.add_argument(
        "-r", "--raw",
        action="store_true",
        help="Show raw CIO synthesis (unprocessed)",
    )
    show_parser.set_defaults(func=cmd_show)

    # Chat command
    chat_parser = subparsers.add_parser(
        "chat",
        help="Interactive chat about a thesis",
        aliases=["c"],
    )
    chat_parser.add_argument(
        "thesis_id",
        help="ID of the thesis to discuss",
    )
    chat_parser.set_defaults(func=cmd_chat)

    # Resynthesize command
    resyn_parser = subparsers.add_parser(
        "resynthesize",
        help="Re-run CIO synthesis on existing thesis data",
        aliases=["resyn", "rs"],
    )
    resyn_parser.add_argument(
        "thesis_id",
        help="ID of the thesis to re-synthesize",
    )
    resyn_parser.set_defaults(func=cmd_resynthesize)

    # Delete command
    del_parser = subparsers.add_parser(
        "delete",
        help="Delete a saved thesis",
        aliases=["del", "rm"],
    )
    del_parser.add_argument(
        "thesis_id",
        help="ID of the thesis to delete",
    )
    del_parser.add_argument(
        "-f", "--force",
        action="store_true",
        help="Skip confirmation prompt",
    )
    del_parser.set_defaults(func=cmd_delete)

    args = parser.parse_args()

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
