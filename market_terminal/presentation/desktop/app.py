"""PySide6 desktop shell for trader workstations."""

from __future__ import annotations

import asyncio
import json
from decimal import Decimal

from market_terminal.application.services.dashboard import RecommendationDashboardService
from market_terminal.core.config import load_settings
from market_terminal.infrastructure.data_sources import LiveOptionChainProvider


def run_desktop() -> int:
    """Run the desktop dashboard shell."""

    try:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import (
            QApplication,
            QHBoxLayout,
            QLabel,
            QLineEdit,
            QMainWindow,
            QPushButton,
            QTextEdit,
            QVBoxLayout,
            QWidget,
        )
    except ImportError as exc:  # pragma: no cover - depends on optional UI install.
        raise RuntimeError("Install the ui extra to run the PySide6 desktop shell.") from exc

    class TerminalWindow(QMainWindow):
        def __init__(self) -> None:
            super().__init__()
            self.setWindowTitle("AI Indian Options Terminal")
            self.resize(1180, 760)
            self.capital_input = QLineEdit("1000000")
            self.capital_input.setAlignment(Qt.AlignmentFlag.AlignRight)
            self.output = QTextEdit()
            self.output.setReadOnly(True)
            self.refresh_button = QPushButton("Refresh Recommendations")
            self.refresh_button.clicked.connect(self.refresh)

            toolbar = QHBoxLayout()
            toolbar.addWidget(QLabel("Capital"))
            toolbar.addWidget(self.capital_input)
            toolbar.addWidget(self.refresh_button)

            layout = QVBoxLayout()
            layout.addLayout(toolbar)
            layout.addWidget(self.output)
            container = QWidget()
            container.setLayout(layout)
            self.setCentralWidget(container)
            self.setStyleSheet(
                """
                QMainWindow, QWidget { background: #090b10; color: #edf2f7; }
                QLineEdit, QTextEdit {
                    background: #111722; color: #edf2f7; border: 1px solid #263244;
                    border-radius: 6px; padding: 8px;
                }
                QPushButton {
                    background: #60a5fa; color: #06111f; border: 0; border-radius: 6px;
                    padding: 9px 12px; font-weight: 700;
                }
                QLabel { color: #93a4b8; }
                """
            )
            self.refresh()

        def refresh(self) -> None:
            self.refresh_button.setEnabled(False)
            self.output.setPlainText("Refreshing live recommendations...")
            try:
                payload = asyncio.run(_desktop_payload(Decimal(self.capital_input.text())))
                self.output.setPlainText(json.dumps(payload, indent=2))
            except Exception as exc:
                self.output.setPlainText(f"Refresh failed: {exc}")
            finally:
                self.refresh_button.setEnabled(True)

    app = QApplication([])
    window = TerminalWindow()
    window.show()
    return app.exec()


async def _desktop_payload(capital: Decimal) -> dict[str, object]:
    settings = load_settings()
    async with LiveOptionChainProvider(settings) as provider:
        service = RecommendationDashboardService(provider=provider)
        bundles = await service.recommendations(settings.dashboard_symbols, capital=capital)
    return {"recommendations": [bundle.as_dict() for bundle in bundles]}

