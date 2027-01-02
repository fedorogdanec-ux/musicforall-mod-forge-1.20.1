from pathlib import Path

p = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/client/MfaScreen.java")
s = p.read_text(encoding="utf-8")

marker = """        public int getScrollbarPosition() {
            return super.getScrollbarPosition() + 42;
        }"""
if marker not in s and "public boolean mouseClicked(double mouseX, double mouseY, int button)" not in s:
    raise SystemExit("Expected scrollbar position method not found; source left unchanged")

click_method = """        
        @Override
        public boolean mouseClicked(double mouseX, double mouseY, int button) {
            int barX = this.getScrollbarPosition();
            // Route clicks from the wider invisible strip to the actual scrollbar.
            if (mouseX >= barX - 5 && mouseX <= barX + 11) {
                return super.mouseClicked(barX + 2, mouseY, button);
            }
            return super.mouseClicked(mouseX, mouseY, button);
        }"""

over_method = """
        @Override
        public boolean isMouseOver(double mouseX, double mouseY) {
            int barX = this.getScrollbarPosition();
            boolean overExpandedScrollbar = mouseX >= barX - 5 && mouseX <= barX + 11
                    && mouseY >= this.getY() && mouseY <= this.getY() + this.getHeight();
            return super.isMouseOver(mouseX, mouseY) || overExpandedScrollbar;
        }
"""

if "public boolean mouseClicked(double mouseX, double mouseY, int button)" not in s:
    s = s.replace(marker, marker + click_method, 1)

if "public boolean isMouseOver(double mouseX, double mouseY)" not in s:
    anchor = """            return super.mouseClicked(mouseX, mouseY, button);
        }"""
    if anchor not in s:
        raise SystemExit("Expected mouseClicked patch anchor not found")
    s = s.replace(anchor, anchor + over_method, 1)

p.write_text(s, encoding="utf-8")
print("Expanded scrollbar hitbox and list mouse-over bounds; visual scrollbar and row width unchanged")
