import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import org.kde.layershell as Camada

Window {
    id: janela
    property bool escuro: Application.styleHints.colorScheme === Qt.Dark
    property color tinta: escuro ? "#f5f5f7" : "#1d1d1f"
    property color apagada: escuro ? "#a1a1a6" : "#6e6e73"
    property bool ocupada: ["ouvindo", "pensando", "falando"].includes(eu.estado)
    title: eu.chamado
    width: 400
    height: Math.min(cartao.implicitHeight + 20, 700)
    color: "transparent"
    visible: false
    flags: Qt.FramelessWindowHint

    Camada.Window.scope: "assistente"
    // Na recepção ela fica ao lado e reserva espaço, para não cobrir o instalador
    Camada.Window.layer: eu.recebendo ? Camada.Window.LayerTop : Camada.Window.LayerOverlay
    Camada.Window.anchors: eu.recebendo ? Camada.Window.AnchorRight : Camada.Window.AnchorTop | Camada.Window.AnchorRight
    Camada.Window.exclusionZone: eu.recebendo ? width : 0
    Camada.Window.keyboardInteractivity: Camada.Window.KeyboardInteractivityOnDemand

    Connections {
        target: eu
        function onMostrar(sim) { janela.visible = sim; if (sim) sumir.stop() }
        function onNivel_mudou(v) { bola.nivel = v }
    }
    onOcupadaChanged: ocupada ? sumir.stop() : sumir.restart()
    Timer {
        id: sumir
        interval: 12000
        onTriggered: if (eu.estado === "parado" && !campo.activeFocus && !sobre.hovered) janela.visible = false
                     else if (eu.estado === "parado") restart()
    }

    component Botao: Button {
        id: b
        property bool forte: false
        padding: 9
        leftPadding: 18
        rightPadding: 18
        font.pixelSize: 14
        font.weight: Font.Medium
        contentItem: Text {
            text: b.text
            font: b.font
            color: b.forte ? "white" : janela.tinta
            horizontalAlignment: Text.AlignHCenter
        }
        background: Rectangle {
            radius: height / 2
            color: b.forte ? "#0a7aff" : (janela.escuro ? "#48484a" : "#e5e5ea")
            opacity: b.down ? 0.7 : 1
            border.width: b.visualFocus ? 2 : 0
            border.color: janela.tinta
        }
    }

    Rectangle {
        id: cartao
        anchors { fill: parent; margins: 10 }
        implicitHeight: coluna.implicitHeight + 36
        radius: 22
        color: janela.escuro ? "#f21c1c1e" : "#f5fbfbfd"
        border.color: janela.escuro ? "#3a3a3c" : "#d2d2d7"
        HoverHandler { id: sobre }
        Shortcut { sequence: "Esc"; onActivated: eu.fechar() }

        ColumnLayout {
            id: coluna
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
            spacing: 12

            RowLayout {
                spacing: 14
                Item {
                    id: bola
                    property real nivel: 0
                    implicitWidth: 52
                    implicitHeight: 52
                    Rectangle {
                        anchors.centerIn: parent
                        width: 44 + (eu.estado === "ouvindo" ? 8 * Math.min(1, bola.nivel * 2) : 0)
                        height: width
                        radius: width / 2
                        rotation: 30
                        gradient: Gradient {
                            GradientStop { position: 0; color: "#5ac8fa" }
                            GradientStop { position: 0.55; color: "#0a7aff" }
                            GradientStop { position: 1; color: "#7d5cff" }
                        }
                        Behavior on width { NumberAnimation { duration: 90 } }
                        SequentialAnimation on opacity {
                            running: eu.estado === "pensando" || eu.estado === "falando"
                            loops: Animation.Infinite
                            alwaysRunToEnd: true
                            NumberAnimation { to: 0.55; duration: 600; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 1; duration: 600; easing.type: Easing.InOutSine }
                        }
                    }
                    TapHandler { onTapped: eu.acionar() }
                    Accessible.role: Accessible.Button
                    Accessible.name: janela.ocupada ? "Parar" : "Falar"
                }
                ColumnLayout {
                    spacing: 1
                    Text {
                        text: eu.chamado
                        color: janela.tinta
                        font { pixelSize: 17; weight: Font.DemiBold }
                    }
                    Text {
                        text: ({ "ouvindo": "Ouvindo…", "pensando": "Pensando…", "falando": "Falando…",
                                 "sem-cerebro": "Falta um passo" })[eu.estado]
                              || (eu.assistindo ? "Assistindo junto" : "Toque na bola para falar")
                        color: janela.apagada
                        font.pixelSize: 13
                    }
                }
                Item { Layout.fillWidth: true }
                Botao { text: "✕"; leftPadding: 12; rightPadding: 12; Accessible.name: "Fechar"; onClicked: eu.fechar() }
            }

            Text {
                visible: text !== ""
                text: eu.pergunta
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                color: janela.apagada
                font.pixelSize: 14
                maximumLineCount: 4
                elide: Text.ElideRight
            }
            ScrollView {
                visible: eu.resposta !== ""
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(resposta.implicitHeight, 360)
                contentWidth: availableWidth
                Text {
                    id: resposta
                    width: parent.width
                    text: eu.resposta
                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                    color: janela.tinta
                    font.pixelSize: 16
                    lineHeight: 1.2
                }
            }

            Text {
                visible: eu.estado === "sem-cerebro"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: janela.tinta
                font.pixelSize: 15
                text: "Para conversar, preciso baixar o modelo de inteligência uma única vez: 3,4 GB. Depois disso tudo funciona neste computador, de graça e sem enviar nada para fora."
            }
            Botao {
                visible: eu.estado === "sem-cerebro"
                forte: true
                text: "Baixar agora"
                onClicked: eu.baixar()
            }
            RowLayout {
                visible: eu.baixando
                spacing: 12
                Text { text: "Baixando"; color: janela.apagada; font.pixelSize: 13 }
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 6
                    radius: 3
                    color: janela.escuro ? "#48484a" : "#e5e5ea"
                    Rectangle { width: parent.width * eu.progresso; height: 6; radius: 3; color: "#0a7aff" }
                }
                Text { text: Math.floor(eu.progresso * 100) + "%"; color: janela.apagada; font.pixelSize: 13 }
                Botao { text: "Parar"; onClicked: eu.cancelar_download() }
            }

            Flow {
                visible: eu.opcoes.length > 0
                Layout.fillWidth: true
                spacing: 10
                Repeater {
                    model: eu.opcoes
                    Botao {
                        required property string modelData
                        required property int index
                        text: modelData
                        forte: index === 0
                        onClicked: eu.escolher(modelData)
                    }
                }
            }

            TextField {
                id: campo
                visible: eu.estado !== "sem-cerebro" && (!eu.baixando || eu.recebendo)
                Layout.fillWidth: true
                placeholderText: "Ou escreva aqui"
                placeholderTextColor: janela.apagada
                color: janela.tinta
                font.pixelSize: 14
                padding: 10
                leftPadding: 16
                background: Rectangle {
                    radius: height / 2
                    color: janela.escuro ? "#2c2c2e" : "#ffffff"
                    border.color: campo.activeFocus ? "#0a7aff" : (janela.escuro ? "#48484a" : "#d2d2d7")
                }
                onAccepted: { eu.perguntar(text); clear() }
            }
        }
    }
}
