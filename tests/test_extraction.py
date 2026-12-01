"""Tests for source inspection and checksum calculation."""

import hashlib

import pytest

from src.ingestion.checksum import calculate_sha256
from src.ingestion.extract import inspect_source


def test_known_sha256(tmp_path):

    source_file = tmp_path / "sample.csv"

    source_file.write_bytes(b"abc")

    expected = (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )

    assert calculate_sha256(source_file) == expected


def test_checksum_is_repeatable(tmp_path):

    source_file = tmp_path / "sample.csv"

    source_file.write_bytes(
        b"order_id,quantity\n1,2\n"
    )

    first_checksum = calculate_sha256(source_file)
    second_checksum = calculate_sha256(source_file)

    assert first_checksum == second_checksum


def test_checksum_changes_after_file_modification(tmp_path):

    source_file = tmp_path / "sample.csv"

    source_file.write_bytes(
        b"order_id,quantity\n1,2\n"
    )

    first_checksum = calculate_sha256(source_file)

    source_file.write_bytes(
        b"order_id,quantity\n1,3\n"
    )

    second_checksum = calculate_sha256(source_file)

    assert first_checksum != second_checksum


def test_chunk_based_checksum(tmp_path):

    source_file = tmp_path / "sample.csv"

    content = b"123456789" * 100

    source_file.write_bytes(content)

    expected = hashlib.sha256(content).hexdigest()

    actual = calculate_sha256(
        source_file,
        chunk_size=7,
    )

    assert actual == expected


@pytest.mark.parametrize("chunk_size", [0, -1])
def test_invalid_chunk_size(tmp_path, chunk_size):

    source_file = tmp_path / "sample.csv"

    source_file.write_bytes(b"abc")

    with pytest.raises(
        ValueError,
        match="Chunk size",
    ):
        calculate_sha256(
            source_file,
            chunk_size=chunk_size,
        )


def test_missing_source_file(tmp_path):

    source_file = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        inspect_source(source_file)


def test_empty_source_file(tmp_path):

    source_file = tmp_path / "empty.csv"

    source_file.touch()

    with pytest.raises(
        ValueError,
        match="empty",
    ):
        inspect_source(source_file)


def test_invalid_file_extension(tmp_path):

    source_file = tmp_path / "sample.txt"

    source_file.write_bytes(b"sample data")

    with pytest.raises(
        ValueError,
        match="CSV",
    ):
        inspect_source(source_file)


def test_source_metadata(tmp_path):

    source_file = tmp_path / "sample.csv"

    content = b"order_id,quantity\n1,2\n"

    source_file.write_bytes(content)

    metadata = inspect_source(source_file)

    assert metadata.file_path == source_file.resolve()
    assert metadata.filename == "sample.csv"
    assert metadata.file_size_bytes == len(content)

    assert metadata.sha256 == (
        hashlib.sha256(content).hexdigest()
    )

    assert len(metadata.sha256) == 64