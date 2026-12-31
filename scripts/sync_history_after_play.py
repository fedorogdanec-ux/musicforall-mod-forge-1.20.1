import re
from pathlib import Path

root = Path("extracted/mfa_work")
path = root / "src/main/java/dev/arkadievka/musicforall/net/PlayRequestPacket.java"
s = path.read_text(encoding="utf-8")

if "PacketDistributor" not in s:
    marker = "import net.minecraftforge.network.NetworkEvent;\n"
    if marker not in s:
        raise SystemExit("NetworkEvent import not found; refusing unsafe patch")
    s = s.replace(marker, marker + "import net.minecraftforge.network.PacketDistributor;\n", 1)

if "new LibraryDataPacket(PlaybackManager.libraryJson())" not in s:
    pattern = re.compile(
        r"(?m)^(?P<indent>[ \t]*)(?:if\s*\(p\s*!=\s*null\)\s*)?"
        r"PlaybackManager\.onPlayRequest\(p,\s*msg\.type,\s*msg\.arg,\s*msg\.volume\);\s*$"
    )
    match = pattern.search(s)
    if not match:
        raise SystemExit("PlaybackManager.onPlayRequest call shape not recognized; refusing unsafe patch")
    indent = match.group("indent")
    replacement = (
        indent + "if (p != null) {\n"
        + indent + "    PlaybackManager.onPlayRequest(p, msg.type, msg.arg, msg.volume);\n"
        + indent + "    // PlaybackManager updates HISTORY synchronously on the server thread.\n"
        + indent + "    // Send the new snapshot so the client's History tab cannot remain stale.\n"
        + indent + "    dev.arkadievka.musicforall.MfaNet.CHANNEL.send(\n"
        + indent + "            PacketDistributor.PLAYER.with(() -> p),\n"
        + indent + "            new LibraryDataPacket(PlaybackManager.libraryJson()));\n"
        + indent + "}"
    )
    s = s[:match.start()] + replacement + s[match.end():]

path.write_text(s, encoding="utf-8")
print("Applied immediate history snapshot sync after play requests")
