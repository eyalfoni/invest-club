"""Output formatters for investment theses."""

import json
from datetime import datetime

from invest_club.types import InvestmentThesis, ThesisRun


def to_json(thesis: InvestmentThesis, indent: int = 2) -> str:
    """
    Convert an investment thesis to JSON format.

    Args:
        thesis: The thesis to convert
        indent: JSON indentation level

    Returns:
        JSON string representation
    """
    return thesis.model_dump_json(indent=indent)


def to_markdown(thesis: InvestmentThesis) -> str:
    """
    Convert an investment thesis to markdown format.

    Args:
        thesis: The thesis to convert

    Returns:
        Markdown string representation
    """
    lines = [
        f"# Investment Thesis: {thesis.theme}",
        "",
        f"*Generated: {thesis.generated_at.strftime('%Y-%m-%d %H:%M UTC')}*",
        "",
        "---",
        "",
        "## Executive Summary",
        "",
        thesis.executive_summary,
        "",
        "---",
        "",
        f"## Conviction: **{thesis.conviction.value.upper().replace('_', ' ')}**",
        "",
        f"- Confidence Score: {thesis.confidence_score:.0%}",
        f"- Time Horizon: {thesis.time_horizon}",
        "",
    ]

    # Target instruments
    if thesis.target_instruments:
        lines.append("### Target Instruments")
        lines.append("")
        for instrument in thesis.target_instruments:
            lines.append(f"- {instrument}")
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "## Bull Case",
            "",
            thesis.bull_case.content,
            "",
        ]
    )

    if thesis.bull_case.key_points:
        lines.append("### Key Points")
        lines.append("")
        for point in thesis.bull_case.key_points:
            lines.append(f"- {point}")
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "## Bear Case",
            "",
            thesis.bear_case.content,
            "",
        ]
    )

    if thesis.bear_case.key_points:
        lines.append("### Key Points")
        lines.append("")
        for point in thesis.bear_case.key_points:
            lines.append(f"- {point}")
        lines.append("")

    lines.extend(
        [
            "---",
            "",
            "## Key Risks",
            "",
        ]
    )

    for risk in thesis.key_risks:
        lines.append(f"- {risk}")

    lines.append("")

    if thesis.dissenting_views:
        lines.extend(
            [
                "---",
                "",
                "## Dissenting Views",
                "",
            ]
        )
        for view in thesis.dissenting_views:
            lines.append(f"- {view}")
        lines.append("")

    if thesis.sources:
        lines.extend(
            [
                "---",
                "",
                "## Sources",
                "",
            ]
        )
        for source in thesis.sources:
            lines.append(f"- {source}")
        lines.append("")

    return "\n".join(lines)


def thesis_run_to_markdown(run: ThesisRun, include_deliberation: bool = False) -> str:
    """
    Convert a complete thesis run to markdown.

    Args:
        run: The thesis run to convert
        include_deliberation: Whether to include the full deliberation history

    Returns:
        Markdown string representation
    """
    lines = [to_markdown(run.thesis)]

    lines.extend(
        [
            "",
            "---",
            "",
            "## Run Metadata",
            "",
            f"- **Thesis ID:** `{run.thesis_id}`",
            f"- **Model Used:** {run.model_used}",
            f"- **Created:** {run.created_at.strftime('%Y-%m-%d %H:%M UTC')}",
            "",
        ]
    )

    if include_deliberation and run.messages:
        lines.extend(
            [
                "---",
                "",
                "## Deliberation History",
                "",
            ]
        )

        for msg in run.messages:
            lines.append(
                f"### [{msg.from_agent.value.upper()}] "
                f"Round {msg.round_number} - {msg.message_type.value.title()}"
            )
            lines.append("")
            lines.append(msg.content)
            lines.append("")

    return "\n".join(lines)


def format_thesis_list(summaries: list) -> str:
    """
    Format a list of thesis summaries for display.

    Args:
        summaries: List of ThesisSummary objects

    Returns:
        Formatted string for CLI display
    """
    if not summaries:
        return "No saved theses found."

    lines = [
        "Saved Investment Theses",
        "=" * 50,
        "",
    ]

    for summary in summaries:
        conviction_display = summary.conviction.value.upper().replace("_", " ")
        date_display = summary.generated_at.strftime("%Y-%m-%d")

        lines.append(f"ID: {summary.thesis_id}")
        lines.append(f"  Theme: {summary.theme}")
        lines.append(
            f"  Conviction: {conviction_display} "
            f"(confidence: {summary.confidence_score:.0%})"
        )
        lines.append(f"  Date: {date_display}")
        lines.append("")

    return "\n".join(lines)
