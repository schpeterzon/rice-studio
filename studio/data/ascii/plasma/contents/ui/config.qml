import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    id: page
    property string cfg_Mode
    property string cfg_Scene
    property string cfg_Anim
    property string cfg_Video
    property string cfg_Color
    property int cfg_FontSize
    property int cfg_AutoCycle
    property int cfg_Fps
    property bool cfg_Audio

    readonly property var scenes: ["eye", "valley", "rain", "plasma", "warp", "tide", "ember", "field", "lake", "aurora", "pines", "meadow", "ocean", "dunes", "snowfall"]
    readonly property var colors: ["source", "green", "amber", "ice", "mono", "sunset"]

    QQC2.ComboBox {
        Kirigami.FormData.label: "Show:"
        model: ["A scene", "A converted picture/video", "A video file as is"]
        currentIndex: ["scene", "anim", "video"].indexOf(page.cfg_Mode)
        onActivated: page.cfg_Mode = ["scene", "anim", "video"][currentIndex]
    }
    QQC2.ComboBox {
        Kirigami.FormData.label: "Scene:"
        visible: page.cfg_Mode === "scene"
        model: page.scenes
        currentIndex: page.scenes.indexOf(page.cfg_Scene)
        onActivated: page.cfg_Scene = page.scenes[currentIndex]
    }
    QQC2.TextField {
        Kirigami.FormData.label: "Converted file (anim.js):"
        visible: page.cfg_Mode === "anim"
        text: page.cfg_Anim.split("#size=")[0]
        onTextEdited: page.cfg_Anim = text + "#size=" + animSize.value
    }
    QQC2.SpinBox {
        id: animSize
        Kirigami.FormData.label: "Character size:"
        visible: page.cfg_Mode === "anim"
        from: 4; to: 40
        value: parseInt(page.cfg_Anim.split("#size=")[1]) || 10
        onValueModified: page.cfg_Anim = page.cfg_Anim.split("#size=")[0] + "#size=" + value
    }
    QQC2.ComboBox {
        Kirigami.FormData.label: "Colours:"
        visible: page.cfg_Mode === "anim"
        model: page.colors
        currentIndex: page.colors.indexOf(page.cfg_Color)
        onActivated: page.cfg_Color = page.colors[currentIndex]
    }
    QQC2.TextField {
        Kirigami.FormData.label: "Video file:"
        visible: page.cfg_Mode === "video"
        text: page.cfg_Video
        onTextEdited: page.cfg_Video = text
    }
    QQC2.SpinBox {
        Kirigami.FormData.label: "Character size:"
        visible: page.cfg_Mode === "scene"
        from: 8; to: 40
        value: page.cfg_FontSize
        onValueModified: page.cfg_FontSize = value
    }
    QQC2.SpinBox {
        Kirigami.FormData.label: "Change scene every (s, 0 = never):"
        visible: page.cfg_Mode === "scene"
        from: 0; to: 3600; stepSize: 30
        value: page.cfg_AutoCycle
        onValueModified: page.cfg_AutoCycle = value
    }
    QQC2.SpinBox {
        Kirigami.FormData.label: "Frames per second:"
        visible: page.cfg_Mode !== "video"
        from: 10; to: 60; stepSize: 5
        value: page.cfg_Fps
        onValueModified: page.cfg_Fps = value
    }
    QQC2.CheckBox {
        Kirigami.FormData.label: "React to sound:"
        visible: page.cfg_Mode !== "video"
        checked: page.cfg_Audio
        onToggled: page.cfg_Audio = checked
    }
    QQC2.Label {
        text: "Rice Studio → Live wallpaper has previews and converts pictures and videos."
        opacity: 0.7
    }
}
