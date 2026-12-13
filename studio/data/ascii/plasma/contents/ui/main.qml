// ASCII Live wallpaper: hosts Rice Studio's ASCII engine (contents/engine/index.html) in a web view,
// or plays a video file as is. Rice Studio writes these settings; the wallpaper dialog can change them too.
import QtQuick
import QtQuick.Window
import QtWebEngine
import QtMultimedia
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root
    readonly property var cfg: root.configuration
    readonly property string mode: cfg.Mode || "scene"

    function engineUrl() {
        var q = "?hud=0&fps=" + cfg.Fps + "&color=" + encodeURIComponent(cfg.Color || "source");
        if (mode === "anim" && cfg.Anim)
            q += "&anim=" + encodeURIComponent(cfg.Anim);      // character size follows the conversion
        else
            q += "&scene=" + encodeURIComponent(cfg.Scene || "eye") + "&size=" + cfg.FontSize + "&auto=" + cfg.AutoCycle;
        if (cfg.Audio)
            q += "&audio=1";
        return Qt.resolvedUrl("../engine/index.html") + q;
    }

    Rectangle { anchors.fill: parent; color: "black" }

    WebEngineView {
        id: web
        anchors.fill: parent
        visible: root.mode !== "video"
        backgroundColor: "black"
        url: root.mode !== "video" ? root.engineUrl() : "about:blank"
        settings.localContentCanAccessFileUrls: true
        settings.playbackRequiresUserGesture: false
        settings.showScrollBars: false
    }
    // "React to sound" listens to the default audio input. Qt 6.8+ and older Qt name the request differently.
    Connections {
        target: web
        ignoreUnknownSignals: true
        function onPermissionRequested(permission) { permission.grant(); }
        function onFeaturePermissionRequested(securityOrigin, feature) { web.grantFeaturePermission(securityOrigin, feature, true); }
    }

    // ---- pointer -------------------------------------------------------------------------------
    // Plasma's desktop layer (icons, selection, menus) sits above the wallpaper and takes the mouse,
    // so the web page never sees it. Hover is delivered to every ancestor of the hovered item, so a
    // HoverHandler on the window's root item sees the pointer without taking it from the desktop.
    // Clicks are watched by a passive PointHandler on a transparent item on top; the desktop still
    // gets them too. Positions are sent to the page at most once per frame.
    property point pointerPos: Qt.point(0, 0)
    readonly property bool reactive: root.mode !== "video"

    HoverHandler {
        parent: root.Window.contentItem || root
        enabled: root.reactive
        onPointChanged: {
            root.pointerPos = root.mapFromItem(parent, point.position.x, point.position.y);
            if (!pointerSend.running) pointerSend.start();
        }
        onHoveredChanged: web.runJavaScript("window.riceHover && riceHover(" + hovered + ")")
    }
    Item {
        id: clickWatch
        parent: root.Window.contentItem || root
        anchors.fill: parent
        z: 1000000
        enabled: root.reactive
        PointHandler {
            acceptedButtons: Qt.LeftButton
            onActiveChanged: if (active) {
                var p = root.mapFromItem(clickWatch, point.position.x, point.position.y);
                web.runJavaScript("window.riceClick && riceClick(" + p.x + "," + p.y + ")");
            }
        }
    }
    Timer {
        id: pointerSend
        interval: 16
        onTriggered: {
            web.runJavaScript("window.ricePointer && ricePointer(" + root.pointerPos.x + "," + root.pointerPos.y + ")");
        }
    }

    MediaPlayer {
        id: player
        source: root.mode === "video" && root.cfg.Video ? "file://" + root.cfg.Video : ""
        loops: MediaPlayer.Infinite
        videoOutput: video
        audioOutput: AudioOutput { muted: true }
        onSourceChanged: if (source != "") play()
        Component.onCompleted: if (source != "") play()
    }
    VideoOutput {
        id: video
        anchors.fill: parent
        visible: root.mode === "video"
        fillMode: VideoOutput.PreserveAspectCrop
    }
}
