"""Memory-efficient extraction of approved DataCo source records."""

import csv

from collections.abc import Iterator
from pathlib import Path

from config.etl_config import SOURCE_FILE

from config.source_columns import (
    APPROVED_SOURCE_COLUMNS,
    DEFAULT_CSV_CHUNK_SIZE,
    SOURCE_ENCODING,
)


class SourceValidationError(ValueError):
    """Raised when the source CSV structure is invalid."""


def iter_source_chunks(
    file_path: Path = SOURCE_FILE,
    chunk_size: int = DEFAULT_CSV_CHUNK_SIZE,
    expected_column_count: int | None = None,
) -> Iterator[list[tuple[int, dict[str, str]]]]:
    """Yield approved source records in memory-efficient chunks.

    Source values are preserved as strings.
    Record numbering is one-based and excludes the header.
    """

    if chunk_size <= 0:
        raise ValueError(
            "Chunk size must be greater than zero."
        )

    file_path = Path(file_path)

    record_number = 0

    try:

        with file_path.open(
            mode="r",
            encoding=SOURCE_ENCODING,
            newline="",
        ) as source_file:

            reader = csv.reader(
                source_file,
                strict=True,
            )

            header = next(reader, None)

            if not header:
                raise SourceValidationError(
                    "Source CSV header is missing."
                )

            if len(header) != len(set(header)):
                raise SourceValidationError(
                    "Source CSV contains duplicate column names."
                )

            missing_columns = [
                column
                for column in APPROVED_SOURCE_COLUMNS
                if column not in header
            ]

            if missing_columns:
                raise SourceValidationError(
                    "Missing approved source columns: "
                    + ", ".join(missing_columns)
                )

            if (
                expected_column_count is not None
                and len(header) != expected_column_count
            ):
                raise SourceValidationError(
                    f"Expected {expected_column_count} columns, "
                    f"found {len(header)}."
                )

            # Resolve column positions once before reading records.

            column_positions = {
                column: header.index(column)
                for column in APPROVED_SOURCE_COLUMNS
            }

            chunk = []

            for record in reader:

                record_number += 1

                if len(record) != len(header):
                    raise SourceValidationError(
                        f"Invalid field count in source record "
                        f"{record_number}."
                    )

                # Preserve only approved source fields.

                payload = {
                    column: record[position]
                    for column, position
                    in column_positions.items()
                }

                chunk.append(
                    (record_number, payload)
                )

                if len(chunk) == chunk_size:

                    yield chunk

                    chunk = []

            if record_number == 0:
                raise SourceValidationError(
                    "Source CSV contains no data records."
                )

            if chunk:
                yield chunk

    except csv.Error:
        raise SourceValidationError(
            "Invalid CSV structure near source record "
            f"{record_number + 1}."
        ) from None