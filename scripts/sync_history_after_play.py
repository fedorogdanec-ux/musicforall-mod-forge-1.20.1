from pathlib import Path

root = Path("extracted/mfa_work")
path = root / "src/main/java/dev/arkadievka/musicforall/net/PlayRequestPacket.java"
s = path.read_text(encoding="utf-8")

if "PacketDistributor" not in s:
    s = s.replace(
        "import net.minecraftforge.network.NetworkEvent;\n",
        "import net.minecraftforge.network.NetworkEvent;\nimport net.minecraftforge.network.PacketDistributor;\n",
        1,
    )

old = """        if (p != null) PlaybackManager.onPlayRequest(p, msg.type, msg.arg, msg.volume);"""
new = """        if (p != null) {
            PlaybackManager.onPlayRequest(p, msg.type, msg.arg, msg.volume);
            // PlaybackManager updates HISTORY synchronously on the server thread.
            // Send the new snapshot so the client's History tab cannot remain stale.
            dev.arkadievka.musicforall.MfaNet.CHANNEL.send(
                    PacketDistributor.PLAYER.with(() -> p),
                    new LibraryDataPacket(PlaybackManager.libraryJson()));
        }"""
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise SystemExit("PlayRequestPacket handler marker not found; refusing unsafe patch")

path.write_text(s, encoding="utf-8")
print("Applied immediate history snapshot sync after play requests")
