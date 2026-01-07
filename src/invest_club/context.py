"""Shared context for agent communication and state management."""

from dataclasses import dataclass, field

from invest_club.types import (
    AgentMessage,
    AgentRole,
    MessageType,
    ResearchFinding,
)


@dataclass
class SharedContext:
    """
    Shared state accessible to all agents during deliberation.

    This context accumulates research findings and messages across rounds,
    providing each agent with visibility into the full deliberation history.
    """

    theme: str
    research_agenda: dict[AgentRole, list[str]] = field(default_factory=dict)
    findings: list[ResearchFinding] = field(default_factory=list)
    messages: list[AgentMessage] = field(default_factory=list)
    current_round: int = 0

    def add_finding(self, finding: ResearchFinding) -> None:
        """Add a research finding to the shared context."""
        self.findings.append(finding)

    def add_message(self, message: AgentMessage) -> None:
        """Add a deliberation message to the shared context."""
        self.messages.append(message)

    def get_findings_by_agent(self, role: AgentRole) -> list[ResearchFinding]:
        """Get all findings from a specific agent."""
        return [f for f in self.findings if f.agent_role == role]

    def get_all_findings_except(self, role: AgentRole) -> list[ResearchFinding]:
        """Get findings from all agents except the specified one."""
        return [f for f in self.findings if f.agent_role != role]

    def get_messages_for_round(self, round_num: int) -> list[AgentMessage]:
        """Get all messages from a specific round."""
        return [m for m in self.messages if m.round_number == round_num]

    def get_presentations(self) -> list[AgentMessage]:
        """Get all presentation messages."""
        return [m for m in self.messages if m.message_type == MessageType.PRESENTATION]

    def get_presentations_except(self, role: AgentRole) -> list[AgentMessage]:
        """Get presentations from all agents except the specified one."""
        return [
            m
            for m in self.messages
            if m.message_type == MessageType.PRESENTATION and m.from_agent != role
        ]

    def get_critiques_for(self, agent: AgentRole) -> list[AgentMessage]:
        """Get critiques directed at a specific agent."""
        return [
            m
            for m in self.messages
            if m.message_type == MessageType.CRITIQUE and m.to_agent == agent
        ]

    def get_all_critiques(self) -> list[AgentMessage]:
        """Get all critique messages."""
        return [m for m in self.messages if m.message_type == MessageType.CRITIQUE]

    def get_rebuttals(self) -> list[AgentMessage]:
        """Get all rebuttal messages."""
        return [m for m in self.messages if m.message_type == MessageType.REBUTTAL]

    def to_summary(self, max_findings: int = 10, max_messages: int = 15) -> str:
        """
        Generate a text summary for inclusion in prompts.

        Args:
            max_findings: Maximum number of findings to include
            max_messages: Maximum number of messages to include

        Returns:
            Formatted string summary of the context
        """
        lines = [f"# Investment Theme: {self.theme}", ""]

        # Research findings
        if self.findings:
            lines.append("## Research Findings")
            for finding in self.findings[-max_findings:]:
                lines.append(f"\n### [{finding.agent_role.value.upper()}] {finding.topic}")
                # Truncate long findings
                content = finding.finding
                if len(content) > 500:
                    content = content[:500] + "..."
                lines.append(content)
                if finding.sources:
                    lines.append(f"\nSources: {', '.join(finding.sources[:3])}")

        # Deliberation messages
        if self.messages:
            lines.append("\n## Deliberation History")
            for msg in self.messages[-max_messages:]:
                target = f" → {msg.to_agent.value}" if msg.to_agent else ""
                lines.append(
                    f"\n**[Round {msg.round_number}] "
                    f"{msg.from_agent.value.upper()}{target} ({msg.message_type.value})**"
                )
                content = msg.content
                if len(content) > 400:
                    content = content[:400] + "..."
                lines.append(content)

        return "\n".join(lines)

    def get_agent_summary(self, role: AgentRole) -> str:
        """
        Get a summary focused on a specific agent's contributions.

        Useful for providing an agent with their own history.
        """
        lines = [f"# Your Research and Contributions ({role.value.upper()})", ""]

        # Agent's findings
        agent_findings = self.get_findings_by_agent(role)
        if agent_findings:
            lines.append("## Your Research Findings")
            for finding in agent_findings:
                lines.append(f"\n### {finding.topic}")
                lines.append(finding.finding[:800])

        # Agent's messages
        agent_messages = [m for m in self.messages if m.from_agent == role]
        if agent_messages:
            lines.append("\n## Your Statements")
            for msg in agent_messages:
                lines.append(f"\n**[Round {msg.round_number}] {msg.message_type.value}**")
                lines.append(msg.content[:500])

        # Critiques received
        critiques = self.get_critiques_for(role)
        if critiques:
            lines.append("\n## Critiques of Your Analysis")
            for crit in critiques:
                lines.append(f"\n**From {crit.from_agent.value.upper()}:**")
                lines.append(crit.content[:400])

        return "\n".join(lines)
