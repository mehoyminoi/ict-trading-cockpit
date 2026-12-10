"""Contextual capture uses the existing v1 question owner, never fabricated run links."""
import sqlite3
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication
from ict_cockpit.database.study_question_repository import StudyQuestionRepository
from ict_cockpit.gui.study_question_dialog import StudyQuestionDialog
from test_watch_contextual_study_find import cockpit, enter_watch, open_capture
from test_review_study_capture import enter_review, open_review_capture


def select(editor, text):
    editor.setPlainText(text)
    cursor = editor.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    editor.setTextCursor(cursor)


def test_review_selected_question_is_immutable_capture_snapshot_and_idempotent(cockpit):
    window, shell, finds, connection = cockpit
    enter_review(shell)
    dock = open_review_capture(window, shell)
    identity = window.study_find_widget.current_study_find_id
    select(dock.notes_input, 'Why did the expected move fail?')
    dock.keep_question_button.click()
    dock.keep_question_button.click()
    repository = StudyQuestionRepository(connection)
    items = repository.list_for_plan(window.trade_plan.id)
    assert len(items) == 1
    item = items[0]
    assert item['version'] == 1
    assert item['question'] == 'Why did the expected move fail?'
    assert item['source']['capture_id'] == identity
    assert item['source']['state'] == 'Unfinished capture'
    assert item['source']['association'] is None
    assert 'run_id' not in item['source']
    assert finds.get_by_id(identity) is None
    assert dock.isVisible() and 'Question kept' in dock.status_label.text()
    dock.notes_input.setPlainText('Later interpretation')
    assert repository.get(item['id']) == item


def test_watch_uses_latest_popup_selection_not_hidden_full_editor(cockpit):
    window, shell, _, connection = cockpit
    select(window.study_find_widget.notes_input, 'Stale full-editor selection')
    enter_watch(shell)
    dock = open_capture(shell)
    select(dock.notes_input, 'First popup question')
    select(dock.observation_input, 'Latest popup question')
    dock.keep_question_button.click()
    item = StudyQuestionRepository(connection).list_for_plan(window.trade_plan.id)[0]
    assert item['question'] == 'Latest popup question'
    assert item['source']['notes'] == 'First popup question'


def test_failed_write_retains_selection_and_retries_same_identity(cockpit, monkeypatch):
    window, shell, _, connection = cockpit
    enter_review(shell)
    dock = open_review_capture(window, shell)
    select(dock.notes_input, 'Which timeframe would clarify this?')
    save = StudyQuestionRepository.save
    def fail(*args):
        raise sqlite3.OperationalError('synthetic unavailable database')
    monkeypatch.setattr(StudyQuestionRepository, 'save', fail)
    dock.keep_question_button.click()
    pending = window._quick_question_pending.copy()
    assert 'not saved' in dock.status_label.text()
    assert dock.notes_input.textCursor().hasSelection()
    assert dock.isVisible()
    monkeypatch.setattr(StudyQuestionRepository, 'save', save)
    dock.keep_question_button.click()
    assert StudyQuestionRepository(connection).get(pending['id']) == pending


def test_no_selection_composer_returns_to_existing_capture_without_saving_find(cockpit, monkeypatch):
    window, shell, finds, connection = cockpit
    enter_review(shell)
    dock = open_review_capture(window, shell)
    dock.notes_input.setPlainText('A thought to refine')
    identity = window.study_find_widget.current_study_find_id
    def compose(dialog):
        assert not dock.isVisible()
        assert dialog.source['capture_id'] == identity
        dialog.question.setPlainText('What evidence would change this interpretation?')
        dialog.save(window.trade_plan.revision)
    monkeypatch.setattr(StudyQuestionDialog, 'exec', compose)
    dock.keep_question_button.click()
    QApplication.processEvents()
    assert dock.isVisible() and 'Question kept' in dock.status_label.text()
    assert dock.notes_input.toPlainText() == 'A thought to refine'
    assert window.study_find_widget.current_study_find_id == identity
    assert finds.get_by_id(identity) is None
    assert len(StudyQuestionRepository(connection).list_for_plan(window.trade_plan.id)) == 1


def test_cancel_composer_preserves_capture_and_creates_no_question(cockpit, monkeypatch):
    window, shell, _, connection = cockpit
    enter_review(shell)
    dock = open_review_capture(window, shell)
    dock.observation_input.setPlainText('Keep this observation')
    monkeypatch.setattr(StudyQuestionDialog, 'exec', lambda _: None)
    dock.keep_question_button.click()
    assert dock.isVisible()
    assert 'No question saved' in dock.status_label.text()
    assert dock.observation_input.toPlainText() == 'Keep this observation'
    assert not StudyQuestionRepository(connection).list_for_plan(window.trade_plan.id)


def test_source_read_failure_is_visible_and_does_not_fabricate_snapshot(cockpit, monkeypatch):
    window, shell, _, connection = cockpit
    enter_review(shell)
    dock = open_review_capture(window, shell)
    dock.notes_input.setPlainText('Retain while source is unavailable')
    def unavailable(*args):
        raise sqlite3.OperationalError('synthetic source read failure')
    monkeypatch.setattr(window.investigation_repository, 'get', unavailable)
    dock.keep_question_button.click()
    assert dock.isVisible()
    assert 'Question not saved' in dock.status_label.text()
    assert dock.notes_input.toPlainText() == 'Retain while source is unavailable'
    assert not StudyQuestionRepository(connection).list_for_plan(window.trade_plan.id)


def test_chart_paste_preserves_selection_undo_and_question_capture(cockpit):
    from PySide6.QtGui import QImage
    window, shell, _, connection = cockpit
    enter_review(shell)
    dock = open_review_capture(window, shell)
    dock.notes_input.insertPlainText('What should I inspect next?')
    cursor = dock.notes_input.textCursor()
    cursor.select(QTextCursor.SelectionType.Document)
    dock.notes_input.setTextCursor(cursor)
    assert dock.notes_input.document().isUndoAvailable()
    image = QImage(20, 20, QImage.Format.Format_RGB32)
    image.fill(0x334455)
    QApplication.clipboard().setImage(image)
    assert dock.paste_chart()
    assert dock.notes_input.textCursor().selectedText() == 'What should I inspect next?'
    assert dock.notes_input.document().isUndoAvailable()
    dock.keep_question_button.click()
    item = StudyQuestionRepository(connection).list_for_plan(window.trade_plan.id)[0]
    assert item['question'] == 'What should I inspect next?'
    assert len(item['source']['images']) == 1
    dock.notes_input.undo()
    assert dock.notes_input.toPlainText() == ''
    dock.notes_input.redo()
    assert dock.notes_input.toPlainText() == 'What should I inspect next?'


def test_unchanged_sync_preserves_both_editors_but_new_source_replaces_text(cockpit):
    window, shell, _, _ = cockpit
    enter_review(shell)
    dock = open_review_capture(window, shell)
    source = window.study_find_widget
    source.notes_input.insertPlainText('Full editor thought')
    assert source.notes_input.document().isUndoAvailable()
    dock._push_to_source()
    assert source.notes_input.document().isUndoAvailable()
    dock.observation_input.insertPlainText('Popup observation')
    cursor = dock.observation_input.textCursor()
    cursor.setPosition(5)
    dock.observation_input.setTextCursor(cursor)
    source.emit_draft_changed()
    assert dock.observation_input.textCursor().position() == 5
    assert dock.observation_input.document().isUndoAvailable()
    source.observation_input.setPlainText('Deliberately replaced source observation')
    assert dock.observation_input.toPlainText() == 'Deliberately replaced source observation'
