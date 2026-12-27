// Lista das etapas, à esquerda. Também conta à Sofia em que etapa a pessoa está.
import QtQuick
import QtQuick.Layouts
import io.calamares.ui 1.0
import io.calamares.core 1.0

Rectangle {
    id: lateral
    width: 200
    height: parent ? parent.height : 600
    color: Branding.styleString(Branding.SidebarBackground)

    // instalar-osproprio liga QML_XHR_ALLOW_FILE_WRITE para isto funcionar
    function contar() {
        var pedido = new XMLHttpRequest()
        pedido.open("PUT", "file:///run/osproprio-instalador")
        pedido.send(String(ViewManager.currentStepIndex))
    }
    Component.onCompleted: contar()
    Connections {
        target: ViewManager
        function onCurrentStepChanged() { lateral.contar() }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0
        Image {
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 16
            Layout.bottomMargin: 16
            Layout.preferredWidth: 80
            Layout.preferredHeight: 80
            source: "file:/" + Branding.imagePath(Branding.ProductLogo)
            sourceSize.width: 160
        }
        Repeater {
            model: ViewManager
            Rectangle {
                required property int index
                required property string display
                property bool atual: index === ViewManager.currentStepIndex
                Layout.fillWidth: true
                Layout.leftMargin: 8
                Layout.rightMargin: 8
                implicitHeight: 36
                radius: 8
                color: atual ? Branding.styleString(Branding.SidebarBackgroundCurrent) : "transparent"
                Text {
                    anchors { verticalCenter: parent.verticalCenter; left: parent.left; leftMargin: 14 }
                    text: parent.display
                    color: Branding.styleString(Branding.SidebarText)
                    font.weight: parent.atual ? Font.DemiBold : Font.Normal
                }
            }
        }
        Item { Layout.fillHeight: true }
    }
}
