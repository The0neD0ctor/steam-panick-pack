from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QScrollArea
from theme import T, S, qss, PLAY_QSS, MONO


class AgreementScreen(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Пользовательское соглашение")
        self.setStyleSheet(qss())
        self.setMinimumSize(S(500), S(400))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(S(20), S(20), S(20), S(20))

        title = QLabel("Пользовательское соглашение SteamPanick")
        title.setStyleSheet(
            f"color: {T['text']}; font-family: '{MONO}'; "
            f"font-size: {S(16)}px; font-weight: bold; margin-bottom: {S(15)}px;")

        text = QLabel(
            "Вы принимаете условия использования панели оператора.\n\n"
            "Протокол представителя доступа будет добавлен в следующей версии.\n\n"
            "[Здесь длинный текст соглашения...]")
        text.setWordWrap(True)
        text.setStyleSheet(
            f"color: {T['dim']}; font-family: '{MONO}'; font-size: {S(12)}px;")

        btn = QPushButton("Я согласен")
        btn.setStyleSheet(PLAY_QSS)
        btn.setFixedHeight(S(40))
        btn.clicked.connect(self.accept)

        layout.addWidget(title)
        layout.addWidget(text)
        layout.addStretch()
        layout.addWidget(btn)


class GuideDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Гайд по панели")
        self.setStyleSheet(qss())
        self.setMinimumSize(S(400), S(300))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(S(20), S(20), S(20), S(20))

        lbl = QLabel(
            "Добро пожаловать в SteamPanick!\n\n"
            "Это ваша панель оператора. Здесь вы можете:\n"
            "• Управлять серверами\n"
            "• Просматривать статус синхронизации\n"
            "• Запускать игру с кастомными скинами")
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            f"color: {T['text']}; font-family: '{MONO}'; "
            f"font-size: {S(13)}px; margin-bottom: {S(15)}px;")

        btn = QPushButton("Понятно, начать работу")
        btn.setStyleSheet(PLAY_QSS)
        btn.setFixedHeight(S(40))
        btn.clicked.connect(self.accept)

        layout.addWidget(lbl)
        layout.addWidget(btn)
