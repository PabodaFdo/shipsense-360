"""Source file checksum utilities for ShipSense 360."""

import hashlib
from pathlib import Path


DEFAULT_CHUNK_SIZE = 1024 * 1024


def calculate_sha256(
    file_path: Path,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> str:
    """Calculate the SHA-256 checksum of a file in chunks."""

    file_path = Path(file_path)

    if chunk_size <= 0:
        raise ValueError(
            "Chunk size must be greater than zero."
        )

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Source file not found: {file_path}"
        )

    sha256 = hashlib.sha256()

    with file_path.open("rb") as source_file:

        while chunk := source_file.read(chunk_size):

            sha256.update(chunk)

    return sha256.hexdigest()