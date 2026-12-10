"""Isolated operator-reading journeys; no authentic workspace or market dataset."""
from datetime import datetime
from ict_cockpit.analysis.trading_session_run import RunEnvironment
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QBoxLayout
from ict_cockpit.default_process import build_default_process_blueprint
from ict_cockpit.gui.trading_day_shell_widget import TradingDayShellWidget


def scenario():
    shell = TradingDayShellWidget(build_default_process_blueprint(), run_environment=RunEnvironment.REPLAY)
    shell.run_market_timestamp = datetime.fromisoformat("2024-03-04T09:00:00-05:00")
    shell.start_trading_run()
    run=shell.active_trading_run;session=shell.runtime.tda_station_runner_widget.session
    next(x for x in session.observations if x.station_id=='tda-thesis').observation='Synthetic downside expectation. '+('Retain uncertainty; wait for observed conditions. '*20)
    run.add_observation('Synthetic observation: anticipated gap absent.',market_time_context={'captured_at':'2024-03-04T10:15:00-05:00'})
    shell.runtime.apply_transition('tda-stand-down',reason='Synthetic: no qualifying entry; preserve broader thesis.')
    return shell,run,session


def test_thesis_decision_and_timestamp_visible_without_source_search():
    shell,run,session=scenario();review=shell.runtime.post_market_review_widget
    assert 'Synthetic downside' in review.thesis_text.toPlainText()
    assert 'no qualifying entry' in review.decision_list.item(0).text()
    assert 'Stand Down / No Trade' in review.decision_list.item(0).text()
    note=review.live_changes_list.item(0).text()
    assert 'Market reference: 2024-03-04 10:15:00 EST (America/New_York)' in note
    from ict_cockpit.gui.review_time import review_time
    assert 'Recorded: '+review_time(run.evidence[0].created_at) in note
    assert not review.tda_details_button.isChecked()
    assert review.tda_snapshot_list.isHidden()
    shell.close()


def test_refresh_preserves_reading_and_unfinished_review_text():
    shell,run,session=scenario();review=shell.runtime.post_market_review_widget
    review.tda_details_button.click();review.tda_snapshot_list.setCurrentRow(0)
    selected=review.tda_snapshot_list.currentItem()
    review.takeaway_input.setText('unfinished operator thought');review.takeaway_input.setCursorPosition(5)
    review.qt_review_note_input.setText('unfinished QT uncertainty')
    review.load_state(run,session)
    assert review.tda_snapshot_list.currentItem() is selected
    assert review.tda_details_button.isChecked()
    assert review.takeaway_input.text()=='unfinished operator thought'
    assert review.takeaway_input.cursorPosition()==5
    assert review.qt_review_note_input.text()=='unfinished QT uncertainty'
    review.takeaway_input.editingFinished.emit()
    assert run.review_takeaway=='unfinished operator thought'
    shell.close()


def test_review_disclosure_refresh_and_mode_return():
    shell,run,session=scenario();runtime=shell.runtime
    assert runtime.market_context_widget.isHidden() and runtime.amdx_context_widget.isHidden()
    runtime.review_context_button.click();runtime.refresh_market_context()
    assert not runtime.market_context_widget.isHidden()
    assert not runtime.amdx_context_widget.isHidden()
    runtime._update_view()
    assert runtime.review_context_button.isChecked()
    shell.close()


def test_narrow_layout_and_wrapping():
    shell,run,session=scenario();review=shell.runtime.post_market_review_widget
    review.setParent(None);review.resize(650,900);review.show();QApplication.processEvents()
    assert review.width()<=700
    assert review.compare_layout.direction()==QBoxLayout.Direction.TopToBottom
    assert review.interpretation_buttons_layout.direction()==QBoxLayout.Direction.TopToBottom
    assert review.live_changes_list.wordWrap()
    assert review.live_changes_list.horizontalScrollBarPolicy()==Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert all(b.geometry().right()<=review.width() for b in review.interpretation_buttons.values())
    review.close();shell.close()


def test_no_inferred_thesis_or_observed_amdx_and_clear():
    shell,run,session=scenario();review=shell.runtime.post_market_review_widget
    next(x for x in session.observations if x.station_id=='tda-thesis').observation=''
    review.shared_amdx=True;original=dict(run.review_observed_qt_context)
    review.load_state(run,session)
    assert review.thesis_text.toPlainText().startswith('No written Premarket Thesis')
    assert not review.amdx_channel_note.isHidden()
    assert run.review_observed_qt_context==original
    review.clear_state()
    assert not review.thesis_text.toPlainText() and not review.decision_list.count()
    shell.close()


def test_reopen_review_preserves_evidence_and_decision_context():
    from dataclasses import asdict
    from copy import deepcopy
    shell, run, session = scenario()
    original = deepcopy(asdict(run))
    transitions = deepcopy(asdict(shell.runtime.session))
    restored = TradingDayShellWidget(build_default_process_blueprint())
    restored.load_state(
        shell.trading_day, shell.trading_runs,
        process_session=shell.runtime.session, tda_session=session,
    )
    review = restored.runtime.post_market_review_widget
    assert "Synthetic downside" in review.thesis_text.toPlainText()
    assert "no qualifying entry" in review.decision_list.item(0).text()
    assert asdict(run) == original
    assert asdict(shell.runtime.session) == transitions
    restored.close()
    shell.close()


def test_switch_run_does_not_leak_unfinished_review_text():
    from ict_cockpit.analysis.trading_session_run import TradingRun
    shell, run, session = scenario()
    review = shell.runtime.post_market_review_widget
    review.takeaway_input.setText("unsaved old run")
    review.tda_details_button.click()
    other = TradingRun("synthetic-day", "Other run", "synthetic-process")
    review.load_state(other, session)
    assert review.takeaway_input.text() == ""
    assert not review.tda_details_button.isChecked()
    shell.close()


def test_review_formats_recording_time_without_rewriting_evidence():
    from copy import deepcopy
    from dataclasses import asdict
    shell, run, session = scenario()
    run.evidence[0].created_at = "2026-12-10T11:30:46-07:00"
    before = deepcopy(asdict(run))
    review = shell.runtime.post_market_review_widget
    review.load_state(run, session)
    text = review.live_changes_list.item(0).text()
    assert "Market reference: 2024-03-04 10:15:00 EST" in text
    assert "Recorded: 2026-12-10 13:30:46 EST" in text
    assert asdict(run) == before
    shell.close()
