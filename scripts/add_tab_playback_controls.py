from pathlib import Path

root = Path("extracted/mfa_work")
base = root / "src/main/java/dev/arkadievka/musicforall"
server = base / "server"
net = base / "net"
client = base / "client"

def read(path):
    return path.read_text(encoding="utf-8")

def write(path, value):
    path.write_text(value, encoding="utf-8")

# Server-side pause/resume for the active MFA ringer in the player's dimension.
packet = net / "PauseTogglePacket.java"
if not packet.exists():
    write(packet, """package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.server.PlaybackManager;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

public class PauseTogglePacket {
    public PauseTogglePacket() {}

    public static void encode(PauseTogglePacket msg, FriendlyByteBuf buf) {}

    public static PauseTogglePacket decode(FriendlyByteBuf buf) {
        return new PauseTogglePacket();
    }

    public static void handle(PauseTogglePacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            if (ctx.get().getSender() != null) {
                PlaybackManager.togglePause(ctx.get().getSender());
                PlaybackManager.sendPlaybackState(ctx.get().getSender());
            }
        });
        ctx.get().setPacketHandled(true);
    }
}
""")

pm = server / "PlaybackManager.java"
p = read(pm)
if "public static void togglePause(ServerPlayer player)" not in p:
    anchor = "    public static void onStopRequest(ServerPlayer p) {"
    method = """    public static void togglePause(ServerPlayer player) {
        ensureInit();
        if (player == null || !canPlay(player)) {
            if (player != null) player.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав"));
            return;
        }
        UUID ringerId = UUID.nameUUIDFromBytes(
                ("MusicForAll-IAM-Boombox-" + player.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
        dev.felnull.imp.server.music.ringer.IMusicRinger iamRinger =
                MusicRingManager.getInstance().getRinger(ringerId);
        if (iamRinger != null && iamRinger.exists()) {
            boolean next = !iamRinger.isRingerPlaying();
            iamRinger.setRingerPlaying(next);
            player.sendSystemMessage(Component.literal(next
                    ? "§a[MFA] Воспроизведение продолжено" : "§e[MFA] Пауза"));
            return;
        }
        MfaRinger legacy = SESSIONS.get(player.serverLevel().dimension().toString());
        if (legacy != null && legacy.exists()) {
            boolean next = !legacy.isRingerPlaying();
            legacy.setRingerPlaying(next);
            player.sendSystemMessage(Component.literal(next
                    ? "§a[MFA] Воспроизведение продолжено" : "§e[MFA] Пауза"));
            return;
        }
        player.sendSystemMessage(Component.literal("§e[MFA] Сейчас нечего ставить на паузу"));
    }

"""
    if anchor not in p:
        raise SystemExit("PlaybackManager stop method anchor missing")
    p = p.replace(anchor, method + anchor, 1)
    write(pm, p)

mnet = base / "MfaNet.java"
m = read(mnet)
if "PauseTogglePacket.class" not in m:
    anchor = "        CHANNEL.messageBuilder(StopRequestPacket.class, id++, NetworkDirection.PLAY_TO_SERVER)"
    registration = """        CHANNEL.messageBuilder(PauseTogglePacket.class, id++, NetworkDirection.PLAY_TO_SERVER)
                .encoder(PauseTogglePacket::encode).decoder(PauseTogglePacket::decode)
                .consumerMainThread(PauseTogglePacket::handle).add();

"""
    if anchor not in m:
        raise SystemExit("MfaNet StopRequestPacket registration anchor missing")
    m = m.replace(anchor, registration + anchor, 1)
    write(mnet, m)

screen = client / "MfaScreen.java"
s = read(screen)
if "import dev.arkadievka.musicforall.net.PauseTogglePacket;" not in s:
    anchor = "import dev.arkadievka.musicforall.net.PlayRequestPacket;"
    if anchor not in s:
        raise SystemExit("MfaScreen PlayRequestPacket import missing")
    s = s.replace(anchor, anchor + "\nimport dev.arkadievka.musicforall.net.PauseTogglePacket;", 1)

if "private Button pauseToggleBtn;" not in s:
    anchor = "    private Button clearHistoryBtn;"
    if anchor not in s:
        raise SystemExit("MfaScreen clearHistoryBtn field missing")
    s = s.replace(anchor, anchor + "\n    private Button pauseToggleBtn;", 1)

if "pauseToggleBtn = addRenderableWidget" not in s:
    anchor = "        stopBtn = addRenderableWidget(Button.builder(Component.literal(\"■ Остановить\"), b ->"
    start = s.find(anchor)
    if start < 0:
        raise SystemExit("MfaScreen stop button declaration missing")
    end = s.find(".build());", start)
    if end < 0:
        raise SystemExit("MfaScreen stop button end missing")
    end += len(".build());")
    addition = """
        
        pauseToggleBtn = addRenderableWidget(Button.builder(
                Component.literal(MfaClient.playbackPlaying ? "Ⅱ" : "▶"),
                b -> MfaNet.CHANNEL.sendToServer(new PauseTogglePacket()))
                .bounds(x0 + 246, y0 + 238, 26, 22).build());
        pauseToggleBtn.visible = (tab != 2);
"""
    s = s[:end] + addition + s[end:]

# Keep the control visible only in Files, Playlists and History.
if "pauseToggleBtn.visible = tab != 2;" not in s[s.find("public void render"):]:
    anchor = "        super.render(g, mx, my, pt);"
    replacement = """        if (pauseToggleBtn != null) {
            pauseToggleBtn.visible = tab != 2;
            pauseToggleBtn.setMessage(Component.literal(
                    MfaClient.playbackPlaying ? "Ⅱ" : "▶"));
        }
        super.render(g, mx, my, pt);"""
    if anchor not in s:
        raise SystemExit("MfaScreen render anchor missing")
    s = s.replace(anchor, replacement, 1)

write(screen, s)

print("Added a pause/resume toggle to Files, Playlists and History; Upload remains unchanged.")

# Rebuild trigger: keep source pipeline synchronized with release workflow metadata.
