from pathlib import Path

root = Path("extracted/mfa_work")
screen = root / "src/main/java/dev/arkadievka/musicforall/client/MfaScreen.java"
s = screen.read_text(encoding="utf-8")

# Display history newest-first without changing the saved JSON order or server data.
old = """        } else if (tab == 3) {
            if (d != null)
                for (LibrData.HistEntry h : d.history) {
                    String type = "file".equals(h.type) ? "файл" : "url".equals(h.type) ? "ссылка" : "IAM";
                    list.entries.add(new MfaList.Entry(list, null, null, h.name + " — " + h.by + " (" + type + ", " + DurationParser.fmt(h.durationMs) + ")", h));
                }
        }"""
new = """        } else if (tab == 3) {
            if (d != null)
                for (int i = d.history.size() - 1; i >= 0; i--) {
                    LibrData.HistEntry h = d.history.get(i);
                    String type = "file".equals(h.type) ? "файл" : "url".equals(h.type) ? "ссылка" : "IAM";
                    list.entries.add(new MfaList.Entry(list, null, null, h.name + " — " + h.by + " (" + type + ", " + DurationParser.fmt(h.durationMs) + ")", h));
                }
        }"""
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise SystemExit("History rendering block not found; refusing unsafe replacement")

# Remove the list widget's tiled dirt layer while retaining the world's normal
# translucent screen backdrop and all list rows/selection rendering.
ctor = """            super(mc, width, height, top, bottom, 18);
            this.parent = parent;"""
ctor_new = """            super(mc, width, height, top, bottom, 18);
            this.parent = parent;
            this.setRenderBackground(false);
            this.setRenderTopAndBottom(false);"""
if ctor in s:
    s = s.replace(ctor, ctor_new, 1)
elif "this.setRenderBackground(false);" not in s:
    raise SystemExit("MfaList constructor marker not found")

marker = """        @Override
        public int getRowWidth() {"""
patch = """        @Override
        protected void renderListBackground(GuiGraphics g) {
            // Keep the game world visible behind the list; no tiled dirt texture.
        }

        @Override
        public int getRowWidth() {"""
if marker in s:
    s = s.replace(marker, patch, 1)
elif "protected void renderListBackground(GuiGraphics g)" not in s:
    raise SystemExit("MfaList render insertion marker not found")

screen.write_text(s, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = root / filename
    if path.exists():
        text = path.read_text(encoding="utf-8")
        note = (
            "\n\n## GUI polish: history order and transparent list background\n\n"
            "The History tab displays the newest entries first without changing the persisted history order. "
            "The list's tiled dirt background and top/bottom gradient are disabled so the normal translucent "
            "world backdrop remains visible behind the list. Runtime testing at multiple GUI scales is required.\n"
        )
        if "## GUI polish: history order and transparent list background" not in text:
            path.write_text(text + note, encoding="utf-8")

print("Applied newest-first history and transparent list viewport")
