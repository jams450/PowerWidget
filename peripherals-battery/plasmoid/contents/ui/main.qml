import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    // Reader script: absolute path from the widget settings, or the "batt"
    // command from PATH when the setting is empty.
    readonly property string configuredScript: String(Plasmoid.configuration.scriptPath || "")
    readonly property string readerCommand: configuredScript.length > 0
        ? "'" + configuredScript.replace(/'/g, "'\\''") + "'"
        : "batt"
    readonly property string command: readerCommand + " --json"
    readonly property int refreshInterval: 60000

    property var keyboard: null
    property var peripherals: []
    property string failure: ""

    function percentLabel(percent) {
        if (percent === null || percent === undefined) {
            return "—"
        }
        return percent + "%"
    }

    function keyboardPercent() {
        if (!root.keyboard) {
            return "—"
        }
        return root.percentLabel(root.keyboard.percent)
    }

    function keyboardLine() {
        if (!root.keyboard) {
            return "Keyboard: —"
        }
        if (root.keyboard.error) {
            return "Keyboard: " + root.keyboard.error
        }
        const state = root.keyboard.online ? "online" : "sleeping/off"
        return "Keyboard: " + root.keyboardPercent() + " (" + state + ")"
    }

    function mouseDevice() {
        return root.peripherals.length > 0 ? root.peripherals[0] : null
    }

    function mousePercent() {
        const device = root.mouseDevice()
        if (!device) {
            return "—"
        }
        return root.percentLabel(device.percent)
    }

    function mouseLine() {
        const device = root.mouseDevice()
        if (!device) {
            return "No peripheral battery exposed by the kernel"
        }
        let line = device.label + ": " + root.percentLabel(device.percent)
        if (device.voltage !== null && device.voltage !== undefined) {
            line += "  " + device.voltage.toFixed(3) + " V"
        }
        if (device.status) {
            line += "  " + device.status
        }
        return line
    }

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: [root.command]
        interval: root.refreshInterval
        onNewData: (source, data) => {
            const exitCode = data["exit code"]
            if (exitCode !== 0) {
                root.failure = data.stderr || ("reader exited with code " + exitCode)
                return
            }
            try {
                const parsed = JSON.parse(data.stdout)
                root.keyboard = parsed.keyboard
                root.peripherals = parsed.peripherals || []
                root.failure = ""
            } catch (error) {
                root.failure = "invalid reader output: " + error
            }
        }
    }

    toolTipMainText: "Peripheral batteries"
    toolTipSubText: {
        const lines = [root.keyboardLine(), root.mouseLine()]
        if (root.failure) {
            lines.push(root.failure)
        }
        return lines.join("\n")
    }

    compactRepresentation: MouseArea {
        id: compact
        Layout.minimumWidth: compactRow.implicitWidth + Kirigami.Units.smallSpacing * 2
        Layout.minimumHeight: compactRow.implicitHeight
        acceptedButtons: Qt.LeftButton
        onClicked: root.expanded = !root.expanded

        RowLayout {
            id: compactRow
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing / 2

            Kirigami.Icon {
                source: "input-keyboard"
                implicitWidth: Kirigami.Units.iconSizes.small
                implicitHeight: Kirigami.Units.iconSizes.small
            }
            Text {
                text: root.keyboardPercent()
                color: Kirigami.Theme.textColor
                font: Kirigami.Theme.smallFont
            }
            Kirigami.Icon {
                source: "input-mouse"
                implicitWidth: Kirigami.Units.iconSizes.small
                implicitHeight: Kirigami.Units.iconSizes.small
            }
            Text {
                text: root.mousePercent()
                color: Kirigami.Theme.textColor
                font: Kirigami.Theme.smallFont
            }
        }
    }

    fullRepresentation: ColumnLayout {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 16
        Layout.preferredHeight: implicitHeight
        spacing: Kirigami.Units.smallSpacing

        PlasmaComponents.Label {
            Layout.fillWidth: true
            font.bold: true
            text: "Peripheral batteries"
        }
        PlasmaComponents.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: root.keyboardLine()
        }
        PlasmaComponents.Label {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: root.mouseLine()
        }
        PlasmaComponents.Label {
            Layout.fillWidth: true
            visible: root.failure.length > 0
            wrapMode: Text.Wrap
            text: root.failure
        }
        PlasmaComponents.Label {
            Layout.fillWidth: true
            opacity: 0.7
            font: Kirigami.Theme.smallFont
            text: "Refreshes every " + Math.round(root.refreshInterval / 1000) + " s"
        }
    }
}
