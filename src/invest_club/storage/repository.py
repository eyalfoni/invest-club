"""Repository for persisting and loading thesis runs."""

import json
from pathlib import Path

import structlog

from invest_club.config import get_config
from invest_club.types import ThesisRun, ThesisSummary

logger = structlog.get_logger()


class ThesisRepository:
    """
    Repository for saving and loading investment thesis runs.

    Thesis runs are stored as JSON files in ~/.invest-club/theses/
    """

    def __init__(self, data_dir: Path | None = None):
        """
        Initialize the repository.

        Args:
            data_dir: Base data directory (uses config default if not provided)
        """
        config = get_config()
        self.data_dir = data_dir or config.data_dir
        self.theses_dir = self.data_dir / "theses"
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        """Ensure storage directories exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.theses_dir.mkdir(exist_ok=True)

    def save(self, thesis_run: ThesisRun) -> str:
        """
        Save a thesis run to disk.

        Args:
            thesis_run: The thesis run to save

        Returns:
            The thesis ID
        """
        file_path = self.theses_dir / f"{thesis_run.thesis_id}.json"

        # Convert to JSON using Pydantic's serialization
        json_data = thesis_run.model_dump_json(indent=2)

        file_path.write_text(json_data)

        logger.info(
            "thesis_saved",
            thesis_id=thesis_run.thesis_id,
            path=str(file_path),
        )

        return thesis_run.thesis_id

    def load(self, thesis_id: str) -> ThesisRun:
        """
        Load a thesis run from disk.

        Args:
            thesis_id: The thesis ID to load

        Returns:
            The loaded thesis run

        Raises:
            FileNotFoundError: If thesis doesn't exist
        """
        file_path = self.theses_dir / f"{thesis_id}.json"

        if not file_path.exists():
            raise FileNotFoundError(f"Thesis not found: {thesis_id}")

        json_data = file_path.read_text()
        thesis_run = ThesisRun.model_validate_json(json_data)

        logger.debug("thesis_loaded", thesis_id=thesis_id)

        return thesis_run

    def list_all(self) -> list[ThesisSummary]:
        """
        List all saved thesis summaries.

        Returns:
            List of thesis summaries, sorted by date (newest first)
        """
        summaries = []

        for file_path in self.theses_dir.glob("*.json"):
            try:
                json_data = file_path.read_text()
                thesis_run = ThesisRun.model_validate_json(json_data)

                summary = ThesisSummary(
                    thesis_id=thesis_run.thesis_id,
                    theme=thesis_run.thesis.theme,
                    conviction=thesis_run.thesis.conviction,
                    confidence_score=thesis_run.thesis.confidence_score,
                    generated_at=thesis_run.created_at,
                )
                summaries.append(summary)
            except Exception as e:
                logger.warning(
                    "failed_to_load_thesis",
                    path=str(file_path),
                    error=str(e),
                )

        # Sort by date, newest first
        summaries.sort(key=lambda s: s.generated_at, reverse=True)

        return summaries

    def delete(self, thesis_id: str) -> bool:
        """
        Delete a thesis run.

        Args:
            thesis_id: The thesis ID to delete

        Returns:
            True if deleted, False if not found
        """
        file_path = self.theses_dir / f"{thesis_id}.json"

        if not file_path.exists():
            return False

        file_path.unlink()
        logger.info("thesis_deleted", thesis_id=thesis_id)

        return True

    def exists(self, thesis_id: str) -> bool:
        """Check if a thesis exists."""
        file_path = self.theses_dir / f"{thesis_id}.json"
        return file_path.exists()

    def search(self, query: str) -> list[ThesisSummary]:
        """
        Search for theses by theme.

        Args:
            query: Search query (matches against theme)

        Returns:
            List of matching thesis summaries
        """
        all_summaries = self.list_all()
        query_lower = query.lower()

        return [s for s in all_summaries if query_lower in s.theme.lower()]
