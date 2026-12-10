import updater
import sys
from PyQt6.QtWidgets import QApplication, QDialog
from PyQt6.QtCore import QSettings, QTimer
from launcher import Launcher
from dialogs import AgreementScreen, GuideDialog
import sound

def log(msg):
    # Выводим в консоль (для отладки) и можно дублировать в GUI позже
    print(f"[LAUNCHER] {msg}")
    # Если у тебя есть текстовое поле в окне для логов, сюда можно добавить:
    # if hasattr(win, 'log_text'): win.log_text.append(msg)

# ... далее твой код ...
updater.check_update(log)


def main():
   
    app = QApplication(sys.argv)
    app.setApplicationName("SteamPanick")
    app.setOrganizationName("PanickPanel")

    # Соглашение — один раз
    settings = QSettings("PanickPanel", "agreement")
    agreed = settings.value("agreement_accepted_v1", False, type=bool)

    if not agreed:
        dlg = AgreementScreen()
        if dlg.exec() == QDialog.DialogCode.Accepted:
            settings.setValue("agreement_accepted_v1", True)
        else:
            sys.exit(0)

    win = Launcher()
    win.show()

    # Гайд при первом запуске — тоже один раз
    guide_settings = QSettings("PanickPanel", "first_run")
    if not guide_settings.value("shown", False, type=bool):
        guide = GuideDialog(win)
        guide.exec()
        guide_settings.setValue("shown", True)

    sys.exit(app.exec())

if __name__ == "__main__":
    main()
