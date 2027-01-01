from pathlib import Path

screen = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/client/MfaScreen.java")
s = screen.read_text(encoding="utf-8")

# Expand the existing layout without changing packet handling, playback logic,
# IAM playlist calls, or the secret-slot server operation.
replacements = [
    ("int W = 340;", "int W = 390;"),
    ("Math.max(4, (this.height - 250) / 2)", "Math.max(4, (this.height - 270) / 2)"),
    ("x0 + i * 84, y0 + 6, 82, 20", "x0 + 7 + i * 96, y0 + 6, 94, 20"),
    ("new MfaList(this, this.minecraft, 200, 160, y0 + 30, y0 + 190)", "new MfaList(this, this.minecraft, 228, 172, y0 + 38, y0 + 210)"),
    ("list.setLeftPos(x0 + 6);", "list.setLeftPos(x0 + 8);"),
    (".bounds(x0 + 214, y0 + 30, 120, 20)", ".bounds(x0 + 246, y0 + 38, 136, 22)"),
    (".bounds(x0 + 214, y0 + 54, 120, 20)", ".bounds(x0 + 246, y0 + 64, 136, 22)"),
    ("new EditBox(this.font, x0 + 214, y0 + 80, 120, 18", "new EditBox(this.font, x0 + 246, y0 + 108, 136, 20"),
    (".bounds(x0 + 214, y0 + 104, 120, 20)", ".bounds(x0 + 246, y0 + 136, 136, 22)"),
    ("new EditBox(this.font, x0 + 214, y0 + 130, 120, 18", "new EditBox(this.font, x0 + 246, y0 + 162, 136, 20"),
    (".bounds(x0 + 214, y0 + 152, 120, 20)", ".bounds(x0 + 246, y0 + 186, 136, 22)"),
    (".bounds(x0 + 214, y0 + 130, 120, 20)", ".bounds(x0 + 246, y0 + 162, 136, 22)"),
    ("new EditBox(this.font, x0 + 214, y0 + 152, 120, 18", "new EditBox(this.font, x0 + 246, y0 + 186, 136, 20"),
    (".bounds(x0 + 214, y0 + 174, 120, 20)", ".bounds(x0 + 246, y0 + 210, 136, 22)"),
    (".bounds(x0 + 214, y0 + 176, 120, 20)", ".bounds(x0 + 246, y0 + 210, 136, 22)"),
    ("g.fill(x0, y0 - 2, x0 + W, y0 + 250, 0x50101018);", "g.fill(x0, y0 - 2, x0 + W, y0 + 270, 0x60101018);"),
    ("y0 + 250 - 12", "y0 + 270 - 14"),
    ("x0 + 8, y0 + 198", "x0 + 8, y0 + 238"),
    ("x0 + 214, y0 + 72", "x0 + 246, y0 + 96"),
    ("y0 + 238 && my <= y0 + 252", "y0 + 256 && my <= y0 + 272"),
]
for old, new in replacements:
    if old not in s:
        raise SystemExit("Expected GUI layout marker not found: " + old)
    s = s.replace(old, new)

# Give the list a clear framed area and distinguish the right-side controls.
old = """        g.fill(x0, y0 - 2, x0 + W, y0 + 270, 0x60101018);

        if (tab == 1 && playlistSel != null) {"""
new = """        g.fill(x0, y0 - 2, x0 + W, y0 + 270, 0x60101018);
        g.fill(x0 + 6, y0 + 32, x0 + 240, y0 + 214, 0x40101010);
        g.fill(x0 + 244, y0 + 32, x0 + 384, y0 + 260, 0x30101010);
        g.fill(x0 + 244, y0 + 100, x0 + 384, y0 + 102, 0x60808080);

        if (tab == 1 && playlistSel != null) {"""
if old not in s:
    raise SystemExit("Could not find render panel marker")
s = s.replace(old, new)

# Move the back hit area with the redesigned bottom edge.
s = s.replace("my >= y0 + 238 && my <= y0 + 252", "my >= y0 + 256 && my <= y0 + 272")

# Keep Minecraft's normal translucent world backdrop. The dirt texture that
# remains inside the list is handled separately by MfaList.renderBackground.
old_bg = "        g.fill(0, 0, this.width, this.height, 0xFF151922);"
new_bg = "        renderBackground(g);"
if old_bg in s:
    s = s.replace(old_bg, new_bg, 1)
elif new_bg not in s:
    raise SystemExit("MfaScreen background marker missing")

# AbstractSelectionList draws the tiled dirt texture in its own viewport.
# Disable only that list background; keep row text and selection rendering.
list_marker = """        public void reset() {
            this.clearEntries();"""
list_patch = """        @Override
        protected void renderBackground(GuiGraphics g) {
            // Transparent list viewport: do not paint Minecraft's tiled dirt texture.
        }

        public void reset() {
            this.clearEntries();"""
if list_marker not in s:
    raise SystemExit("MfaList reset marker missing")
s = s.replace(list_marker, list_patch, 1)

# Shift only the vertical scrollbar left by about 1.5 pause-button widths.
scrollbar_marker = """        public int getRowWidth() {
            return this.width - 12;
        }
"""
scrollbar_patch = scrollbar_marker + """
        @Override
        public int getScrollbarPosition() {
            return super.getScrollbarPosition() + 24;
        }
"""
if scrollbar_marker not in s:
    raise SystemExit("MfaList getRowWidth marker missing")
s = s.replace(scrollbar_marker, scrollbar_patch, 1)

screen.write_text(s, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / filename
    if path.exists():
        content = path.read_text(encoding="utf-8")
        note = (
            "\n\n## GUI layout refresh\n\n"
            "The main MFA screen receives a wider, roomier layout: wider playlist/file list, "
            "aligned right-side controls, larger tabs and clearer panel separation. "
            "Playback packets, IAM playlist integration and secret-slot behavior are unchanged. "
            "Runtime layout testing is still required at different GUI scales.\n"
        )
        if "## GUI layout refresh" not in content:
            path.write_text(content + note, encoding="utf-8")

print("Applied first-pass MFA GUI layout refresh")


# IAM playlist navigation and automatic asynchronous track loading.
# This code runs after the layout refresh so it patches the final MfaScreen.
import re
playlist_screen = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/client/MfaScreen.java")
ps = playlist_screen.read_text(encoding="utf-8")

if "private boolean waitingForPlaylistTracks" not in ps:
    marker = "    private int playlistWaitTicks = 0;"
    addition = marker + "\n    private boolean waitingForPlaylistTracks = false;\n    private int playlistTrackWaitTicks = 0;"
    if marker not in ps:
        raise SystemExit("Playlist wait field marker missing")
    ps = ps.replace(marker, addition, 1)

old_tab = """                tab = t;
                playlistSel = null;
                rebuild();"""
new_tab = """                tab = t;
                playlistSel = null;
                waitingForPlaylists = false;
                waitingForPlaylistTracks = false;
                rebuild();"""
if old_tab in ps:
    ps = ps.replace(old_tab, new_tab, 1)
elif new_tab not in ps:
    raise SystemExit("Tab switch marker missing")

if "private void requestPlaylistTracks(UUID id)" not in ps:
    marker = "    private void requestPlaylists() {"
    helper = """    private void requestPlaylistTracks(UUID id) {
        MusicSyncManager manager = MusicSyncManager.getInstance();
        // Force IAM to refresh this playlist's tracks and request them asynchronously.
        manager.reset();
        waitingForPlaylists = false;
        waitingForPlaylistTracks = true;
        playlistTrackWaitTicks = 0;
        status = "Загружаем треки плейлиста IAM...";
        manager.getMusics(id);
    }

    private void openPlaylist(UUID id) {
        if (id == null) return;
        playlistSel = id;
        requestPlaylistTracks(id);
        rebuild();
    }

"""
    if marker not in ps:
        raise SystemExit("requestPlaylists insertion marker missing")
    ps = ps.replace(marker, helper + marker, 1)

tick_pattern = r"    @Override\n    public void tick\(\) \{.*?\n    \}\n\n    private void rebuild\(\)"
tick_replacement = """    @Override
    public void tick() {
        super.tick();
        if (tab != 1) return;

        MusicSyncManager manager = MusicSyncManager.getInstance();
        if (playlistSel == null) {
            if (!waitingForPlaylists) return;
            playlistWaitTicks++;
            List<MusicPlayList> playlists = manager.getMyPlayList();
            if (playlists != null) {
                waitingForPlaylists = false;
                status = playlists.isEmpty() ? "В IAM пока нет плейлистов"
                        : "Плейлисты IAM загружены: " + playlists.size();
                reloadList();
            } else if (playlistWaitTicks > 200) {
                waitingForPlaylists = false;
                status = "Не удалось получить плейлисты IAM. Проверь подключение и IAM.";
            }
            return;
        }

        if (!waitingForPlaylistTracks) return;
        playlistTrackWaitTicks++;
        List<Music> tracks = manager.getMusics(playlistSel);
        if (tracks != null) {
            waitingForPlaylistTracks = false;
            status = tracks.isEmpty() ? "В этом плейлисте нет треков"
                    : "Треки плейлиста загружены: " + tracks.size();
            reloadList();
        } else if (playlistTrackWaitTicks > 200) {
            waitingForPlaylistTracks = false;
            status = "Не удалось получить треки плейлиста IAM. Нажми «Обновить» для повтора.";
        }
    }

    private void rebuild()"""
ps, tick_count = re.subn(tick_pattern, tick_replacement, ps, count=1, flags=re.S)
if tick_count != 1:
    raise SystemExit("Could not replace playlist asynchronous tick handler")

old_refresh = """                    if (tab == 1 && playlistSel == null) {
                        requestPlaylists();
                    } else {
                        reloadList();
                    }"""
new_refresh = """                    if (tab == 1 && playlistSel == null) {
                        requestPlaylists();
                    } else if (tab == 1 && playlistSel != null) {
                        requestPlaylistTracks(playlistSel);
                        reloadList();
                    } else {
                        reloadList();
                    }"""
if old_refresh in ps:
    ps = ps.replace(old_refresh, new_refresh, 1)
elif new_refresh not in ps:
    raise SystemExit("Refresh button handler marker missing")

old_play = """        } else {
            playlistSel = e.playlistUuid;
            rebuild();
        }"""
new_play = """        } else {
            openPlaylist(e.playlistUuid);
        }"""
if old_play in ps:
    ps = ps.replace(old_play, new_play, 1)
elif new_play not in ps:
    raise SystemExit("Playlist Play action marker missing")

old_tracks = """                List<Music> ms = MusicSyncManager.getInstance().getMusics(playlistSel);
                if (ms != null)
                    for (Music m : ms)
                        list.entries.add(new MfaList.Entry(list, new PlayRequestPacket((byte) 2, m.getUuid().toString(), 1f), null, m.getName()));"""
new_tracks = """                List<Music> ms = MusicSyncManager.getInstance().getMusics(playlistSel);
                if (ms != null) {
                    waitingForPlaylistTracks = false;
                    status = ms.isEmpty() ? "В этом плейлисте нет треков"
                            : "Треки плейлиста загружены: " + ms.size();
                    for (Music m : ms)
                        list.entries.add(new MfaList.Entry(list, new PlayRequestPacket((byte) 2, m.getUuid().toString(), 1f), null, m.getName()));
                }"""
if old_tracks in ps:
    ps = ps.replace(old_tracks, new_tracks, 1)
elif new_tracks not in ps:
    raise SystemExit("Playlist tracks rendering marker missing")

old_back = """            playlistSel = null;
            rebuild();
            return true;"""
new_back = """            playlistSel = null;
            waitingForPlaylistTracks = false;
            rebuild();
            return true;"""
if old_back in ps:
    ps = ps.replace(old_back, new_back, 1)
elif new_back not in ps:
    raise SystemExit("Playlist back-navigation marker missing")

old_click = """                if (l != null) {
                    for (MfaList.Entry e : l.entries) e.selected = false;
                    this.selected = true;
                    l.current = this;
                }
                return true;"""
new_click = """                if (l != null) {
                    if (this.playlistUuid != null) {
                        l.parent.openPlaylist(this.playlistUuid);
                        return true;
                    }
                    for (MfaList.Entry e : l.entries) e.selected = false;
                    this.selected = true;
                    l.current = this;
                }
                return true;"""
if old_click in ps:
    ps = ps.replace(old_click, new_click, 1)
elif new_click not in ps:
    raise SystemExit("Playlist row click marker missing")

playlist_screen.write_text(ps, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / filename
    if path.exists():
        content = path.read_text(encoding="utf-8")
        note = (
            "\n\n## IAM playlist navigation and automatic track loading\n\n"
            "A single click on an IAM playlist opens it directly. The client requests tracks automatically "
            "and waits for the asynchronous IAM response before filling the list; Play and Refresh are no "
            "longer required for normal navigation. Refresh remains available as a retry action. Runtime "
            "testing with populated and slow-loading playlists is required.\n"
        )
        if "## IAM playlist navigation and automatic track loading" not in content:
            path.write_text(content + note, encoding="utf-8")

print("Enabled direct playlist opening and automatic asynchronous track loading")
