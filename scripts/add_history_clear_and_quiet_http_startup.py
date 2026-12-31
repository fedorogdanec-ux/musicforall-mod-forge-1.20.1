from pathlib import Path

root = Path("extracted/mfa_work")
base = root / "src/main/java/dev/arkadievka/musicforall"

# Suppress only the routine bind-address/port startup line. Keep startup failures
# and the actionable publicBaseUrl warning visible in the server log.
http = base / "server/MfaHttpServer.java"
s = http.read_text(encoding="utf-8")
line = '            System.out.println("[MFA] Audio HTTP endpoint listening on " + cfg.httpBind + ":" + cfg.httpPort);'
if line in s:
    s = s.replace(line + "\n", "", 1)
elif "Audio HTTP endpoint listening on" in s:
    raise SystemExit("Unexpected HTTP startup log format; refusing unsafe edit")
http.write_text(s, encoding="utf-8")

# Server-side clear operation: history only, never the audio library or IAM playlists.
pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")
marker = "    public static boolean canPlay(ServerPlayer p) {"
method = """    public static boolean clearHistory(ServerPlayer p) {
        ensureInit();
        if (p == null || !p.hasPermissions(2)) {
            if (p != null) p.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав для очистки истории"));
            return false;
        }
        HISTORY.clear();
        saveHistory();
        p.sendSystemMessage(Component.literal("§a[MFA] История прослушивания очищена"));
        return true;
    }

"""
if "public static boolean clearHistory(ServerPlayer p)" not in s:
    if marker not in s:
        raise SystemExit("PlaybackManager permission marker not found")
    s = s.replace(marker, method + marker, 1)
pm.write_text(s, encoding="utf-8")

# Dedicated client-to-server packet; server returns the authoritative empty snapshot.
packet = base / "net/ClearHistoryPacket.java"
packet.write_text("""package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.MfaNet;
import dev.arkadievka.musicforall.server.PlaybackManager;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;
import net.minecraftforge.network.PacketDistributor;

import java.util.function.Supplier;

public class ClearHistoryPacket {
    public ClearHistoryPacket() {}

    public static void encode(ClearHistoryPacket msg, FriendlyByteBuf buf) {}
    public static ClearHistoryPacket decode(FriendlyByteBuf buf) { return new ClearHistoryPacket(); }

    public static void handle(ClearHistoryPacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            ServerPlayer player = ctx.get().getSender();
            if (player != null && PlaybackManager.clearHistory(player)) {
                MfaNet.CHANNEL.send(PacketDistributor.PLAYER.with(() -> player),
                        new LibraryDataPacket(PlaybackManager.libraryJson()));
            }
        });
        ctx.get().setPacketHandled(true);
    }
}
""", encoding="utf-8")

net = base / "MfaNet.java"
s = net.read_text(encoding="utf-8")
anchor = """        CHANNEL.messageBuilder(StopRequestPacket.class, id++, NetworkDirection.PLAY_TO_SERVER)"""
registration = """        CHANNEL.messageBuilder(ClearHistoryPacket.class, id++, NetworkDirection.PLAY_TO_SERVER)
                .encoder(ClearHistoryPacket::encode).decoder(ClearHistoryPacket::decode)
                .consumerMainThread(ClearHistoryPacket::handle).add();

"""
if "messageBuilder(ClearHistoryPacket.class" not in s:
    if anchor not in s: raise SystemExit("MfaNet packet registration anchor not found")
    s = s.replace(anchor, registration + anchor, 1)
net.write_text(s, encoding="utf-8")

screen = base / "client/MfaScreen.java"
s = screen.read_text(encoding="utf-8")
if "ClearHistoryPacket" not in s:
    s = s.replace("import dev.arkadievka.musicforall.net.PlayRequestPacket;\n",
                  "import dev.arkadievka.musicforall.net.PlayRequestPacket;\nimport dev.arkadievka.musicforall.net.ClearHistoryPacket;\n", 1)
if "ConfirmScreen" not in s:
    s = s.replace("import net.minecraft.client.gui.screens.Screen;\n",
                  "import net.minecraft.client.gui.screens.Screen;\nimport net.minecraft.client.gui.screens.ConfirmScreen;\n", 1)
if "private Button clearHistoryBtn;" not in s:
    import re
    declaration = "    private Button playBtn, stopBtn, refreshBtn, chooseBtn, uploadBtn, urlBtn, backBtn, secretBtn;"
    replacement = declaration + "\n    private Button clearHistoryBtn;"
    if declaration not in s:
        raise SystemExit("MfaScreen Button field declaration not found")
    s = s.replace(declaration, replacement, 1)
anchor = """        uploadBtn.visible = (tab == 2);"""
insert = anchor + """
        clearHistoryBtn = addRenderableWidget(Button.builder(Component.literal("Очистить историю"), b -> {
                    this.minecraft.setScreen(new ConfirmScreen(yes -> {
                        if (yes) {
                            MfaNet.CHANNEL.sendToServer(new ClearHistoryPacket());
                            status = "Запрос на очистку истории отправлен";
                        }
                        this.minecraft.setScreen(this);
                    }, Component.literal("Очистить историю?"),
                            Component.literal("Будут удалены только записи прослушивания. Музыка и плейлисты останутся.")));
                }).bounds(x0 + 246, y0 + 210, 136, 22).build());
        clearHistoryBtn.visible = (tab == 3);
"""
if "clearHistoryBtn = addRenderableWidget" not in s:
    if anchor not in s: raise SystemExit("MfaScreen upload button anchor not found")
    s = s.replace(anchor, insert, 1)
screen.write_text(s, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = root / filename
    if path.exists():
        content = path.read_text(encoding="utf-8")
        heading = "## History clearing and quieter HTTP startup"
        if heading not in content:
            content += ("\n\n" + heading + "\n\n"
                        "The History tab includes a confirmation-protected clear action. The server requires operator "
                        "permission, clears and persists only listening-history entries, then sends the updated library "
                        "snapshot to the requesting client. Audio files and IAM playlists are not modified. The routine "
                        "HTTP endpoint bind-address/port startup line is suppressed; startup errors and configuration "
                        "warnings remain visible.\n")
            path.write_text(content, encoding="utf-8")

print("Added operator-only history clearing and suppressed routine HTTP endpoint startup line")
