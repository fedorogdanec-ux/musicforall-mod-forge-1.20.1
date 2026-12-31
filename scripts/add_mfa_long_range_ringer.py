from pathlib import Path
import re

root = Path("extracted/mfa_work")
java = root / "src/main/java/dev/arkadievka/musicforall"
server = java / "server"
server.mkdir(parents=True, exist_ok=True)

# MFA playback gets a larger listening radius without raising IAM's audio gain.
ringer = server / "MfaLongRangeBoomboxEntityRinger.java"
ringer.write_text("""package dev.arkadievka.musicforall.server;

import dev.felnull.imp.item.BoomboxEntityRinger;
import dev.felnull.imp.server.music.ringer.IBoomboxRinger;
import net.minecraft.world.entity.Entity;

import java.util.UUID;

public final class MfaLongRangeBoomboxEntityRinger extends BoomboxEntityRinger implements IBoomboxRinger {
    public static final float RANGE_BLOCKS = 1024.0F;

    public MfaLongRangeBoomboxEntityRinger(Entity entity, UUID uuid) {
        super(entity, uuid);
    }

    @Override
    public float getRingerRange() {
        return RANGE_BLOCKS;
    }
}
""", encoding="utf-8")

pm = server / "PlaybackManager.java"
s = pm.read_text(encoding="utf-8")
pattern = r"new (?:dev\.felnull\.imp\.item\.)?BoomboxEntityRinger\("
count = len(re.findall(pattern, s))
if count == 0:
    raise SystemExit("Native IAM ringer constructor marker missing; refusing to build without applying MFA range")
s = re.sub(pattern, "new MfaLongRangeBoomboxEntityRinger(", s)

# Existing IAM ringer instances may already be registered under the stable UUID.
# Replace the map entry before restarting so IAM rebuilds its player state using
# the MFA subclass rather than restarting an older native ringer.
s, restart_count = re.subn(
    r"(?m)^([ \t]*)manager\.restartRinger\(([^\n]+), ringerId\);",
    lambda m: (
        m.group(1) + "manager.getMusicRing(" + m.group(2) + ").getRingers().put(ringerId, "
        + "new MfaLongRangeBoomboxEntityRinger(p, ringerId));\n"
        + m.group(0)
    ),
    s
)
if restart_count == 0:
    raise SystemExit("No IAM ringer restart sites found; refusing to leave old native ringers active")
pm.write_text(s, encoding="utf-8")

# AbstractSelectionList paints the dirt texture in renderListBackground,
# not renderBackground. Override the actual list-viewport hook.
screen = java / "client/MfaScreen.java"
gui = screen.read_text(encoding="utf-8")
old_list_bg = """        @Override
        protected void renderBackground(GuiGraphics g) {
            // Transparent list viewport: do not paint Minecraft's tiled dirt texture.
        }"""
new_list_bg = """        @Override
        protected void renderBackground(GuiGraphics g) {
            // Transparent list viewport: do not paint Minecraft's tiled dirt texture.
        }"""
if old_list_bg in gui:
    gui = gui.replace(old_list_bg, new_list_bg, 1)
elif new_list_bg not in gui:
    raise SystemExit("MfaList background override marker missing")

# Disable AbstractSelectionList's built-in dirt background flag explicitly.
if "this.setRenderBackground(false);" not in gui:
    ctor_marker = "this.parent = parent;"
    if ctor_marker not in gui:
        raise SystemExit("MfaList constructor marker missing")
    gui = gui.replace(ctor_marker, """this.parent = parent;
            this.setRenderBackground(false);""", 1)
screen.write_text(gui, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = root / filename
    if path.exists():
        content = path.read_text(encoding="utf-8")
        note = (
            "\n\n## MFA extended listening range\n\n"
            "MFA's dedicated IAM-compatible boombox ringer overrides only the listening radius to 1024 blocks. "
            "The normal IAM volume value and audio gain are not increased, and ordinary IAM boomboxes keep their native range. "
            "The range is dimension-local and runtime testing is required.\n"
        )
        if "## MFA extended listening range" not in content:
            path.write_text(content + note, encoding="utf-8")

print(f"Applied 1024-block listening range to {count} MFA ringer creation site(s)")
