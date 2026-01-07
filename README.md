# Invest Club

Multi-agent investment thesis generator powered by Claude.

> **Disclaimer**: This tool generates investment ideas using AI. It is for informational and educational purposes only. Not financial advice. Do your own research before making investment decisions.

## Overview

Given an investment theme (e.g., "AI chips", "Venezuela"), a team of AI agents with different perspectives research, deliberate, and synthesize a comprehensive investment thesis.

### Agent Team

- **Quant Analyst**: Data-driven, skeptical of narratives, focuses on valuations and statistics
- **Macro Strategist**: Big picture thinker, focuses on economics, policy, and global trends
- **Fundamental Analyst**: Deep dives on businesses, competitive dynamics, and quality
- **Risk Analyst**: Professional skeptic, identifies downside scenarios and tail risks
- **CIO (Orchestrator)**: Synthesizes perspectives, manages deliberation, makes final calls

### Process

1. **Research Phase**: All agents research the theme in parallel using web search
2. **Deliberation Phase**:
   - Round 1: Each agent presents their findings
   - Round 2: Agents critique each other's analysis
   - Round 3: Rebuttals and final risk assessment
3. **Synthesis**: CIO consolidates into a structured investment thesis

## Installation

```bash
# Clone the repository
cd invest-club

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -e .
```

## Configuration

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```

2. Add your Anthropic API key:
   ```
   ANTHROPIC_API_KEY=your-api-key-here
   ```

Theses are saved to `./theses/` by default. Override with `INVEST_CLUB_DATA_DIR`.

## Usage

### Generate a thesis

```bash
# Full mode: Opus, 2 deliberation rounds (~$5-15)
python -m invest_club generate "AI semiconductor supply chain"

# Fast mode: Sonnet, 1 round (~$1-2)
python -m invest_club generate "AI semiconductor supply chain" --fast

# Save output to a file
python -m invest_club generate "Venezuela turnaround" -o thesis.md
```

### Other commands

```bash
# List saved theses
python -m invest_club list

# View a thesis
python -m invest_club show <thesis-id>
python -m invest_club show <thesis-id> --full  # Include deliberation history

# Chat about a thesis
python -m invest_club chat <thesis-id>

# Re-run synthesis on existing research
python -m invest_club resynthesize <thesis-id>

# Delete a thesis
python -m invest_club delete <thesis-id>
```

## Command Reference

| Command | Aliases | Description |
|---------|---------|-------------|
| `generate <theme>` | `gen`, `g` | Generate new thesis (`--fast` for quick mode) |
| `list` | `ls`, `l` | List all saved theses |
| `show <id>` | `s` | View a thesis (`--full` for deliberation, `--raw` for raw synthesis) |
| `chat <id>` | `c` | Interactive Q&A with CIO |
| `resynthesize <id>` | `resyn`, `rs` | Re-run synthesis on existing data |
| `delete <id>` | `del`, `rm` | Delete a thesis |

## Python API

```python
import asyncio
from invest_club import InvestmentEngine

async def main():
    engine = InvestmentEngine()
    thesis_run = await engine.generate_thesis("AI chips")

    print(thesis_run.thesis.executive_summary)
    print(thesis_run.thesis.conviction)  # STRONG_BUY, BUY, NEUTRAL, SELL, STRONG_SELL

asyncio.run(main())
```

## Cost Estimate

| Mode | Model | Rounds | Est. Cost |
|------|-------|--------|-----------|
| Full | Opus | 2 | $5-15 |
| Fast | Sonnet | 1 | $1-2 |

## License

MIT
