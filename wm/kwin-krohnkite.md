# KWin + Krohnkite (Day and Neutral Moss setups) - no layering, stays in Plasma

Install: System Settings > Window Management > KWin Scripts > Get New > "Krohnkite" (Plasma 6 build), enable it, log out/in.

Krohnkite settings (Configure on the script):
- Gaps: Screen 16 px, Tile 10 px
- Layouts on: Tile, Three Column, Monocle, Spread
- "Prevent minimized windows from tiling" on; float: krunner, plasmashell, steam, Picture-in-Picture
- Per-screen default layout (Krohnkite "Layouts per screen/desktop" field):
  - Day:          DP-2 = Tile (master 60%),   HDMI-A-2 = Three Column
  - Neutral Moss: DP-2 = Monocle,             HDMI-A-2 = Tile, widgets panel on left edge

Shortcuts (Krohnkite defaults): Meta+J/K focus, Meta+Shift+J/K move, Meta+T tile, Meta+M monocle, Meta+F float, Meta+\ next layout.

Panels:
- Day: floating top panel on DP-2 only (height 36, "Adaptive" opacity), app launcher left, task manager center, tray + clock right.
- Night (if you stay in Plasma instead of niri): same panel set to "Dodge windows" so the OLED never shows a static bar.
- Neutral Moss: floating bottom dock (icons only) on DP-2, a vertical widget column on the ultrawide.
