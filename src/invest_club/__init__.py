"""Multi-agent investment thesis generator powered by Claude."""

from invest_club.orchestrator import InvestmentEngine
from invest_club.types import Conviction, InvestmentThesis

__version__ = "0.1.0"
__all__ = ["InvestmentEngine", "InvestmentThesis", "Conviction"]
