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
    public static final float RANGE_BLOCKS = 512.0F;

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
pattern = r"new (?:dev\\.felnull\\.imp\\.item\\.)?BoomboxEntityRinger\\("
count = len(re.findall(pattern, s))
if count == 0:
    raise SystemExit("Native IAM ringer constructor marker missing; refusing to build without applying MFA range")
s = re.sub(pattern, "new MfaLongRangeBoomboxEntityRinger(", s)
pm.write_text(s, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = root / filename
    if path.exists():
        content = path.read_text(encoding="utf-8")
        note = (
            "\n\n## MFA extended listening range\n\n"
            "MFA's dedicated IAM-compatible boombox ringer overrides only the listening radius to 512 blocks. "
            "The normal IAM volume value and audio gain are not increased, and ordinary IAM boomboxes keep their native range. "
            "The range is dimension-local and runtime testing is required.\n"
        )
        if "## MFA extended listening range" not in content:
            path.write_text(content + note, encoding="utf-8")

print(f"Applied 512-block listening range to {count} MFA ringer creation site(s)")
