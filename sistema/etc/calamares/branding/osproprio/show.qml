import QtQuick 2.15
import calamares.slideshow 1.0

Presentation {
    id: apresentacao
    Slide {
        Text {
            anchors.centerIn: parent
            width: parent.width * 0.8
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            font.pixelSize: 20
            text: "Instalando o OS Próprio.\n\nPara jogar no estilo do SteamOS, escolha “Modo Jogo” na tela de entrada."
        }
    }
    function onActivate() { }
    function onLeave() { }
}
