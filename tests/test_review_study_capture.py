"""Full-window isolated Review -> existing Study capture, without inferred evidence links."""
from copy import deepcopy
from dataclasses import asdict

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from test_watch_contextual_study_find import cockpit, enter_watch, open_capture


def enter_review(shell):
    assert shell.runtime.apply_transition('tda-stand-down', reason='Synthetic: no qualifying entry')
    shell._update_view()
    QApplication.processEvents()
    assert shell.runtime.current_mode.id == 'post-market'


def open_review_capture(window, shell):
    QTest.mouseClick(shell.review_study_find_button, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert window.contextual_study_find_dock.isVisible()
    return window.contextual_study_find_dock


def test_review_capture_saves_without_rewriting_run_or_inventing_links(cockpit):
    window, shell, repository, connection = cockpit
    enter_review(shell)
    original = deepcopy(asdict(shell.active_trading_run))
    process = deepcopy(asdict(shell.runtime.session))
    dock = open_review_capture(window, shell)
    assert 'Current Review context only' in dock.context_only_label.text()
    assert 'not stored' in dock.context_only_label.text()
    assert dock.save_button.text() == 'Save && return to Review'
    identity = window.study_find_widget.current_study_find_id
    dock.pattern_input.setText('Synthetic Review question')
    dock.observation_input.setPlainText('No qualifying entry observed; study the alternative.')
    dock.notes_input.setPlainText('Uncertain; this is not a revised trading rule.')
    assert dock.save_and_return()
    QApplication.processEvents()
    saved = repository.get_by_id(identity)
    assert saved is not None and saved.pattern_name == 'Synthetic Review question'
    assert saved.observation_date.isoformat() == '2026-10-09'
    assert not dock.isVisible()
    assert shell.review_study_find_button.hasFocus()
    assert asdict(shell.active_trading_run) == original
    assert asdict(shell.runtime.session) == process
    assert connection.execute('SELECT COUNT(*) FROM study_investigation_capture').fetchone()[0] == 0


def test_review_existing_draft_truthful_fields_and_failure_preservation(cockpit):
    window, shell, repository, _ = cockpit
    source = window.study_find_widget
    source.instrument_input.setText('ES')
    source.session_input.setText('London')
    source.pattern_input.setText('Unfinished existing work')
    identity = source.current_study_find_id
    enter_review(shell)
    dock = open_review_capture(window, shell)
    assert 'ES · London' in dock.persisted_basis_label.text()
    assert 'current Review defaults were not substituted' in dock.draft_label.text()
    assert not dock.save_and_return()
    assert dock.isVisible() and 'Observation' in dock.status_label.text()
    dock.notes_input.setPlainText('Retain this unfinished thought')
    dock.dismiss()
    QApplication.processEvents()
    draft = repository.get_latest_draft()
    assert draft.id == identity and draft.instrument == 'ES'
    assert draft.notes == 'Retain this unfinished thought'
    dock = open_review_capture(window, shell)
    assert dock.notes_input.toPlainText() == draft.notes


def test_real_shell_respects_review_amdx_disclosure(cockpit):
    window, shell, _, _ = cockpit
    enter_review(shell)
    assert shell.runtime.amdx_context_widget.isHidden()
    shell.runtime.review_context_button.click()
    shell._update_view()
    assert not shell.runtime.amdx_context_widget.isHidden()
    shell.runtime.review_context_button.click()
    shell._update_view()
    assert shell.runtime.amdx_context_widget.isHidden()


def test_context_change_dismisses_watch_projection_and_preserves_draft(cockpit):
    window, shell, repository, _ = cockpit
    enter_watch(shell)
    dock = open_capture(shell)
    dock.notes_input.setPlainText('Preserve across mode change')
    shell.runtime.go_next_mode()
    shell._update_view()
    QApplication.processEvents()
    assert shell.runtime.current_mode.id == 'post-market'
    assert not dock.isVisible()
    assert repository.get_latest_draft().notes == 'Preserve across mode change'
    dock = open_review_capture(window, shell)
    assert dock.basis.origin == 'Review'
    assert dock.notes_input.toPlainText() == 'Preserve across mode change'
