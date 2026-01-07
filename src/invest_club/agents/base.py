"""Base class for all investment analyst agents."""

from abc import ABC, abstractmethod
from datetime import datetime

import structlog
from anthropic import Anthropic

from invest_club.config import get_config
from invest_club.context import SharedContext
from invest_club.types import AgentMessage, AgentRole, MessageType, ResearchFinding

logger = structlog.get_logger()


class BaseAgent(ABC):
    """
    Abstract base class for all specialist agents.

    Each agent has a specific role and persona defined by its system prompt.
    Agents can conduct research using web search, present findings,
    critique other agents, and respond to critiques.
    """

    def __init__(
        self,
        client: Anthropic,
        role: AgentRole,
        model: str | None = None,
        enable_web_search: bool = True,
    ):
        """
        Initialize the agent.

        Args:
            client: Anthropic API client
            role: The agent's role in the investment committee
            model: Model to use (defaults to config default)
            enable_web_search: Whether to enable web search capability
        """
        self.client = client
        self.role = role
        self.model = model or get_config().default_model
        self.enable_web_search = enable_web_search
        self._conversation_history: list[dict] = []

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """
        Define the agent's persona and expertise.

        Returns:
            System prompt that establishes the agent's character and focus areas.
        """
        pass

    async def research(self, theme: str, context: SharedContext) -> list[ResearchFinding]:
        """
        Conduct research on the given investment theme.

        Args:
            theme: The investment theme to research
            context: Shared context with research agenda

        Returns:
            List of research findings
        """
        agenda = context.research_agenda.get(self.role, [])
        agenda_text = "\n".join(f"- {item}" for item in agenda) if agenda else "General research"

        prompt = f"""Research the following investment theme from your perspective:

**Theme:** {theme}

**Your Research Focus:**
{agenda_text}

Conduct thorough research using web search. For each major finding:
1. State the key insight
2. Provide supporting data/evidence
3. Note the source
4. Rate your confidence (0-1)

Be specific with numbers, dates, and sources. Focus on actionable investment insights."""

        response_text = await self._call_claude(prompt)

        finding = ResearchFinding(
            agent_role=self.role,
            topic=f"{self.role.value.title()} Analysis: {theme}",
            finding=response_text,
            confidence=0.75,
            timestamp=datetime.utcnow(),
        )

        logger.info(
            "research_completed",
            agent=self.role.value,
            theme=theme,
            finding_length=len(response_text),
        )

        return [finding]

    async def present(
        self, findings: list[ResearchFinding], context: SharedContext
    ) -> AgentMessage:
        """
        Present findings to the investment committee.

        Args:
            findings: Research findings to present
            context: Shared context

        Returns:
            Presentation message
        """
        findings_text = "\n\n".join(
            f"### {f.topic}\n{f.finding}" for f in findings
        )

        prompt = f"""Present your analysis to the investment committee.

**Your Research Findings:**
{findings_text}

Structure your presentation:
1. **Key Thesis** - Your main investment argument in 2-3 sentences
2. **Supporting Evidence** - Top 3-4 data points that support your thesis
3. **Risks/Caveats** - What could invalidate your analysis
4. **Conviction** - How confident are you (high/medium/low) and why

Be concise but substantive. Lead with your strongest points."""

        response_text = await self._call_claude(prompt, max_tokens=1500)

        message = AgentMessage(
            from_agent=self.role,
            to_agent=None,
            message_type=MessageType.PRESENTATION,
            content=response_text,
            round_number=context.current_round,
            timestamp=datetime.utcnow(),
        )

        logger.info(
            "presentation_completed",
            agent=self.role.value,
            round=context.current_round,
        )

        return message

    async def critique(
        self, presentations: list[AgentMessage], context: SharedContext
    ) -> AgentMessage:
        """
        Critique other agents' presentations.

        Args:
            presentations: Other agents' presentations to critique
            context: Shared context

        Returns:
            Critique message
        """
        other_presentations = [p for p in presentations if p.from_agent != self.role]
        pres_text = "\n\n---\n\n".join(
            f"## [{p.from_agent.value.upper()}]\n{p.content}" for p in other_presentations
        )

        prompt = f"""Review these presentations from other analysts and provide your critique.

{pres_text}

From your {self.role.value} perspective, identify:

1. **Gaps in Analysis** - What important factors did they miss?
2. **Questionable Assumptions** - What assumptions might not hold?
3. **Data Concerns** - Any numbers or claims that seem off?
4. **Contradictions** - Do any presentations conflict with each other?

Be constructive but rigorous. Challenge weak reasoning while acknowledging strong points."""

        response_text = await self._call_claude(prompt, max_tokens=1200)

        message = AgentMessage(
            from_agent=self.role,
            to_agent=None,
            message_type=MessageType.CRITIQUE,
            content=response_text,
            round_number=context.current_round,
            timestamp=datetime.utcnow(),
        )

        logger.info(
            "critique_completed",
            agent=self.role.value,
            round=context.current_round,
        )

        return message

    async def respond_to_critique(
        self, critiques: list[AgentMessage], context: SharedContext
    ) -> AgentMessage:
        """
        Respond to critiques of the agent's presentation.

        Args:
            critiques: Critiques received from other agents
            context: Shared context

        Returns:
            Rebuttal message
        """
        if not critiques:
            # No critiques to respond to
            return AgentMessage(
                from_agent=self.role,
                to_agent=None,
                message_type=MessageType.REBUTTAL,
                content="No specific critiques were directed at my analysis.",
                round_number=context.current_round,
                timestamp=datetime.utcnow(),
            )

        # Get own presentation for reference
        own_summary = context.get_agent_summary(self.role)

        critique_text = "\n\n---\n\n".join(
            f"## From [{c.from_agent.value.upper()}]\n{c.content}" for c in critiques
        )

        prompt = f"""Address these critiques of your analysis.

**Your Previous Analysis:**
{own_summary[:1500]}

**Critiques Received:**
{critique_text}

For each valid criticism:
- Acknowledge valid points
- Provide additional data or reasoning if you disagree
- Adjust your view if warranted

Be intellectually honest. It's okay to say "that's a fair point" or "I maintain my view because..."."""

        response_text = await self._call_claude(prompt, max_tokens=1000)

        message = AgentMessage(
            from_agent=self.role,
            to_agent=None,
            message_type=MessageType.REBUTTAL,
            content=response_text,
            round_number=context.current_round,
            timestamp=datetime.utcnow(),
        )

        logger.info(
            "rebuttal_completed",
            agent=self.role.value,
            round=context.current_round,
        )

        return message

    def _build_tools(self) -> list[dict]:
        """Build tool definitions for the Claude API."""
        tools = []
        if self.enable_web_search:
            config = get_config()
            tools.append(
                {
                    "type": "web_search_20250305",
                    "name": "web_search",
                    "max_uses": config.max_searches_per_agent,
                }
            )
        return tools

    async def _call_claude(self, prompt: str, max_tokens: int = 4096) -> str:
        """
        Make a Claude API call with optional web search.

        Args:
            prompt: The prompt to send
            max_tokens: Maximum tokens in response

        Returns:
            Response text
        """
        messages = [{"role": "user", "content": prompt}]
        tools = self._build_tools()

        logger.debug(
            "calling_claude",
            agent=self.role.value,
            model=self.model,
            has_web_search=bool(tools),
        )

        # Note: Using sync API call here - in production you'd use async
        # The Anthropic SDK doesn't have native async, so we'd use asyncio.to_thread
        # For simplicity in MVP, using sync calls
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": self.system_prompt,
            "messages": messages,
        }

        if tools:
            kwargs["tools"] = tools

        response = self.client.messages.create(**kwargs)

        # Extract text from response, handling potential tool use
        result_text = ""
        for block in response.content:
            if hasattr(block, "text"):
                result_text += block.text

        logger.debug(
            "claude_response",
            agent=self.role.value,
            response_length=len(result_text),
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

        return result_text
