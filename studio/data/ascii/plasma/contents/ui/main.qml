// ASCII Live wallpaper: hosts Rice Studio's ASCII engine (contents/engine/index.html) in a web view,
// or plays a video file as is. Rice Studio writes these settings; the wallpaper dialog can change them too.
import QtQuick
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
