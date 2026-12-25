// Barra de menus no topo e dock flutuante embaixo.
var barra = new Panel
barra.location = "top"
barra.height = 30
barra.floating = false
barra.hiding = "none"
var menu = barra.addWidget("org.kde.plasma.kickoff")
menu.currentConfigGroup = ["General"]
menu.writeConfig("icon", "osproprio")
menu.currentConfigGroup = ["Shortcuts"]
menu.writeConfig("global", "Alt+F1")
barra.addWidget("org.kde.plasma.appmenu")
barra.addWidget("org.kde.plasma.panelspacer")
barra.addWidget("org.kde.plasma.systemtray")
var relogio = barra.addWidget("org.kde.plasma.digitalclock")
relogio.currentConfigGroup = ["Appearance"]
relogio.writeConfig("dateDisplayFormat", "BesideTime")
relogio.writeConfig("dateFormat", "custom")
relogio.writeConfig("customDateFormat", "ddd d MMM")
relogio.writeConfig("autoFontAndSize", false)
relogio.writeConfig("fontFamily", "Inter")
relogio.writeConfig("fontSize", 10)

var dock = new Panel
dock.location = "bottom"
dock.height = 64
dock.floating = true
dock.alignment = "center"
dock.lengthMode = "fit"
dock.hiding = "dodgewindows"
var tarefas = dock.addWidget("org.kde.plasma.icontasks")
tarefas.currentConfigGroup = ["General"]
tarefas.writeConfig("launchers", [
  "applications:org.kde.dolphin.desktop",
  "applications:firefox-esr.desktop",
  "applications:thunderbird.desktop",
  "applications:libreoffice-writer.desktop",
  "applications:libreoffice-calc.desktop",
  "applications:steam.desktop",
  "applications:net.lutris.Lutris.desktop",
  "applications:org.kde.discover.desktop",
  "applications:systemsettings.desktop"
])
dock.addWidget("org.kde.plasma.trash")

var areas = desktops()
for (var i = 0; i < areas.length; i++) {
  areas[i].wallpaperPlugin = "org.kde.image"
  areas[i].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"]
  areas[i].writeConfig("Image", "file:///usr/share/wallpapers/OSProprio/")
}
