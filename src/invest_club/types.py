"""Core data models for the investment thesis system."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class Conviction(str, Enum):
    """Investment conviction levels."""

    STRONG_BUY = "strong_buy"
    BUY = "buy"
    NEUTRAL = "neutral"
    SELL = "sell"
    STRONG_SELL = "strong_sell"


class AgentRole(str, Enum):
    """Roles of agents in the investment committee."""

    CIO = "cio"
    QUANT = "quant"
    MACRO = "macro"
    FUNDAMENTAL = "fundamental"
    RISK = "risk"


class MessageType(str, Enum):
    """Types of messages exchanged during deliberation."""

    PRESENTATION = "presentation"
    CRITIQUE = "critique"
    REBUTTAL = "rebuttal"
    QUESTION = "question"
    SUMMARY = "summary"


class ResearchFinding(BaseModel):
    """A single piece of research from an agent."""

    agent_role: AgentRole
    topic: str
    finding: str
    sources: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0, default=0.7)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class AgentMessage(BaseModel):
    """Message passed between agents during deliberation."""

    from_agent: AgentRole
    to_agent: Optional[AgentRole] = None  # None = broadcast to all
    message_type: MessageType
    content: str
    references: list[str] = Field(default_factory=list)
    round_number: int
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ThesisSection(BaseModel):
    """A section of the final thesis."""

    title: str
    content: str
    key_points: list[str] = Field(default_factory=list)
    supporting_data: list[ResearchFinding] = Field(default_factory=list)


class InvestmentThesis(BaseModel):
    """The final investment thesis output."""

    theme: str
    executive_summary: str
    bull_case: ThesisSection
    bear_case: ThesisSection
    key_risks: list[str]
    conviction: Conviction
    confidence_score: float = Field(ge=0.0, le=1.0)
    time_horizon: str
    target_instruments: list[str] = Field(default_factory=list)
    dissenting_views: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}

    def to_markdown(self) -> str:
        """Convert thesis to markdown format."""
        from invest_club.output.formatters import to_markdown

        return to_markdown(self)


class ThesisSummary(BaseModel):
    """Summary of a saved thesis for listing."""

    thesis_id: str
    theme: str
    conviction: Conviction
    confidence_score: float
    generated_at: datetime

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class ThesisRun(BaseModel):
    """Complete thesis run including context for persistence."""

    thesis_id: str
    thesis: InvestmentThesis
    raw_synthesis: str = ""  # Raw CIO synthesis before parsing
    findings: list[ResearchFinding] = Field(default_factory=list)
    messages: list[AgentMessage] = Field(default_factory=list)
    model_used: str
    estimated_cost_usd: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}
