from pathlib import Path

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall")
pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")

# The GUI playback route bypasses onPlayRequest(), so record successful IAM
# boombox playback here, using the same persisted HistEntry format.
marker = '            p.sendSystemMessage(Component.literal("§a[MFA] Запущено через IAM: " + music.getName()));'
history = """            HistEntry h = new HistEntry();
            h.time = System.currentTimeMillis();
            h.by = p.getGameProfile().getName();
            h.name = music.getName();
            h.type = type == 1 ? "file" : "iam";
            h.ref = arg;
            h.durationMs = music.getSource().getDuration();
            HISTORY.add(h);
            saveHistory();

"""
if marker in s:
    s = s.replace(marker, history + marker, 1)
elif "h.type = type == 1 ? \"file\" : \"iam\";" not in s:
    raise SystemExit("IAM boombox success marker not found; refusing unsafe history patch")
pm.write_text(s, encoding="utf-8")

packet = base / "net/PlayRequestPacket.java"
ps = packet.read_text(encoding="utf-8")

if "PacketDistributor" not in ps:
    marker = "import net.minecraftforge.network.NetworkEvent;\n"
    if marker not in ps:
        raise SystemExit("NetworkEvent import not found; refusing unsafe packet patch")
    ps = ps.replace(marker, marker + "import net.minecraftforge.network.PacketDistributor;\n", 1)

# The GUI patch changes the handler to route file/IAM requests through the
# boombox path. Send the updated library snapshot after the complete request.
if "new LibraryDataPacket(PlaybackManager.libraryJson())" not in ps:
    marker = """        if (p != null) {
            if (msg.type == 1 || msg.type == 2) {
                PlaybackManager.onBoomboxLibraryRequest(p, msg.type, msg.arg, msg.volume);
            } else {
                PlaybackManager.onPlayRequest(p, msg.type, msg.arg, msg.volume);
            }
        }"""
    replacement = """        if (p != null) {
            if (msg.type == 1 || msg.type == 2) {
                PlaybackManager.onBoomboxLibraryRequest(p, msg.type, msg.arg, msg.volume);
            } else {
                PlaybackManager.onPlayRequest(p, msg.type, msg.arg, msg.volume);
            }
            // Refresh the client's History tab from the authoritative server snapshot.
            dev.arkadievka.musicforall.MfaNet.CHANNEL.send(
                    PacketDistributor.PLAYER.with(() -> p),
                    new LibraryDataPacket(PlaybackManager.libraryJson()));
        }"""
    if marker not in ps:
        raise SystemExit("GUI PlayRequestPacket handler marker not found; refusing unsafe sync patch")
    ps = ps.replace(marker, replacement, 1)

packet.write_text(ps, encoding="utf-8")
print("Recorded GUI boombox plays and synchronized the updated history snapshot")
