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
