from pathlib import Path

root = Path("extracted/mfa_work")
base = root / "src/main/java/dev/arkadievka/musicforall"
net_dir = base / "net"
net_dir.mkdir(parents=True, exist_ok=True)

# A small serverbound packet that delegates to the exact same tested command logic.
packet = net_dir / "SecretSlotRequestPacket.java"
packet.write_text("""package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.server.PlaybackManager;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

public class SecretSlotRequestPacket {
    public SecretSlotRequestPacket() {}

    public static void encode(SecretSlotRequestPacket msg, FriendlyByteBuf buf) {}

    public static SecretSlotRequestPacket decode(FriendlyByteBuf buf) {
        return new SecretSlotRequestPacket();
    }

    public static void handle(SecretSlotRequestPacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().setPacketHandled(true);
        ServerPlayer player = ctx.get().getSender();
        if (player != null) PlaybackManager.onSecretSlotRequest(player);
    }
}
""", encoding="utf-8")

# Register the packet on the existing channel without changing the protocol version.
mnet = base / "MfaNet.java"
s = mnet.read_text(encoding="utf-8")
if "SecretSlotRequestPacket.class" not in s:
    marker = '        CHANNEL.messageBuilder(OpenGuiPacket.class, id++, NetworkDirection.PLAY_TO_CLIENT)'
    registration = """        CHANNEL.messageBuilder(SecretSlotRequestPacket.class, id++, NetworkDirection.PLAY_TO_SERVER)
                .encoder(SecretSlotRequestPacket::encode).decoder(SecretSlotRequestPacket::decode)
                .consumerMainThread(SecretSlotRequestPacket::handle).add();

"""
    if marker not in s:
        raise SystemExit("MfaNet OpenGui packet registration marker missing")
    s = s.replace(marker, registration + marker)
    mnet.write_text(s, encoding="utf-8")

# Add a compact toggle button to the existing right-hand control column.
screen = base / "client/MfaScreen.java"
s = screen.read_text(encoding="utf-8")
if "SecretSlotRequestPacket" not in s:
    s = s.replace("import dev.arkadievka.musicforall.net.PlayRequestPacket;",
                  "import dev.arkadievka.musicforall.net.PlayRequestPacket;\nimport dev.arkadievka.musicforall.net.SecretSlotRequestPacket;")
if "private Button playBtn, stopBtn, refreshBtn, chooseBtn, uploadBtn, urlBtn, backBtn;" in s:
    s = s.replace("private Button playBtn, stopBtn, refreshBtn, chooseBtn, uploadBtn, urlBtn, backBtn;",
                  "private Button playBtn, stopBtn, refreshBtn, chooseBtn, uploadBtn, urlBtn, backBtn, secretBtn;")
elif "secretBtn" not in s:
    raise SystemExit("MfaScreen button field declaration changed; refusing blind patch")

if "secretBtn = addRenderableWidget" not in s:
    marker = """        uploadBtn = addRenderableWidget(Button.builder(Component.literal("Загрузить"), b -> startUpload())
                .bounds(x0 + 214, y0 + 174, 120, 20).build());
        uploadBtn.visible = (tab == 2);
"""
    addition = marker + """
        secretBtn = addRenderableWidget(Button.builder(Component.literal("Секретный слот"), b -> {
                    MfaNet.CHANNEL.sendToServer(new SecretSlotRequestPacket());
                    status = "Запрос переключения секретного слота отправлен";
                }).bounds(x0 + 214, y0 + 176, 120, 20).build());
        secretBtn.visible = (tab != 2);
"""
    if marker not in s:
        raise SystemExit("MfaScreen upload button marker missing")
    s = s.replace(marker, addition)

# Explain the control in the screen itself, without adding another overlapping widget.
if 'Нажми «Секретный слот»' not in s:
    s = s.replace('g.drawString(this.font, "Громкость:", x0 + 214, y0 + 72, 0xA0A0A0, false);',
                  'g.drawString(this.font, "Громкость:", x0 + 214, y0 + 72, 0xA0A0A0, false);\n'
                  '        if (tab != 2) g.drawString(this.font, "Спрятать / вернуть бумбокс", x0 + 8, y0 + 218, 0xA0A0A0, false);')
screen.write_text(s, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = root / filename
    if path.exists():
        text = path.read_text(encoding="utf-8")
        note = (
            "\n\n## Secret slot GUI control\n\n"
            "The main Music For All screen includes a Secret Slot toggle button. It sends a serverbound MFA packet "
            "which delegates to the same PlaybackManager.onSecretSlotRequest method as /mfa secret. "
            "The IAM native ringer and Mixin lookup bridge are unchanged. Runtime GUI testing is required.\n"
        )
        if "## Secret slot GUI control" not in text:
            path.write_text(text + note, encoding="utf-8")

print("Added the Secret Slot toggle to the Music For All GUI")
