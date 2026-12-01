"""Tests for ShipSense 360 pipeline orchestration."""

from unittest.mock import MagicMock

import pytest

from src.etl import pipeline

from src.etl.pipeline import (
    LoadSummary,
    PipelineError,
    run_pipeline,
)


@pytest.fixture
def environment(monkeypatch):
    """Mock external dependencies to test transaction decisions."""

    connection = MagicMock()

    connection.autocommit = False

    metadata = MagicMock()

    metadata.filename = "synthetic.csv"

    metadata.sha256 = "a" * 64

    summary = LoadSummary(
        source_rows=3,
        staged_rows=3,
        dimension_rows=20,
        order_rows=2,
        item_rows=3,
    )

    mocks = {
        "inspect_source": MagicMock(
            return_value=metadata
        ),
        "get_connection": MagicMock(
            return_value=connection
        ),
        "acquire_pipeline_lock": MagicMock(),
        "ensure_no_unfinished_batches": MagicMock(),
        "ensure_initial_warehouse_state": MagicMock(),
        "find_successful_batch": MagicMock(
            return_value=None
        ),
        "create_batch": MagicMock(
            return_value=101
        ),
        "execute_etl": MagicMock(
            return_value=summary
        ),
        "mark_batch_succeeded": MagicMock(),
        "mark_batch_failed": MagicMock(),
    }

    for name, mock in mocks.items():

        monkeypatch.setattr(
            pipeline,
            name,
            mock,
        )

    return connection, mocks


def test_dry_run_rolls_back(environment):

    connection, mocks = environment

    result = run_pipeline()

    assert result.status == "DRY_RUN_SUCCEEDED"

    assert result.batch_id == 101

    assert result.summary.item_rows == 3

    connection.commit.assert_not_called()

    connection.rollback.assert_called_once()

    connection.close.assert_called_once()

    mocks[
        "mark_batch_succeeded"
    ].assert_called_once_with(
        connection,
        101,
        source_row_count=3,
        staged_row_count=3,
    )

    mocks[
        "mark_batch_failed"
    ].assert_not_called()


def test_permanent_mode_transaction_order(environment):

    connection, mocks = environment

    events = []

    def commit_event():

        events.append("commit")

    def create_event(*args, **kwargs):

        events.append("started")

        return 101

    def execute_event(*args, **kwargs):

        events.append("load")

        return LoadSummary(
            source_rows=3,
            staged_rows=3,
            dimension_rows=20,
            order_rows=2,
            item_rows=3,
        )

    def success_event(*args, **kwargs):

        events.append("succeeded")

    connection.commit.side_effect = commit_event

    mocks[
        "create_batch"
    ].side_effect = create_event

    mocks[
        "execute_etl"
    ].side_effect = execute_event

    mocks[
        "mark_batch_succeeded"
    ].side_effect = success_event

    result = run_pipeline(commit=True)

    assert result.status == "SUCCEEDED"

    assert events == [
        "started",
        "commit",
        "load",
        "succeeded",
        "commit",
    ]

    assert connection.commit.call_count == 2

    connection.rollback.assert_not_called()

    connection.close.assert_called_once()


def test_permanent_failure_preserves_audit(environment):

    connection, mocks = environment

    events = []

    connection.commit.side_effect = (
        lambda: events.append("commit")
    )

    connection.rollback.side_effect = (
        lambda: events.append("rollback")
    )

    mocks["execute_etl"].side_effect = (
        RuntimeError("Synthetic failure")
    )

    def failure_event(*args, **kwargs):

        events.append("failed")

    mocks[
        "mark_batch_failed"
    ].side_effect = failure_event

    with pytest.raises(RuntimeError):

        run_pipeline(commit=True)

    assert events == [
        "commit",
        "rollback",
        "failed",
        "commit",
    ]

    mocks[
        "mark_batch_failed"
    ].assert_called_once_with(
        connection,
        101,
        error_message=(
            "ETL execution failed: RuntimeError"
        ),
    )

    mocks[
        "mark_batch_succeeded"
    ].assert_not_called()

    connection.close.assert_called_once()


def test_dry_run_failure_rolls_back(environment):

    connection, mocks = environment

    mocks["execute_etl"].side_effect = (
        RuntimeError("Synthetic failure")
    )

    with pytest.raises(RuntimeError):

        run_pipeline()

    connection.commit.assert_not_called()

    connection.rollback.assert_called_once()

    mocks[
        "mark_batch_failed"
    ].assert_not_called()

    connection.close.assert_called_once()


def test_successful_checksum_replay_is_skipped(environment):

    connection, mocks = environment

    mocks[
        "find_successful_batch"
    ].return_value = 99

    result = run_pipeline(commit=True)

    assert result.status == "SKIPPED"

    assert result.batch_id == 99

    assert result.summary is None

    mocks["create_batch"].assert_not_called()

    mocks["execute_etl"].assert_not_called()

    connection.commit.assert_not_called()

    connection.rollback.assert_called_once()

    connection.close.assert_called_once()


def test_concurrent_pipeline_is_rejected(environment):

    connection, mocks = environment

    mocks["acquire_pipeline_lock"].side_effect = (
        PipelineError("Pipeline lock unavailable.")
    )

    with pytest.raises(
        PipelineError,
        match="Pipeline lock unavailable",
    ):

        run_pipeline(commit=True)

    mocks["create_batch"].assert_not_called()

    mocks["execute_etl"].assert_not_called()

    connection.commit.assert_not_called()

    connection.rollback.assert_called_once()

    connection.close.assert_called_once()


def test_unfinished_batch_blocks_execution(environment):

    connection, mocks = environment

    mocks[
        "ensure_no_unfinished_batches"
    ].side_effect = PipelineError(
        "Unfinished audit batches require recovery review."
    )

    with pytest.raises(
        PipelineError,
        match="Unfinished audit batches",
    ):

        run_pipeline(commit=True)

    mocks["create_batch"].assert_not_called()

    mocks["execute_etl"].assert_not_called()

    connection.commit.assert_not_called()

    connection.rollback.assert_called_once()

    connection.close.assert_called_once()


def test_uncertain_commit_not_marked_failed(environment):

    connection, mocks = environment

    # STARTED commit succeeds; final commit loses confirmation.

    connection.commit.side_effect = [
        None,
        RuntimeError("Commit confirmation lost"),
    ]

    with pytest.raises(
        RuntimeError,
        match="Commit confirmation lost",
    ):

        run_pipeline(commit=True)

    mocks[
        "mark_batch_succeeded"
    ].assert_called_once()

    mocks[
        "mark_batch_failed"
    ].assert_not_called()

    assert connection.commit.call_count == 2

    connection.rollback.assert_called_once()

    connection.close.assert_called_once()