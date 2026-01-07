"""CIO Orchestrator - coordinates the investment thesis generation process."""

import asyncio
import uuid
from datetime import datetime

import structlog
from anthropic import Anthropic

from invest_club.agents.base import BaseAgent
from invest_club.agents.fundamental import FundamentalAgent
from invest_club.agents.macro import MacroAgent
from invest_club.agents.quant import QuantAgent
from invest_club.agents.risk import RiskAgent
from invest_club.config import Config, get_config
from invest_club.context import SharedContext
from invest_club.types import (
    AgentRole,
    Conviction,
    InvestmentThesis,
    ThesisRun,
    ThesisSection,
)

logger = structlog.get_logger()


class InvestmentEngine:
    """
    Main entry point for generating investment theses.

    The InvestmentEngine acts as the CIO, orchestrating specialist agents
    through research, deliberation, and synthesis phases.
    """

    CIO_SYSTEM_PROMPT = """You are the Chief Investment Officer of a top-tier investment firm.
Your role is to:
1. Define research agendas for your specialist analysts
2. Facilitate structured investment committee discussions
3. Identify consensus and disagreements among your team
4. Synthesize diverse perspectives into actionable investment theses
5. Make final conviction calls while acknowledging uncertainty

You value rigorous analysis, intellectual honesty, and constructive debate.
When specialists disagree, you explore the disagreement rather than papering over it.
You're comfortable with uncertainty and always express confidence levels.

Your investment committee includes:
- Quant Analyst: Data-driven, valuation-focused, skeptical of narratives
- Macro Strategist: Big picture, policy-aware, global perspective
- Fundamental Analyst: Business quality, competitive dynamics, bottom-up
- Risk Analyst: Professional skeptic, downside scenarios, tail risks"""

    def __init__(self, config: Config | None = None):
        """
        Initialize the investment engine.

        Args:
            config: Configuration (uses default if not provided)
        """
        self.config = config or get_config()
        self.client = Anthropic(api_key=self.config.anthropic_api_key)
        self._init_agents()

    def _init_agents(self) -> None:
        """Initialize the specialist agents."""
        self.specialists: dict[AgentRole, BaseAgent] = {
            AgentRole.QUANT: QuantAgent(self.client, model=self.config.default_model),
            AgentRole.MACRO: MacroAgent(self.client, model=self.config.default_model),
            AgentRole.FUNDAMENTAL: FundamentalAgent(
                self.client, model=self.config.default_model
            ),
            AgentRole.RISK: RiskAgent(self.client, model=self.config.default_model),
        }

    async def generate_thesis(self, theme: str) -> ThesisRun:
        """
        Generate a complete investment thesis for the given theme.

        This is the main entry point that orchestrates:
        1. Research agenda definition
        2. Parallel research by specialists
        3. Deliberation rounds (presentation, critique, rebuttal)
        4. Final thesis synthesis

        Args:
            theme: The investment theme to analyze (e.g., "AI chips", "Venezuela")

        Returns:
            Complete thesis run including thesis and full context
        """
        logger.info("starting_thesis_generation", theme=theme)

        # Initialize context
        context = SharedContext(theme=theme)

        # Phase 1: Define research agenda
        await self._define_research_agenda(context)

        # Phase 2: Parallel research
        await self._conduct_research(context)

        # Phase 3: Deliberation rounds
        await self._run_deliberation(context)

        # Phase 4: Synthesize final thesis
        thesis, raw_synthesis = await self._synthesize_thesis(context)

        # Create the complete run record
        run = ThesisRun(
            thesis_id=self._generate_thesis_id(theme),
            thesis=thesis,
            raw_synthesis=raw_synthesis,
            findings=context.findings,
            messages=context.messages,
            model_used=self.config.default_model,
            created_at=datetime.utcnow(),
        )

        logger.info(
            "thesis_generation_complete",
            theme=theme,
            thesis_id=run.thesis_id,
            conviction=thesis.conviction.value,
        )

        return run

    async def _define_research_agenda(self, context: SharedContext) -> None:
        """Ask CIO to define what each specialist should research."""
        logger.info("defining_research_agenda", theme=context.theme)

        prompt = f"""Define a specific research agenda for analyzing: "{context.theme}"

For each analyst, provide 3-4 specific research tasks:

**Quant Analyst** should focus on:
(valuations, multiples, historical patterns, statistical analysis)

**Macro Strategist** should focus on:
(economic drivers, policy impacts, global trends, cycle positioning)

**Fundamental Analyst** should focus on:
(business models, competitive dynamics, growth drivers, management)

**Risk Analyst** should focus on:
(downside scenarios, tail risks, crowded positioning, what could go wrong)

Be specific about what data to gather and what questions to answer."""

        response = self.client.messages.create(
            model=self.config.default_model,
            max_tokens=2000,
            system=self.CIO_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        agenda_text = response.content[0].text

        # Store agenda (simplified - in production would parse more carefully)
        for role in [AgentRole.QUANT, AgentRole.MACRO, AgentRole.FUNDAMENTAL, AgentRole.RISK]:
            context.research_agenda[role] = [
                f"Analyze {context.theme} from {role.value} perspective",
                f"Use web search to gather current data on {context.theme}",
            ]

        logger.debug("research_agenda_defined", agenda_preview=agenda_text[:500])

    async def _conduct_research(self, context: SharedContext) -> None:
        """Run all specialists' research in parallel."""
        logger.info("starting_research_phase", theme=context.theme)

        # Run research for all agents concurrently
        tasks = [
            agent.research(context.theme, context)
            for agent in self.specialists.values()
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        for role, result in zip(self.specialists.keys(), results):
            if isinstance(result, Exception):
                logger.error("research_failed", agent=role.value, error=str(result))
                continue
            for finding in result:
                context.add_finding(finding)

        logger.info(
            "research_phase_complete",
            total_findings=len(context.findings),
        )

    async def _run_deliberation(self, context: SharedContext) -> None:
        """Run structured deliberation rounds."""
        logger.info(
            "starting_deliberation",
            rounds=self.config.deliberation_rounds,
        )

        # Round 1: Presentations
        context.current_round = 1
        await self._run_presentations(context)

        # Rounds 2+: Critiques and Rebuttals
        for round_num in range(2, self.config.deliberation_rounds + 2):
            context.current_round = round_num

            # Critiques
            await self._run_critiques(context)

            # Rebuttals
            await self._run_rebuttals(context)

        logger.info("deliberation_complete", total_messages=len(context.messages))

    async def _run_presentations(self, context: SharedContext) -> None:
        """Run presentation round - all agents present their findings."""
        logger.debug("running_presentations", round=context.current_round)

        tasks = []
        for role, agent in self.specialists.items():
            findings = context.get_findings_by_agent(role)
            tasks.append(agent.present(findings, context))

        presentations = await asyncio.gather(*tasks, return_exceptions=True)

        for presentation in presentations:
            if isinstance(presentation, Exception):
                logger.error("presentation_failed", error=str(presentation))
                continue
            context.add_message(presentation)

    async def _run_critiques(self, context: SharedContext) -> None:
        """Run critique round - agents critique each other."""
        logger.debug("running_critiques", round=context.current_round)

        presentations = context.get_presentations()
        tasks = [
            agent.critique(presentations, context) for agent in self.specialists.values()
        ]

        critiques = await asyncio.gather(*tasks, return_exceptions=True)

        for critique in critiques:
            if isinstance(critique, Exception):
                logger.error("critique_failed", error=str(critique))
                continue
            context.add_message(critique)

    async def _run_rebuttals(self, context: SharedContext) -> None:
        """Run rebuttal round - agents respond to critiques."""
        logger.debug("running_rebuttals", round=context.current_round)

        tasks = []
        for role, agent in self.specialists.items():
            critiques = context.get_critiques_for(role)
            tasks.append(agent.respond_to_critique(critiques, context))

        rebuttals = await asyncio.gather(*tasks, return_exceptions=True)

        for rebuttal in rebuttals:
            if isinstance(rebuttal, Exception):
                logger.error("rebuttal_failed", error=str(rebuttal))
                continue
            context.add_message(rebuttal)

    async def _synthesize_thesis(
        self, context: SharedContext
    ) -> tuple[InvestmentThesis, str]:
        """CIO synthesizes all research and deliberation into final thesis.

        Returns:
            Tuple of (parsed thesis, raw synthesis text)
        """
        logger.info("synthesizing_thesis", theme=context.theme)

        # Use stronger model for synthesis
        summary = context.to_summary(max_findings=15, max_messages=20)

        prompt = f"""Based on the following research and deliberation, synthesize a complete investment thesis with SPECIFIC, ACTIONABLE trade recommendations.

{summary}

You MUST provide concrete investment advice. Do NOT be vague. Provide a structured thesis with:

1. **Executive Summary** (2-3 sentences - the core trade idea)

2. **Bull Case**
   - Main thesis in one sentence
   - 3-4 specific supporting data points with numbers

3. **Bear Case**
   - Main counter-thesis
   - 3-4 specific concerns with numbers

4. **Key Risks** (bullet list of 4-6 specific, quantified risks)

5. **Conviction Level**: Choose one: STRONG_BUY, BUY, NEUTRAL, SELL, STRONG_SELL

6. **Confidence Score**: 0.0 to 1.0

7. **Time Horizon**: Be specific (e.g., "6-12 months", "2-3 years")

8. **ACTIONABLE TRADES** (THIS IS THE MOST IMPORTANT SECTION):
   For each recommended trade, specify:
   - Instrument: Exact ticker symbol (e.g., CVX, XOM, SLB) or specific bond/ETF
   - Direction: LONG or SHORT
   - Position Size: Suggested portfolio weight (e.g., "2-3% of portfolio")
   - Entry Strategy: Buy now, scale in, wait for pullback, etc.
   - Target Price: Where you expect it to go
   - Stop Loss: Where you'd exit if wrong
   - Catalyst: What event would validate the thesis

   Provide 2-5 specific trade ideas ranked by conviction.

9. **What Would Change Our Mind**: Specific events/data that would invalidate thesis

10. **Dissenting Views**: Notable disagreements within the team

Be direct and specific. Hedge fund PMs need actionable ideas, not vague commentary."""

        response = self.client.messages.create(
            model=self.config.synthesis_model,
            max_tokens=4000,
            system=self.CIO_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        thesis_text = response.content[0].text

        # Parse the response into structured thesis
        # (In production, would use structured output or more careful parsing)
        thesis = self._parse_thesis_response(context.theme, thesis_text, context)

        return thesis, thesis_text

    def _parse_thesis_response(
        self, theme: str, response: str, context: SharedContext
    ) -> InvestmentThesis:
        """Parse CIO's response into structured InvestmentThesis."""
        # Simple parsing - in production would be more robust
        conviction = Conviction.NEUTRAL
        confidence = 0.5

        response_lower = response.lower()
        if "strong_buy" in response_lower or "strong buy" in response_lower:
            conviction = Conviction.STRONG_BUY
            confidence = 0.8
        elif "strong_sell" in response_lower or "strong sell" in response_lower:
            conviction = Conviction.STRONG_SELL
            confidence = 0.8
        elif "buy" in response_lower and "sell" not in response_lower:
            conviction = Conviction.BUY
            confidence = 0.65
        elif "sell" in response_lower:
            conviction = Conviction.SELL
            confidence = 0.65

        # Extract sources from findings
        sources = []
        for finding in context.findings:
            sources.extend(finding.sources[:2])

        return InvestmentThesis(
            theme=theme,
            executive_summary=self._extract_section(response, "Executive Summary", 500),
            bull_case=ThesisSection(
                title="Bull Case",
                content=self._extract_section(response, "Bull Case", 1000),
                key_points=[],
            ),
            bear_case=ThesisSection(
                title="Bear Case",
                content=self._extract_section(response, "Bear Case", 1000),
                key_points=[],
            ),
            key_risks=self._extract_list(response, "Key Risks"),
            conviction=conviction,
            confidence_score=confidence,
            time_horizon=self._extract_section(response, "Time Horizon", 100) or "6-12 months",
            target_instruments=self._extract_list(response, "Target Instruments"),
            dissenting_views=self._extract_list(response, "Dissenting Views"),
            sources=sources[:10],
            generated_at=datetime.utcnow(),
        )

    def _extract_section(self, text: str, section_name: str, max_len: int) -> str:
        """Extract a section from the response text."""
        import re

        # Look for the section header with various formats:
        # "## Bull Case", "**Bull Case**", "2. **Bull Case**", "Bull Case:", etc.
        patterns = [
            rf"#+\s*\**{re.escape(section_name)}\**\s*\n",  # ## Bull Case or ## **Bull Case**
            rf"\d+\.\s*\**{re.escape(section_name)}\**[:\s]*\n",  # 2. **Bull Case**:
            rf"\*\*{re.escape(section_name)}\*\*[:\s]*\n",  # **Bull Case**
            rf"{re.escape(section_name)}[:\s]*\n",  # Bull Case:
        ]

        start_idx = -1
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                start_idx = match.end()
                break

        if start_idx == -1:
            # Fallback: simple string search
            lower_text = text.lower()
            idx = lower_text.find(section_name.lower())
            if idx == -1:
                return ""
            # Find newline after header
            newline_idx = text.find("\n", idx)
            start_idx = newline_idx + 1 if newline_idx != -1 else idx + len(section_name)

        # Find the next major section header (line starting with #, number+dot, or **)
        next_section_patterns = [
            r"\n#+\s",  # # or ## at start of line
            r"\n\d+\.\s*\*\*",  # 1. ** at start of line
            r"\n\*\*[A-Z]",  # **Capital letter at start of line (new section)
        ]

        end_idx = len(text)
        for pattern in next_section_patterns:
            match = re.search(pattern, text[start_idx:])
            if match:
                potential_end = start_idx + match.start()
                if potential_end < end_idx:
                    end_idx = potential_end

        content = text[start_idx:end_idx].strip()
        # Clean up leading/trailing formatting
        content = re.sub(r"^[\s\*#:]+", "", content)
        content = re.sub(r"[\s\*#:]+$", "", content)

        return content[:max_len]

    def _extract_list(self, text: str, section_name: str) -> list[str]:
        """Extract a bullet list from a section."""
        section_content = self._extract_section(text, section_name, 2000)
        if not section_content:
            return []

        items = []
        for line in section_content.split("\n"):
            line = line.strip()
            if line.startswith(("-", "*", "•", "1", "2", "3", "4", "5", "6", "7", "8", "9")):
                # Clean the item
                item = line.lstrip("-*•0123456789.) ").strip()
                if item and len(item) > 3:
                    items.append(item)

        return items[:10]

    def _generate_thesis_id(self, theme: str) -> str:
        """Generate a unique thesis ID."""
        date_str = datetime.utcnow().strftime("%Y%m%d")
        theme_slug = theme.lower().replace(" ", "-")[:20]
        unique = uuid.uuid4().hex[:6]
        return f"{date_str}-{theme_slug}-{unique}"

    async def chat(self, thesis_run: ThesisRun, question: str) -> str:
        """
        Have a follow-up conversation about a thesis.

        Args:
            thesis_run: The thesis run to discuss
            question: User's question about the thesis

        Returns:
            CIO's response
        """
        context_summary = f"""# Previous Analysis: {thesis_run.thesis.theme}

## Executive Summary
{thesis_run.thesis.executive_summary}

## Conviction: {thesis_run.thesis.conviction.value} (confidence: {thesis_run.thesis.confidence_score})

## Bull Case
{thesis_run.thesis.bull_case.content}

## Bear Case
{thesis_run.thesis.bear_case.content}

## Key Risks
{chr(10).join('- ' + r for r in thesis_run.thesis.key_risks)}
"""

        prompt = f"""{context_summary}

---

User question: {question}

As CIO, provide a thoughtful response based on the analysis above. You can reference
the research and deliberation that informed this thesis."""

        response = self.client.messages.create(
            model=self.config.default_model,
            max_tokens=2000,
            system=self.CIO_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )

        return response.content[0].text
