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
            q += "&anim=" + encodeURIComponent(cfg.Anim);      // with the size of its characters: …/anim.js#size=10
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
    // so the web page never sees it. Hover travels from the item under the pointer towards the
    // window's root and stops at the first item that accepts it. With desktop icons that is the icon
    // view's own MouseArea; without them it gets as far as the root. A HoverHandler on each of the
    // two sees every move and takes nothing from the desktop. (One on an item of our own on top would
    // work as well, but then the icons no longer light up.)
    // Clicks are watched by a passive PointHandler on a transparent item on top; the desktop still
    // gets them too. Positions are sent to the page at most once per frame.
    property point pointerPos: Qt.point(0, 0)
    readonly property bool reactive: root.mode !== "video"
    readonly property bool pointerInside: windowHover.hovered || iconHover.hovered
    property Item iconArea: null        // becomes null again when Plasma rebuilds the icon view

    onPointerInsideChanged: web.runJavaScript("window.riceHover && riceHover(" + pointerInside + ")")

    function pointerMoved(item, pos) {
        root.pointerPos = root.mapFromItem(item, pos.x, pos.y);
        if (!pointerSend.running) pointerSend.start();
    }
    function findIconArea(item) {
        for (var i = 0; i < item.children.length; i++) {
            var child = item.children[i];
            if (child.hoverEnabled === true && child.containsMouse !== undefined
                    && child.width > root.width / 2 && child.height > root.height / 2)
                return child;
            var found = findIconArea(child);
            if (found) return found;
        }
        return null;
    }
    Timer {
        // The icon view loads after the wallpaper, and changing the desktop layout replaces it.
        interval: 2000
        repeat: true
        triggeredOnStart: true
        running: root.reactive && root.iconArea === null && root.Window.contentItem !== null
        onTriggered: root.iconArea = root.findIconArea(root.Window.contentItem)
    }
    HoverHandler {
        id: windowHover
        parent: root.Window.contentItem || root
        enabled: root.reactive
        onPointChanged: root.pointerMoved(parent, point.position)
    }
    HoverHandler {
        id: iconHover
        parent: root.iconArea || root
        enabled: root.reactive && root.iconArea !== null
        onPointChanged: root.pointerMoved(parent, point.position)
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
