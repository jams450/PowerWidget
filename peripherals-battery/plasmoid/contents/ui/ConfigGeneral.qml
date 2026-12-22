import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kcmutils as KCM

KCM.SimpleKCM {
    id: page

    property alias cfg_scriptPath: scriptPathField.text

    Kirigami.FormLayout {
        QQC2.TextField {
            id: scriptPathField
            Kirigami.FormData.label: "Reader script:"
            placeholderText: "batt"
            Layout.minimumWidth: Kirigami.Units.gridUnit * 18
        }
        QQC2.Label {
            Layout.maximumWidth: Kirigami.Units.gridUnit * 18
            wrapMode: Text.Wrap
            font: Kirigami.Theme.smallFont
            text: "Absolute path to batt.py. Leave empty to run \"batt\" from PATH, for example a symlink in ~/.local/bin."
        }
    }
}
