"""Source inspection and extraction for ShipSense 360."""

from dataclasses import dataclass
from pathlib import Path

from config.etl_config import SOURCE_FILE
from src.ingestion.checksum import calculate_sha256


@dataclass(frozen=True)
class SourceMetadata:
    """Metadata captured before source ingestion."""

    file_path: Path
    filename: str
    file_size_bytes: int
    sha256: str


def inspect_source(
    file_path: Path = SOURCE_FILE,
) -> SourceMetadata:
    """Validate the source file and capture ingestion metadata."""

    file_path = Path(file_path).resolve()

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Source file not found: {file_path}"
        )

    if file_path.suffix.lower() != ".csv":
        raise ValueError(
            "The source file must be a CSV file."
        )

    initial_stat = file_path.stat()

    if initial_stat.st_size == 0:
        raise ValueError(
            "The source CSV file is empty."
        )

    checksum = calculate_sha256(file_path)

    final_stat = file_path.stat()

    if (
        initial_stat.st_size != final_stat.st_size
        or initial_stat.st_mtime_ns != final_stat.st_mtime_ns
    ):
        raise RuntimeError(
            "Source file changed during checksum calculation."
        )

    return SourceMetadata(
        file_path=file_path,
        filename=file_path.name,
        file_size_bytes=initial_stat.st_size,
        sha256=checksum,
    )


def main() -> None:
    """Run source inspection from the command line."""

    metadata = inspect_source()

    print("Source inspection successful.")
    print(f"Filename: {metadata.filename}")
    print(f"File path: {metadata.file_path}")
    print(f"File size (bytes): {metadata.file_size_bytes}")

    print(
        "File size (MiB): "
        f"{metadata.file_size_bytes / (1024 ** 2):.2f}"
    )

    print(f"SHA-256: {metadata.sha256}")


if __name__ == "__main__":

    try:
        main()

    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Source inspection failed: {exc}")
        raise SystemExit(1) from None