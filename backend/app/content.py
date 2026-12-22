"""Read the store's content files."""

import json
from pathlib import Path

CONTENT_FOLDER = Path(__file__).resolve().parents[2] / "content"


def read_file(path: Path) -> tuple[dict, str]:
    """Split a file into the details between the --- lines and the text below them."""
    _, details, text = path.read_text("utf-8").split("---\n", 2)
    pairs = (line.split(": ", 1) for line in details.splitlines())
    # Every value in these files is also valid JSON: "text", 3490, false or null
    return {key: json.loads(value) for key, value in pairs}, text.strip()
