"""Disposable integration journeys: Replay progression + Review + existing Study owners."""
from copy import deepcopy
from dataclasses import asdict

import pytest
from PySide6.QtCore import QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication

from ict_cockpit.database.bootstrap import open_application_database
from ict_cockpit.database.study_find_repository import StudyFindRepository
from ict_cockpit.database.study_question_repository import StudyQuestionRepository
from ict_cockpit.database.tda_repository import TDARepository
from ict_cockpit.gui.main_window import MainWindow
from ict_cockpit.analysis.replay_reference import REPLAY_RECEIPT_KEY
from tools.tda_watch_journey_demo import open_demo
from test_replay_reference import cockpit, at, close, rows


def select(editor, text):
    editor.setPlainText(text)
    cursor = editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    editor.setTextCursor(cursor)


def test_advance_review_capture_question_and_normal_restart(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'outside'))
    directory = tmp_path / 'isolated'
    connection, window = open_demo(directory)
    try:
        shell = window.trade_plan_widget.trading_day_shell_widget
        original_context = deepcopy(shell.active_trading_run.market_context_snapshot)
        shell._capture_live_observation('Synthetic initial expectation')
        initial_evidence = deepcopy(shell.active_trading_run.evidence[0])
        shell.runtime.apply_transition('finish-tda', override_incomplete=True)
        shell._toggle_contextual_study_find()
        dock = window.contextual_study_find_dock
        dock.notes_input.insertPlainText('Unfinished thought before advance')
        old_basis = dock.basis
        shell.set_replay_reference(at('10:45'))
        assert dock.basis == old_basis
        assert dock.notes_input.document().isUndoAvailable()
        assert shell.active_trading_run.replay_qualification_withheld
        dock.dismiss()
        shell._capture_live_observation('Synthetic interruption; wait, not a trade')
        shell.runtime.go_next_mode()
        shell._update_view()
        review = shell.runtime.post_market_review_widget
        assert shell.runtime.current_mode.id == 'post-market'
        texts = [review.live_changes_list.item(i).text() for i in range(review.live_changes_list.count())]
        assert len(texts) == 3
        assert 'administrative' in texts[1] and 'Recorded:' in texts[1]
        assert '2026-10-09 10:45:00 EDT (America/New_York)' in texts[2]
        assert shell.runtime.amdx_context_widget.isHidden()
        shell._toggle_contextual_study_find()
        assert dock.basis.origin == 'Review' and dock.basis.market_time == '10:45'
        select(dock.notes_input, 'Which evidence would distinguish these scenarios?')
        dock.keep_question_button.click()
        question = StudyQuestionRepository(connection).list_for_plan(window.trade_plan.id)[0]
        assert question['source']['state'] == 'Unfinished capture'
        assert 'run_id' not in question['source']
        capture_id = window.study_find_widget.current_study_find_id
        dock.pattern_input.setText('Synthetic integration')
        dock.observation_input.setPlainText('Observed after manual reference advancement')
        before_capture = deepcopy(asdict(shell.active_trading_run))
        assert dock.save_and_return()
        assert asdict(shell.active_trading_run) == before_capture
        assert shell.active_trading_run.evidence[0] == initial_evidence
        assert shell.active_trading_run.market_context_snapshot == original_context
        saved = deepcopy(shell.active_trading_run)
    finally:
        close(connection, window)
    # Normal startup supports Review; the TDA/Watch-only demo intentionally refuses it.
    connection = open_application_database(directory / 'demo.db')
    window = MainWindow(TDARepository(connection), StudyFindRepository(connection))
    for timer in window.findChildren(QTimer):
        timer.stop()
    try:
        shell = window.trade_plan_widget.trading_day_shell_widget
        assert shell.active_trading_run == saved
        assert shell.runtime.current_mode.id == 'post-market'
        assert shell.active_trading_run.replay_qualification_withheld
        assert REPLAY_RECEIPT_KEY in shell.active_trading_run.evidence[1].market_time_context
        assert StudyQuestionRepository(connection).get(question['id']) == question
        assert StudyFindRepository(connection).get_by_id(capture_id) is not None
        before = rows(connection)
        with pytest.raises(ValueError, match='TDA or Watch'):
            shell.set_replay_reference(at('11:15'))
        assert rows(connection) == before
    finally:
        close(connection, window)


def test_replay_rollback_preserves_open_capture_and_question_selection(cockpit):
    window, shell, connection = cockpit
    shell.runtime.apply_transition('finish-tda', override_incomplete=True)
    shell._toggle_contextual_study_find()
    dock = window.contextual_study_find_dock
    select(dock.notes_input, 'Keep this question despite a failed advance')
    before = rows(connection)
    basis = dock.basis
    connection.execute("CREATE TEMP TRIGGER reject_reference BEFORE INSERT ON amdx_run_capture BEGIN SELECT RAISE(ABORT, 'synthetic failure'); END")
    with pytest.raises(ValueError, match='synthetic failure'):
        shell.set_replay_reference(at('10:45'))
    assert rows(connection) == before
    assert dock.basis == basis
    assert dock.notes_input.textCursor().hasSelection()
    dock.keep_question_button.click()
    items = StudyQuestionRepository(connection).list_for_plan(window.trade_plan.id)
    assert len(items) == 1 and items[0]['question'].startswith('Keep this question')
    assert not shell.active_trading_run.replay_qualification_withheld
