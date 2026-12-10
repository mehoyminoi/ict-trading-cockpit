from ict_cockpit.gui.review_time import review_time
from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QBoxLayout,
    QListWidget,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ict_cockpit.analysis.quarter_theory import (
    QT_LEVELS,
    QTPhase,
    compare_qt_context,
    qt_context_summary,
    qt_interpretation_provenance,
    raw_quarter_contextual_summary,
    raw_quarter_stack_relevance_summary,
    raw_quarter_stack_summary,
)
from ict_cockpit.analysis.tda_station_session import TDAStationSession
from ict_cockpit.analysis.trading_session_run import (
    InterpretationOutcome,
    ProcessAdherence,
    RunEvidenceKind,
    StudyOutcome,
    TradingRun,
)
from ict_cockpit.process_blueprint import ProcessBlueprint


class PostMarketReviewWidget(QWidget):
    """Review market interpretation first, then process on a separate stage."""

    interpretation_changed = Signal(str)
    review_changed = Signal(str, str, bool)
    study_review_changed = Signal(str, str)
    observed_qt_changed = Signal(object, str)

    def __init__(self, blueprint: ProcessBlueprint) -> None:
        super().__init__()
        self.shared_amdx = False
        self._loading = False
        self._expected_qt_context: dict[str, str] = {}
        self._mode_names = {mode.id: mode.name for mode in blueprint.modes}
        self._station_names = {
            station.id: station.name
            for mode in blueprint.modes
            for deck in mode.decks
            for station in deck.stations
        }

        heading = QLabel("Post-Market Review")
        heading.setStyleSheet("font-size: 16px; font-weight: 600;")
        purpose = QLabel(
            "Review what changed in the market first. Judge process separately afterward."
        )
        purpose.setWordWrap(True)

        self.stage_label = QLabel()
        self.stage_label.setStyleSheet("font-weight: 600;")

        self.stage_stack = QStackedWidget()
        self.market_review_page = self._build_market_review_page()
        self.process_review_page = self._build_process_review_page()
        self.stage_stack.addWidget(self.market_review_page)
        self.stage_stack.addWidget(self.process_review_page)

        layout = QVBoxLayout(self)
        layout.addWidget(heading)
        layout.addWidget(purpose)
        stage_actions = QHBoxLayout()
        stage_actions.addWidget(self.stage_label, 1)
        self.study_find_button = QPushButton("Capture Study Find…")
        self.study_find_button.setToolTip(
            "Open the existing Study Find draft. Run evidence is not automatically linked."
        )
        self.study_find_button.hide()
        stage_actions.addWidget(self.study_find_button)
        layout.addLayout(stage_actions)
        layout.addWidget(self.stage_stack, 1)

        self.show_market_review()

    def _build_market_review_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        self.run_summary_label = QLabel("No Trading Run loaded")
        self.run_summary_label.setWordWrap(True)
        self.run_summary_label.setFrameShape(QFrame.Shape.StyledPanel)
        self.run_summary_label.setContentsMargins(10, 8, 10, 8)
        self.amdx_channel_note = QLabel("Working AMDX and Observed Review assessments are separate records. An Unknown observed phase does not erase a working interpretation.")
        self.amdx_channel_note.setWordWrap(True)
        self.amdx_channel_note.hide()
        layout.addWidget(self.run_summary_label)
        layout.addWidget(self.amdx_channel_note)

        compare_layout = QHBoxLayout()
        self.compare_layout = compare_layout

        tda_frame = QFrame()
        tda_frame.setFrameShape(QFrame.Shape.StyledPanel)
        tda_layout = QVBoxLayout(tda_frame)
        tda_heading = QLabel("TDA — what I expected")
        tda_heading.setStyleSheet("font-weight: 600;")
        tda_note = QLabel("Retained TDA notes · may include later edits; not an immutable launch snapshot")
        tda_note.setWordWrap(True)
        self.tda_snapshot_list = QListWidget()
        self.tda_snapshot_list.setMaximumHeight(240)
        self.thesis_text = QPlainTextEdit()
        self.thesis_text.setObjectName("review.retained_thesis")
        self.thesis_text.setReadOnly(True)
        self.thesis_text.setMinimumHeight(100)
        self.thesis_text.setMaximumHeight(150)
        self.thesis_text.setAccessibleName("Retained Premarket Thesis")
        self.tda_details_button = QPushButton("Show all retained TDA notes")
        self.tda_details_button.setCheckable(True)
        self.tda_details_button.toggled.connect(self._show_tda_details)
        tda_layout.addWidget(tda_heading)
        tda_layout.addWidget(tda_note)
        tda_layout.addWidget(QLabel("Premarket Thesis"))
        tda_layout.addWidget(self.thesis_text)
        tda_layout.addWidget(self.tda_details_button)
        tda_layout.addWidget(self.tda_snapshot_list)
        self._show_tda_details(False)

        live_frame = QFrame()
        live_frame.setFrameShape(QFrame.Shape.StyledPanel)
        live_layout = QVBoxLayout(live_frame)
        live_heading = QLabel("Live Watch — what changed")
        live_heading.setStyleSheet("font-weight: 600;")
        live_note = QLabel("Recorded evidence · historical market reference and actual recording time remain distinct")
        live_note.setWordWrap(True)
        self.live_changes_list = QListWidget()
        self.live_changes_list.setMaximumHeight(240)
        live_layout.addWidget(live_heading)
        live_layout.addWidget(live_note)
        live_layout.addWidget(self.live_changes_list)

        compare_layout.addWidget(tda_frame, 1)
        compare_layout.addWidget(live_frame, 1)
        layout.addLayout(compare_layout)
        for widget in (self.tda_snapshot_list, self.live_changes_list):
            widget.setWordWrap(True)
            widget.setTextElideMode(Qt.TextElideMode.ElideNone)
            widget.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            widget.setMinimumWidth(0)
        self.decision_heading = QLabel("Recorded process decisions")
        self.decision_heading.setStyleSheet("font-weight: 600;")
        self.decision_list = QListWidget()
        self.decision_list.setObjectName("review.process_decisions")
        self.decision_list.setWordWrap(True)
        self.decision_list.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.decision_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.decision_list.setMaximumHeight(140)
        layout.addWidget(self.decision_heading)
        layout.addWidget(self.decision_list)

        self.qt_review_frame = QFrame()
        self.qt_review_frame.setFrameShape(QFrame.Shape.StyledPanel)
        qt_review_layout = QVBoxLayout(self.qt_review_frame)
        qt_review_layout.setContentsMargins(10, 8, 10, 8)
        qt_heading = QLabel("QT / AMDX — expected vs observed")
        self.qt_heading = qt_heading
        qt_heading.setStyleSheet("font-weight: 600;")
        qt_help = QLabel(
            "Record what the QT / AMDX interpretation looked like in hindsight. "
            "This comparison is descriptive only; it does not score the run or "
            "create competency evidence."
        )
        qt_help.setWordWrap(True)
        self.qt_help = qt_help
        self.qt_expected_label = QLabel()
        self.qt_expected_label.setWordWrap(True)
        qt_review_layout.addWidget(qt_heading)
        qt_review_layout.addWidget(qt_help)
        qt_review_layout.addWidget(self.qt_expected_label)

        self.observed_qt_combos: dict[str, QComboBox] = {}
        self.observed_qt_labels = {}
        for level_id, label in QT_LEVELS:
            row = QHBoxLayout()
            level_label = QLabel(f"{label} observed")
            self.observed_qt_labels[level_id] = level_label
            row.addWidget(level_label)
            combo = QComboBox()
            combo.addItems([item.value for item in QTPhase])
            combo.currentTextChanged.connect(self._emit_observed_qt_review)
            self.observed_qt_combos[level_id] = combo
            row.addWidget(combo, 1)
            qt_review_layout.addLayout(row)

        self.qt_review_note_input = QLineEdit()
        self.qt_review_note_input.setPlaceholderText(
            "Optional context note — what changed, when, or what remains unclear?"
        )
        self.qt_review_note_input.editingFinished.connect(
            self._emit_observed_qt_review
        )
        qt_review_layout.addWidget(self.qt_review_note_input)

        comparison_heading = QLabel("Descriptive comparison")
        self.qt_comparison_heading = comparison_heading
        comparison_heading.setStyleSheet("font-weight: 600;")
        qt_review_layout.addWidget(comparison_heading)
        self.qt_comparison_list = QListWidget()
        self.qt_comparison_list.setMaximumHeight(190)
        qt_review_layout.addWidget(self.qt_comparison_list)
        layout.addWidget(self.qt_review_frame)

        interpretation_frame = QFrame()
        interpretation_frame.setFrameShape(QFrame.Shape.StyledPanel)
        interpretation_layout = QVBoxLayout(interpretation_frame)
        interpretation_layout.setContentsMargins(10, 8, 10, 8)
        interpretation_heading = QLabel("Did the initial interpretation materially hold?")
        interpretation_heading.setStyleSheet("font-weight: 600;")
        interpretation_help = QLabel(
            "Classify the market interpretation itself. This is separate from process adherence and P&L."
        )
        interpretation_help.setWordWrap(True)
        interpretation_layout.addWidget(interpretation_heading)
        interpretation_layout.addWidget(interpretation_help)

        self.interpretation_group = QButtonGroup(self)
        self.interpretation_group.setExclusive(True)
        self.interpretation_buttons: dict[InterpretationOutcome, QPushButton] = {}
        interpretation_buttons_layout = QHBoxLayout()
        self.interpretation_buttons_layout = interpretation_buttons_layout
        interpretation_buttons_layout.setDirection(QBoxLayout.Direction.TopToBottom)
        labels = {
            InterpretationOutcome.MATERIALLY_ACCURATE: "Materially Accurate",
            InterpretationOutcome.MISSED_CRITICAL_INFORMATION: "Changed · Missed Critical Info",
            InterpretationOutcome.UNEXPLAINED_STUDY_NEEDED: "Changed · Unexplained / Study Needed",
            InterpretationOutcome.EXOGENOUS_EVENT: "Changed · External / Exogenous",
        }
        for state, label in labels.items():
            button = QPushButton(label)
            button.setCheckable(True)
            if state is InterpretationOutcome.UNEXPLAINED_STUDY_NEEDED:
                button.setToolTip(
                    "The cause is unknown at my current level of price-action understanding; this is a study signal, not a claim of randomness."
                )
            self.interpretation_group.addButton(button)
            self.interpretation_buttons[state] = button
            interpretation_buttons_layout.addWidget(button)
        interpretation_layout.addLayout(interpretation_buttons_layout)
        self.interpretation_group.buttonClicked.connect(self._emit_interpretation)
        layout.addWidget(interpretation_frame)

        navigation = QHBoxLayout()
        navigation.addStretch()
        self.to_process_review_button = QPushButton("Continue to Process Review →")
        self.to_process_review_button.clicked.connect(self.show_process_review)
        navigation.addWidget(self.to_process_review_button)
        layout.addLayout(navigation)
        layout.addStretch()
        return page

    def _build_process_review_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        intro = QLabel(
            "Now judge the process independently of whether the thesis or trade outcome was correct."
        )
        intro.setWordWrap(True)
        intro.setFrameShape(QFrame.Shape.StyledPanel)
        intro.setContentsMargins(10, 8, 10, 8)
        layout.addWidget(intro)

        adherence_heading = QLabel("Process adherence")
        adherence_heading.setStyleSheet("font-weight: 600;")
        layout.addWidget(adherence_heading)

        self.adherence_group = QButtonGroup(self)
        self.adherence_group.setExclusive(True)
        self.adherence_buttons: dict[ProcessAdherence, QPushButton] = {}
        adherence_layout = QHBoxLayout()
        for state in (
            ProcessAdherence.FOLLOWED,
            ProcessAdherence.MIXED,
            ProcessAdherence.DEVIATION,
        ):
            button = QPushButton(state.value)
            button.setCheckable(True)
            self.adherence_group.addButton(button)
            self.adherence_buttons[state] = button
            adherence_layout.addWidget(button)
        adherence_layout.addStretch()
        self.adherence_group.buttonClicked.connect(self._emit_review)
        layout.addLayout(adherence_layout)

        self.takeaway_input = QLineEdit()
        self.takeaway_input.setPlaceholderText(
            "Optional takeaway — what is worth carrying forward?"
        )
        self.takeaway_input.editingFinished.connect(self._emit_review)
        layout.addWidget(self.takeaway_input)

        self.film_night_checkbox = QCheckBox("Take this Trading Run to Film Night / Lab")
        self.film_night_checkbox.toggled.connect(self._emit_review)
        layout.addWidget(self.film_night_checkbox)

        self.study_review_frame = QFrame()
        self.study_review_frame.setFrameShape(QFrame.Shape.StyledPanel)
        study_layout = QVBoxLayout(self.study_review_frame)
        study_layout.setContentsMargins(10, 8, 10, 8)
        study_layout.setSpacing(4)

        study_heading = QLabel("Study Review")
        study_heading.setStyleSheet("font-weight: 600;")
        self.study_question_label = QLabel()
        self.study_question_label.setWordWrap(True)
        self.study_hypothesis_label = QLabel()
        self.study_hypothesis_label.setWordWrap(True)
        self.study_scope_label = QLabel()
        self.study_scope_label.setWordWrap(True)
        self.study_competency_label = QLabel()
        self.study_competency_label.setWordWrap(True)

        outcome_row = QHBoxLayout()
        outcome_row.addWidget(QLabel("Study outcome"))
        self.study_outcome_combo = QComboBox()
        self.study_outcome_combo.addItems(
            [item.value for item in StudyOutcome]
        )
        self.study_outcome_combo.currentTextChanged.connect(
            self._emit_study_review
        )
        outcome_row.addWidget(self.study_outcome_combo, 1)

        self.study_outcome_note_input = QLineEdit()
        self.study_outcome_note_input.setPlaceholderText(
            "What did this run teach you? (optional)"
        )
        self.study_outcome_note_input.editingFinished.connect(
            self._emit_study_review
        )

        study_layout.addWidget(study_heading)
        study_layout.addWidget(self.study_question_label)
        study_layout.addWidget(self.study_hypothesis_label)
        study_layout.addWidget(self.study_scope_label)
        study_layout.addWidget(self.study_competency_label)
        study_layout.addLayout(outcome_row)
        study_layout.addWidget(self.study_outcome_note_input)
        layout.addWidget(self.study_review_frame)
        self.study_review_frame.hide()

        navigation = QHBoxLayout()
        self.back_to_market_button = QPushButton("← Back to Market Review")
        self.back_to_market_button.clicked.connect(self.show_market_review)
        navigation.addWidget(self.back_to_market_button)
        navigation.addStretch()
        layout.addLayout(navigation)
        layout.addStretch()
        return page

    def show_market_review(self) -> None:
        self.stage_stack.setCurrentWidget(self.market_review_page)
        self.stage_label.setText("1 of 2 · Market Review")

    def show_process_review(self) -> None:
        self.stage_stack.setCurrentWidget(self.process_review_page)
        self.stage_label.setText("2 of 2 · Process Review")

    def set_coupled_intraday(self, enabled):
        """Application-backed intraday entry belongs to the fixed quartet panel."""
        self.coupled_intraday = enabled
        self.qt_heading.setText("Higher QT / AMDX · legacy context" if enabled else "QT / AMDX — expected vs observed")
        self.qt_help.setText("Open Inspect market context and AMDX for day and 90-minute Observed quartets. Earlier flat intraday entries remain retained."
                             if enabled else "Record the QT / AMDX interpretation in hindsight; comparison is descriptive only.")
        self.qt_expected_label.setVisible(not enabled)
        self.qt_comparison_heading.setVisible(not enabled)
        self.qt_comparison_list.setVisible(not enabled)
        for level_id in ("day", "session", "macro_90m"):
            self.observed_qt_combos[level_id].setVisible(not enabled)
            self.observed_qt_labels[level_id].setVisible(not enabled)

    def _show_tda_details(self, expanded):
        self.tda_snapshot_list.setVisible(expanded)
        self.tda_details_button.setText(
            "Hide retained TDA notes" if expanded else "Show all retained TDA notes"
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        direction = (QBoxLayout.Direction.TopToBottom if self.width() < 1000
                     else QBoxLayout.Direction.LeftToRight)
        self.compare_layout.setDirection(direction)
        self.interpretation_buttons_layout.setDirection(direction)

    def load_process_decisions(self, session):
        rows = []
        for entry in session.transitions:
            origin = self._mode_names.get(entry.from_mode_id, entry.from_mode_id)
            destination = self._mode_names.get(entry.to_mode_id, entry.to_mode_id) or "Complete"
            rows.append(
                f"{entry.outcome.value} · {origin} → {destination}\n"
                f"{entry.reason or 'No reason recorded'}\nRecorded: {review_time(entry.created_at)}"
                + ("\nTDA intentionally filed incomplete" if entry.override_incomplete else "")
            )
        self.decision_heading.setText(f"Recorded process decisions · {len(rows)}")
        self._replace_reading_list(self.decision_list, rows or ["No process decisions recorded."])

    @staticmethod
    def _replace_reading_list(widget, rows):
        if [widget.item(i).text() for i in range(widget.count())] == rows:
            return
        selected = widget.currentItem().text() if widget.currentItem() else None
        scroll = widget.verticalScrollBar().value()
        widget.clear()
        widget.addItems(rows)
        if selected in rows:
            widget.setCurrentRow(rows.index(selected))
        widget.verticalScrollBar().setValue(scroll)

    def _load_review_text(self, widget, value, new_run):
        previous = getattr(self, "_edit_values", {}).get(widget)
        # Passive refresh must not overwrite an unfinished same-run edit or its cursor.
        if new_run or widget.text() == previous or widget.text() == value:
            if widget.text() != value:
                widget.setText(value)
        if not hasattr(self, "_edit_values"):
            self._edit_values = {}
        self._edit_values[widget] = value

    def load_state(
        self,
        trading_run: TradingRun,
        tda_session: TDAStationSession,
    ) -> None:
        self._loading = True
        try:
            new_run=getattr(self,"_reading_run_id",None)!=trading_run.id
            self.amdx_channel_note.setVisible(self.shared_amdx)
            outcome = trading_run.outcome or "In review"
            self.run_summary_label.setText(
                f"{trading_run.run_label} · Outcome: {outcome} · "
                f"Current thesis: {trading_run.current_thesis_state.value}"
            )

            self._expected_qt_context = dict(trading_run.qt_context)
            self.qt_expected_label.setText(
                "Expected / TDA · " + qt_context_summary(trading_run.qt_context)
            )
            provenance = qt_interpretation_provenance(
                trading_run.qt_context,
                trading_run.market_time_context,
            )
            for level_id, combo in self.observed_qt_combos.items():
                combo.setCurrentText(
                    trading_run.review_observed_qt_context.get(
                        level_id,
                        QTPhase.NOT_APPLICABLE.value,
                    )
                )
                combo.setEnabled(provenance.get(level_id) != "Derived")
                if getattr(self, "coupled_intraday", False) and level_id in ("day", "session", "macro_90m"):
                    combo.setEnabled(False)
                if provenance.get(level_id) == "Derived":
                    combo.setToolTip(
                        "This QT / AMDX role is derived from market time and "
                        "is not a technician-entered observed interpretation."
                    )
                else:
                    combo.setToolTip("")
            self._load_review_text(self.qt_review_note_input,trading_run.review_qt_context_note,new_run)
            self._refresh_qt_comparison()

            if getattr(self,"_reading_run_id",None)!=trading_run.id:
                self.tda_details_button.setChecked(False)
                self._reading_run_id=trading_run.id
            thesis=next((x.observation for x in tda_session.observations if x.station_id=="tda-thesis" and x.observation),
                        "No written Premarket Thesis recorded. Inspect retained TDA notes for other context.")
            if self.thesis_text.toPlainText()!=thesis:self.thesis_text.setPlainText(thesis)
            tda_rows=[]
            populated_tda = 0
            qt_summary = qt_context_summary(trading_run.qt_context)
            raw_stack = raw_quarter_stack_summary(
                trading_run.market_time_context
            )
            if not self.shared_amdx and (
                qt_summary != "No QT / AMDX interpretation recorded"
                or raw_stack != "Not available"
            ):
                detail = "QT / AMDX Stack"
                if qt_summary != "No QT / AMDX interpretation recorded":
                    detail += "\n" + qt_summary
                if raw_stack != "Not available":
                    detail += "\nRaw stack · " + raw_stack
                    raw_detail = raw_quarter_contextual_summary(
                        trading_run.market_time_context
                    )
                    if raw_detail != "Not available":
                        detail += "\n" + raw_detail
                    detail += (
                        "\nStack watch · "
                        + raw_quarter_stack_relevance_summary(
                            trading_run.market_time_context
                        )
                    )
                tda_rows.append(detail)
                populated_tda += 1
            for item in tda_session.observations:
                if not item.observation:
                    continue
                name = self._station_names.get(item.station_id, item.station_id)
                tda_rows.append(f"{name}\n{item.observation}")
                populated_tda += 1
            if populated_tda == 0:
                tda_rows.append("No written TDA observations were recorded.")

            self._replace_reading_list(self.tda_snapshot_list,tda_rows)
            live_rows=[]
            if not trading_run.evidence:
                live_rows.append("No Live Watch observations or thesis changes were recorded.")
            for item in trading_run.evidence:
                if "manual_replay_reference_receipt_v1" in item.market_time_context:
                    text = f"Replay reference change · administrative\n{item.note}"
                elif item.kind is RunEvidenceKind.THESIS_STATE:
                    text = f"Thesis → {item.thesis_state.value}"
                    if item.note:
                        text += f"\n{item.note}"
                else:
                    text = f"{item.kind.value}\n{item.note}"
                reference=item.market_time_context.get("captured_at") or "Not recorded"
                text+=f"\nMarket reference: {review_time(reference)}\nRecorded: {review_time(item.created_at)}"
                live_rows.append(text)
            self._replace_reading_list(self.live_changes_list,live_rows)

            for state, button in self.interpretation_buttons.items():
                button.setChecked(trading_run.review_interpretation_outcome is state)
            for state, button in self.adherence_buttons.items():
                button.setChecked(trading_run.review_process_adherence is state)
            self._load_review_text(self.takeaway_input,trading_run.review_takeaway,new_run)
            self.film_night_checkbox.setChecked(trading_run.review_film_night)

            study = trading_run.study_context
            self.study_review_frame.setVisible(study is not None)
            if study is not None:
                self.study_question_label.setText(
                    "Question · " + (study.question or "Not specified")
                )
                self.study_hypothesis_label.setText(
                    "Hypothesis · "
                    + (study.hypothesis or "Not specified")
                )
                self.study_scope_label.setText(
                    "Scope · " + (study.scope or "Not specified")
                )
                competency_names = [
                    str(item.get("name", item.get("id", ""))).strip()
                    for item in study.competency_focus
                    if str(item.get("name", item.get("id", ""))).strip()
                ]
                self.study_competency_label.setText(
                    "Competency focus · "
                    + (
                        ", ".join(competency_names)
                        if competency_names
                        else "Not specified"
                    )
                )
                self.study_outcome_combo.setCurrentText(
                    study.outcome.value
                )
                self._load_review_text(self.study_outcome_note_input,study.outcome_note,new_run)
        finally:
            self._loading = False

    def clear_state(self) -> None:
        self._loading = True
        try:
            self.run_summary_label.setText("No Trading Run loaded")
            self.thesis_text.clear()
            self.decision_list.clear()
            self.decision_heading.setText("Recorded process decisions")
            self.tda_details_button.setChecked(False)
            self._reading_run_id=None
            self._edit_values={}
            self.amdx_channel_note.hide()
            self._expected_qt_context = {}
            self.qt_expected_label.setText(
                "Expected / TDA · No QT / AMDX interpretation recorded"
            )
            for combo in self.observed_qt_combos.values():
                combo.setEnabled(True)
                combo.setToolTip("")
                combo.setCurrentText(QTPhase.NOT_APPLICABLE.value)
            self.qt_review_note_input.clear()
            self.qt_comparison_list.clear()
            self.tda_snapshot_list.clear()
            self.live_changes_list.clear()
            self.interpretation_group.setExclusive(False)
            for button in self.interpretation_buttons.values():
                button.setChecked(False)
            self.interpretation_group.setExclusive(True)
            self.adherence_group.setExclusive(False)
            for button in self.adherence_buttons.values():
                button.setChecked(False)
            self.adherence_group.setExclusive(True)
            self.takeaway_input.clear()
            self.film_night_checkbox.setChecked(False)
            self.study_review_frame.hide()
            self.study_question_label.clear()
            self.study_hypothesis_label.clear()
            self.study_scope_label.clear()
            self.study_competency_label.clear()
            self.study_outcome_combo.setCurrentText(
                StudyOutcome.NOT_REVIEWED.value
            )
            self.study_outcome_note_input.clear()
            self.show_market_review()
        finally:
            self._loading = False

    def _observed_qt_payload(self) -> dict[str, str]:
        return {
            level_id: combo.currentText()
            for level_id, combo in self.observed_qt_combos.items()
        }

    def _refresh_qt_comparison(self) -> None:
        self.qt_comparison_list.clear()
        for row in compare_qt_context(
            self._expected_qt_context,
            self._observed_qt_payload(),
        ):
            self.qt_comparison_list.addItem(
                f'{row["label"]} · {row["expected"]} → '
                f'{row["observed"]} · {row["state"]}'
            )

    def _emit_observed_qt_review(self, *_args) -> None:
        if self._loading:
            return
        self._refresh_qt_comparison()
        self.observed_qt_changed.emit(
            self._observed_qt_payload(),
            self.qt_review_note_input.text().strip(),
        )

    def _selected_interpretation(self) -> InterpretationOutcome:
        for state, button in self.interpretation_buttons.items():
            if button.isChecked():
                return state
        return InterpretationOutcome.NOT_REVIEWED

    def _selected_adherence(self) -> ProcessAdherence:
        for state, button in self.adherence_buttons.items():
            if button.isChecked():
                return state
        return ProcessAdherence.NOT_REVIEWED

    def _emit_interpretation(self, *_args) -> None:
        if self._loading:
            return
        self.interpretation_changed.emit(self._selected_interpretation().value)

    def _emit_review(self, *_args) -> None:
        if self._loading:
            return
        self.review_changed.emit(
            self._selected_adherence().value,
            self.takeaway_input.text().strip(),
            self.film_night_checkbox.isChecked(),
        )


    def _emit_study_review(self, *_args) -> None:
        if self._loading or self.study_review_frame.isHidden():
            return
        self.study_review_changed.emit(
            self.study_outcome_combo.currentText(),
            self.study_outcome_note_input.text().strip(),
        )
