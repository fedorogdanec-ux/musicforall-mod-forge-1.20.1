from pathlib import Path

p = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/client/MfaScreen.java")
s = p.read_text(encoding="utf-8")

marker = """        public int getScrollbarPosition() {
            return super.getScrollbarPosition() + 42;
        }"""
if "public boolean mouseClicked(double mouseX, double mouseY, int button)" in s:
    print("Scrollbar hitbox patch already present")
elif marker not in s:
    raise SystemExit("Expected scrollbar position method not found; source left unchanged")
else:
    addition = marker + """

        @Override
        public boolean mouseClicked(double mouseX, double mouseY, int button) {
            int barX = this.getScrollbarPosition();
            // Expand the clickable strip without changing the drawn scrollbar position.
            if (mouseX >= barX - 5 && mouseX <= barX + 11) {
                return super.mouseClicked(barX + 2, mouseY, button);
            }
            return super.mouseClicked(mouseX, mouseY, button);
        }"""
    s = s.replace(marker, addition, 1)
    p.write_text(s, encoding="utf-8")
    print("Scrollbar hitbox widened to 16 px; visual position unchanged")
