"""Deliberation round management utilities.

Note: Core deliberation logic is implemented in the orchestrator.
This module provides additional utilities for managing rounds.
"""

from dataclasses import dataclass
from enum import Enum

from invest_club.types import AgentMessage, AgentRole, MessageType


class RoundPhase(str, Enum):
    """Phases within a deliberation round."""

    PRESENTATION = "presentation"
    CRITIQUE = "critique"
    REBUTTAL = "rebuttal"


@dataclass
class RoundSummary:
    """Summary of a deliberation round."""

    round_number: int
    presentations: list[AgentMessage]
    critiques: list[AgentMessage]
    rebuttals: list[AgentMessage]

    @property
    def total_messages(self) -> int:
        """Total number of messages in the round."""
        return len(self.presentations) + len(self.critiques) + len(self.rebuttals)

    @property
    def participating_agents(self) -> set[AgentRole]:
        """Set of agents who participated in this round."""
        agents = set()
        for msg in self.presentations + self.critiques + self.rebuttals:
            agents.add(msg.from_agent)
        return agents


def summarize_round(messages: list[AgentMessage], round_number: int) -> RoundSummary:
    """
    Create a summary of a specific deliberation round.

    Args:
        messages: All messages from the context
        round_number: The round to summarize

    Returns:
        RoundSummary for the specified round
    """
    round_messages = [m for m in messages if m.round_number == round_number]

    return RoundSummary(
        round_number=round_number,
        presentations=[m for m in round_messages if m.message_type == MessageType.PRESENTATION],
        critiques=[m for m in round_messages if m.message_type == MessageType.CRITIQUE],
        rebuttals=[m for m in round_messages if m.message_type == MessageType.REBUTTAL],
    )


def get_consensus_topics(messages: list[AgentMessage]) -> list[str]:
    """
    Identify topics where agents showed consensus.

    This is a simple heuristic - in production would use more sophisticated
    analysis, potentially using Claude to identify themes.

    Args:
        messages: All deliberation messages

    Returns:
        List of consensus topics (placeholder implementation)
    """
    # Placeholder - would implement actual consensus detection
    return []


def get_disagreement_topics(messages: list[AgentMessage]) -> list[str]:
    """
    Identify topics where agents disagreed.

    Args:
        messages: All deliberation messages

    Returns:
        List of disagreement topics (placeholder implementation)
    """
    # Placeholder - would implement actual disagreement detection
    return []
