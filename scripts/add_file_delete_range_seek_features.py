from pathlib import Path
import re

root = Path("extracted/mfa_work")
base = root / "src/main/java/dev/arkadievka/musicforall"
server = base / "server"
net = base / "net"
client = base / "client"

def read(path):
    return path.read_text(encoding="utf-8")

def write(path, content):
    path.write_text(content, encoding="utf-8")

# 1) Place the History clear button above the Secret Slot button.
screen = client / "MfaScreen.java"
s = read(screen)
start = s.find("clearHistoryBtn = addRenderableWidget")
if start < 0:
    raise SystemExit("History clear button declaration not found")
end = s.find("clearHistoryBtn.visible", start)
if end < 0:
    raise SystemExit("History clear button visibility marker not found")
block = s[start:end]
block, count = re.subn(r"\.bounds\([^)]*\)", ".bounds(x0 + 246, y0 + 164, 136, 22)", block, count=1)
if count != 1:
    raise SystemExit("Could not safely update History clear button bounds")
s = s[:start] + block + s[end:]
write(screen, s)

# 2) Persistent per-player range mode. Mode 0 is the agreed 1024-block default.
range_storage = server / "MfaRangeStorage.java"
write(range_storage, """package dev.arkadievka.musicforall.server;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;

public final class MfaRangeStorage {
    private static final String ROOT = "musicforall";
    private static final String MODE = "boombox_range_mode";
    private static final int[] RANGES = {1024, 2048, 4096, 8192, 16384};

    private MfaRangeStorage() {}

    public static int getMode(ServerPlayer player) {
        CompoundTag persistent = player.getPersistentData();
        if (!persistent.contains(ROOT, CompoundTag.TAG_COMPOUND)) return 0;
        int mode = persistent.getCompound(ROOT).getInt(MODE);
        return mode >= 0 && mode < RANGES.length ? mode : 0;
    }

    public static int getRange(ServerPlayer player) {
        return RANGES[getMode(player)];
    }

    public static int getRangeForMode(int mode) {
        return RANGES[Math.max(0, Math.min(RANGES.length - 1, mode))];
    }

    public static void setMode(ServerPlayer player, int mode) {
        CompoundTag persistent = player.getPersistentData();
        CompoundTag root = persistent.getCompound(ROOT);
        root.putInt(MODE, Math.max(0, Math.min(RANGES.length - 1, mode)));
        persistent.put(ROOT, root);
    }
}
""")

ringer = server / "MfaLongRangeBoomboxEntityRinger.java"
write(ringer, """package dev.arkadievka.musicforall.server;

import dev.felnull.imp.item.BoomboxEntityRinger;
import dev.felnull.imp.server.music.ringer.IBoomboxRinger;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;

import java.util.UUID;

public final class MfaLongRangeBoomboxEntityRinger extends BoomboxEntityRinger implements IBoomboxRinger {
    public static final float DEFAULT_RANGE_BLOCKS = 1024.0F;
    private final Entity mfaEntity;

    public MfaLongRangeBoomboxEntityRinger(Entity entity, UUID uuid) {
        super(entity, uuid);
        this.mfaEntity = entity;
    }

    @Override
    public float getRingerRange() {
        return mfaEntity instanceof ServerPlayer player
                ? MfaRangeStorage.getRange(player)
                : DEFAULT_RANGE_BLOCKS;
    }
}
""")

# 3) Add server operations for safe file deletion, range changes, state polling and real seek.
pm = server / "PlaybackManager.java"
p = read(pm)
imports = [
    "import dev.felnull.imp.server.music.ringer.IMusicRinger;",
    "import dev.felnull.imp.server.music.ringer.IBoomboxRinger;",
    "import dev.felnull.imp.music.resource.MusicPlayList;",
]
for imp in imports:
    if imp not in p:
        p = p.replace("import dev.felnull.imp.server.music.ringer.MusicRingManager;", 
                      "import dev.felnull.imp.server.music.ringer.MusicRingManager;\n" + imp, 1)

methods = r'''
    public static boolean deleteLibraryFile(ServerPlayer player, String uuidText) {
        ensureInit();
        if (player == null || !player.hasPermissions(2)) {
            if (player != null) player.sendSystemMessage(Component.literal("§c[MFA] Удаление файлов доступно только операторам"));
            return false;
        }
        if (uuidText == null || !uuidText.matches("[0-9a-fA-F-]{36}")) {
            player.sendSystemMessage(Component.literal("§c[MFA] Некорректный UUID файла"));
            return false;
        }
        LibEntry entry = LIB.get(uuidText);
        if (entry == null) {
            player.sendSystemMessage(Component.literal("§e[MFA] Файл уже отсутствует в библиотеке"));
            return false;
        }

        String fileUrl = MfaHttpServer.urlFor(entry.uuid);

        // Never remove an audio file while any IAM/MFA ringer is using its URL.
        for (MfaRinger active : SESSIONS.values()) {
            MusicSource source = active.getRingerMusicSource();
            if (active.isRingerPlaying() && source != null && fileUrl.equals(source.getIdentifier())) {
                player.sendSystemMessage(Component.literal("§c[MFA] Нельзя удалить файл: он сейчас воспроизводится"));
                return false;
            }
        }
        for (dev.felnull.imp.server.music.ringer.MusicRing ring
                : MusicRingManager.getInstance().getMusicRingers().values()) {
            for (IMusicRinger active : ring.getRingers().values()) {
                MusicSource source = active.getRingerMusicSource();
                if (active.isRingerPlaying() && source != null && fileUrl.equals(source.getIdentifier())) {
                    player.sendSystemMessage(Component.literal("§c[MFA] Нельзя удалить файл: он сейчас воспроизводится"));
                    return false;
                }
            }
        }

        // IAM playlists and the IAM music library can hold independent Music objects
        // pointing at the MFA HTTP URL. Refuse deletion rather than leave broken tracks.
        MusicSaveData saved = MusicSaveData.get(player.server);
        for (Music music : saved.getMusics().values()) {
            MusicSource source = music.getSource();
            if (source != null && fileUrl.equals(source.getIdentifier())) {
                player.sendSystemMessage(Component.literal("§c[MFA] Файл используется треком IAM. Сначала убери этот трек из IAM, затем повтори удаление."));
                return false;
            }
        }

        try {
            Path file = MfaConfig.uploadsDir().resolve(entry.uuid + "." + entry.ext).normalize();
            if (!file.getParent().equals(MfaConfig.uploadsDir().normalize())) {
                player.sendSystemMessage(Component.literal("§c[MFA] Некорректный путь к файлу"));
                return false;
            }
            Files.deleteIfExists(file);
            LIB.remove(uuidText);
            saveLibrary();
            player.sendSystemMessage(Component.literal("§a[MFA] Файл удалён: " + entry.name));
            return true;
        } catch (Exception ex) {
            player.sendSystemMessage(Component.literal("§c[MFA] Не удалось удалить файл: " + ex.getMessage()));
            return false;
        }
    }

    public static void setRangeMode(ServerPlayer player, int mode) {
        ensureInit();
        if (player == null || !canPlay(player)) {
            if (player != null) player.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав для изменения дальности"));
            return;
        }
        if (mode < 0 || mode > 4) return;
        MfaRangeStorage.setMode(player, mode);
        UUID ringerId = UUID.nameUUIDFromBytes(
                ("MusicForAll-IAM-Boombox-" + player.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
        MusicRingManager manager = MusicRingManager.getInstance();
        if (manager.hasRinger(player.serverLevel(), ringerId)) {
            manager.getMusicRing(player.serverLevel()).getRingers().put(
                    ringerId, new MfaLongRangeBoomboxEntityRinger(player, ringerId));
            manager.restartRinger(player.serverLevel(), ringerId);
        }
        player.sendSystemMessage(Component.literal("§a[MFA] Дальность звука: "
                + MfaRangeStorage.getRange(player) + " блоков"));
    }

    public static void sendPlaybackState(ServerPlayer player) {
        if (player == null) return;
        String name = "";
        long duration = 0L;
        long position = 0L;
        boolean playing = false;

        UUID ringerId = UUID.nameUUIDFromBytes(
                ("MusicForAll-IAM-Boombox-" + player.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
        IMusicRinger active = MusicRingManager.getInstance().getRinger(ringerId);
        if (active != null) {
            MusicSource source = active.getRingerMusicSource();
            name = active.getRingerName().getString();
            if (source != null) duration = source.getDuration();
            position = active.getRingerPosition();
            playing = active.isRingerPlaying();
        } else {
            MfaRinger legacy = SESSIONS.get(player.serverLevel().dimension().toString());
            if (legacy != null) {
                name = legacy.getTrackName();
                duration = legacy.getRingerMusicSource().getDuration();
                position = legacy.getRingerPosition();
                playing = legacy.isRingerPlaying();
            }
        }

        MfaNet.CHANNEL.send(net.minecraftforge.network.PacketDistributor.PLAYER.with(() -> player),
                new dev.arkadievka.musicforall.net.PlaybackStatePacket(
                        name, duration, position, playing, MfaRangeStorage.getMode(player)));
    }

    public static void seekCurrent(ServerPlayer player, long requestedPosition) {
        if (player == null || !canPlay(player)) {
            if (player != null) player.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав для перемотки"));
            return;
        }
        UUID ringerId = UUID.nameUUIDFromBytes(
                ("MusicForAll-IAM-Boombox-" + player.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
        IMusicRinger active = MusicRingManager.getInstance().getRinger(ringerId);
        if (!(active instanceof IBoomboxRinger boombox)) {
            player.sendSystemMessage(Component.literal("§e[MFA] Сейчас нет активного IAM-бумбокса для перемотки"));
            sendPlaybackState(player);
            return;
        }
        MusicSource source = active.getRingerMusicSource();
        long duration = source == null ? 0L : source.getDuration();
        if (duration <= 0L) {
            player.sendSystemMessage(Component.literal("§e[MFA] Для этого потока перемотка недоступна"));
            sendPlaybackState(player);
            return;
        }
        long target = Math.max(0L, Math.min(duration, requestedPosition));
        boombox.getRingerBoomboxData().setMusicPositionAndRestart(target);
        sendPlaybackState(player);
    }

'''
if "public static boolean deleteLibraryFile(" not in p:
    marker = "    public static boolean canPlay(ServerPlayer p) {"
    if marker not in p:
        raise SystemExit("PlaybackManager permission method marker missing")
    p = p.replace(marker, methods + marker, 1)
write(pm, p)

# 4) Dedicated packets.
write(net / "DeleteLibraryFilePacket.java", """package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.MfaNet;
import dev.arkadievka.musicforall.server.PlaybackManager;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;
import net.minecraftforge.network.PacketDistributor;

import java.util.function.Supplier;

public class DeleteLibraryFilePacket {
    public final String uuid;
    public DeleteLibraryFilePacket(String uuid) { this.uuid = uuid; }
    public static void encode(DeleteLibraryFilePacket msg, FriendlyByteBuf buf) { buf.writeUtf(msg.uuid, 64); }
    public static DeleteLibraryFilePacket decode(FriendlyByteBuf buf) { return new DeleteLibraryFilePacket(buf.readUtf(64)); }
    public static void handle(DeleteLibraryFilePacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            ServerPlayer player = ctx.get().getSender();
            if (player != null) {
                PlaybackManager.deleteLibraryFile(player, msg.uuid);
                MfaNet.CHANNEL.send(PacketDistributor.PLAYER.with(() -> player),
                        new LibraryDataPacket(PlaybackManager.libraryJson()));
            }
        });
        ctx.get().setPacketHandled(true);
    }
}
""")

write(net / "RangeModePacket.java", """package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.server.PlaybackManager;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

public class RangeModePacket {
    public final int mode;
    public RangeModePacket(int mode) { this.mode = mode; }
    public static void encode(RangeModePacket msg, FriendlyByteBuf buf) { buf.writeVarInt(msg.mode); }
    public static RangeModePacket decode(FriendlyByteBuf buf) { return new RangeModePacket(buf.readVarInt()); }
    public static void handle(RangeModePacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            ServerPlayer player = ctx.get().getSender();
            if (player != null) PlaybackManager.setRangeMode(player, msg.mode);
        });
        ctx.get().setPacketHandled(true);
    }
}
""")

write(net / "PlaybackStateRequestPacket.java", """package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.server.PlaybackManager;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

public class PlaybackStateRequestPacket {
    public static void encode(PlaybackStateRequestPacket msg, FriendlyByteBuf buf) {}
    public static PlaybackStateRequestPacket decode(FriendlyByteBuf buf) { return new PlaybackStateRequestPacket(); }
    public static void handle(PlaybackStateRequestPacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            ServerPlayer player = ctx.get().getSender();
            if (player != null) PlaybackManager.sendPlaybackState(player);
        });
        ctx.get().setPacketHandled(true);
    }
}
""")

write(net / "SeekRequestPacket.java", """package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.server.PlaybackManager;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.server.level.ServerPlayer;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

public class SeekRequestPacket {
    public final long positionMs;
    public SeekRequestPacket(long positionMs) { this.positionMs = positionMs; }
    public static void encode(SeekRequestPacket msg, FriendlyByteBuf buf) { buf.writeLong(msg.positionMs); }
    public static SeekRequestPacket decode(FriendlyByteBuf buf) { return new SeekRequestPacket(buf.readLong()); }
    public static void handle(SeekRequestPacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().enqueueWork(() -> {
            ServerPlayer player = ctx.get().getSender();
            if (player != null) PlaybackManager.seekCurrent(player, msg.positionMs);
        });
        ctx.get().setPacketHandled(true);
    }
}
""")

write(net / "PlaybackStatePacket.java", """package dev.arkadievka.musicforall.net;

import dev.arkadievka.musicforall.client.MfaClient;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.fml.DistExecutor;
import net.minecraftforge.network.NetworkEvent;

import java.util.function.Supplier;

public class PlaybackStatePacket {
    public final String name;
    public final long durationMs;
    public final long positionMs;
    public final boolean playing;
    public final int rangeMode;

    public PlaybackStatePacket(String name, long durationMs, long positionMs, boolean playing, int rangeMode) {
        this.name = name;
        this.durationMs = durationMs;
        this.positionMs = positionMs;
        this.playing = playing;
        this.rangeMode = rangeMode;
    }

    public static void encode(PlaybackStatePacket msg, FriendlyByteBuf buf) {
        buf.writeUtf(msg.name, 512);
        buf.writeLong(msg.durationMs);
        buf.writeLong(msg.positionMs);
        buf.writeBoolean(msg.playing);
        buf.writeVarInt(msg.rangeMode);
    }

    public static PlaybackStatePacket decode(FriendlyByteBuf buf) {
        return new PlaybackStatePacket(buf.readUtf(512), buf.readLong(), buf.readLong(),
                buf.readBoolean(), buf.readVarInt());
    }

    public static void handle(PlaybackStatePacket msg, Supplier<NetworkEvent.Context> ctx) {
        ctx.get().setPacketHandled(true);
        DistExecutor.unsafeRunWhenOn(Dist.CLIENT, () -> () ->
                MfaClient.receivePlaybackState(msg.name, msg.durationMs, msg.positionMs, msg.playing, msg.rangeMode));
    }
}
""")

# 5) Register all new packets on the existing channel.
mnet = base / "MfaNet.java"
m = read(mnet)
registrations = """        CHANNEL.messageBuilder(DeleteLibraryFilePacket.class, id++, NetworkDirection.PLAY_TO_SERVER)
                .encoder(DeleteLibraryFilePacket::encode).decoder(DeleteLibraryFilePacket::decode)
                .consumerMainThread(DeleteLibraryFilePacket::handle).add();

        CHANNEL.messageBuilder(RangeModePacket.class, id++, NetworkDirection.PLAY_TO_SERVER)
                .encoder(RangeModePacket::encode).decoder(RangeModePacket::decode)
                .consumerMainThread(RangeModePacket::handle).add();

        CHANNEL.messageBuilder(PlaybackStateRequestPacket.class, id++, NetworkDirection.PLAY_TO_SERVER)
                .encoder(PlaybackStateRequestPacket::encode).decoder(PlaybackStateRequestPacket::decode)
                .consumerMainThread(PlaybackStateRequestPacket::handle).add();

        CHANNEL.messageBuilder(SeekRequestPacket.class, id++, NetworkDirection.PLAY_TO_SERVER)
                .encoder(SeekRequestPacket::encode).decoder(SeekRequestPacket::decode)
                .consumerMainThread(SeekRequestPacket::handle).add();

        CHANNEL.messageBuilder(PlaybackStatePacket.class, id++, NetworkDirection.PLAY_TO_CLIENT)
                .encoder(PlaybackStatePacket::encode).decoder(PlaybackStatePacket::decode)
                .consumerMainThread(PlaybackStatePacket::handle).add();

"""
if "messageBuilder(DeleteLibraryFilePacket.class" not in m:
    anchor = "        CHANNEL.messageBuilder(StopRequestPacket.class, id++, NetworkDirection.PLAY_TO_SERVER)"
    if anchor not in m:
        raise SystemExit("MfaNet StopRequestPacket registration marker missing")
    m = m.replace(anchor, registrations + anchor, 1)
write(mnet, m)

# 6) Client-side playback state.
mc = client / "MfaClient.java"
c = read(mc)
if "public static volatile long playbackDurationMs" not in c:
    c = c.replace(
        "    public static volatile MfaScreen.LibrData data;",
        """    public static volatile MfaScreen.LibrData data;
    public static volatile String playbackName = "";
    public static volatile long playbackDurationMs = 0L;
    public static volatile long playbackPositionMs = 0L;
    public static volatile boolean playbackPlaying = false;
    public static volatile int rangeMode = 0;

    public static void receivePlaybackState(String name, long durationMs, long positionMs,
                                            boolean playing, int mode) {
        playbackName = name == null ? "" : name;
        playbackDurationMs = Math.max(0L, durationMs);
        playbackPositionMs = Math.max(0L, positionMs);
        playbackPlaying = playing;
        rangeMode = mode >= 0 && mode <= 4 ? mode : 0;
        MfaScreen scr = lastScreen;
        if (scr != null) scr.refreshPlaybackState();
    }
""", 1)
    mc.write_text(c, encoding="utf-8")

# 7) GUI controls: compact volume, five range modes, real seek slider, safe file deletion.
s = read(screen)
for imp in [
    "import dev.arkadievka.musicforall.net.DeleteLibraryFilePacket;",
    "import dev.arkadievka.musicforall.net.RangeModePacket;",
    "import dev.arkadievka.musicforall.net.PlaybackStateRequestPacket;",
    "import dev.arkadievka.musicforall.net.SeekRequestPacket;",
    "import net.minecraft.client.gui.components.AbstractWidget;",
]:
    if imp not in s:
        s = s.replace("import dev.arkadievka.musicforall.net.PlayRequestPacket;", 
                      "import dev.arkadievka.musicforall.net.PlayRequestPacket;\n" + imp, 1)

if "private Button deleteBtn;" not in s:
    field_anchor = "    private Button clearHistoryBtn;"
    if field_anchor not in s:
        raise SystemExit("MfaScreen clearHistoryBtn field missing")
    s = s.replace(field_anchor, field_anchor + """
    private Button deleteBtn;
    private final Button[] rangeButtons = new Button[5];
    private SeekSlider seekSlider;
    private int rangeConfirmMode = -1;
    private int rangeConfirmCount = 0;
    private long rangeConfirmUntil = 0L;
    private boolean rangeGlassOpen = false;
    private int playbackPollTicks = 0;
""", 1)

# Compact the volume field to make room for the range buttons on the same row.
s, count = re.subn(
    r'volumeBox = new EditBox\(this\.font, x0 \+ 246, y0 \+ 108, 136, 20, Component\.literal\("Громкость"\)\);',
    'volumeBox = new EditBox(this.font, x0 + 246, y0 + 108, 42, 20, Component.literal("Громкость"));',
    s, count=1
)
if count != 1:
    raise SystemExit("Volume EditBox layout marker missing")
s = s.replace("volumeBox.setMaxLength(8);", "volumeBox.setMaxLength(5);", 1)

range_ui = """
        String[] rangeLabels = {"1k", "2k", "4k", "8k", "16k"};
        for (int i = 0; i < rangeButtons.length; i++) {
            final int mode = i;
            rangeButtons[i] = addRenderableWidget(Button.builder(Component.literal(rangeLabels[i]),
                    b -> requestRangeMode(mode)).bounds(x0 + 290 + i * 18, y0 + 108, 18, 20).build());
        }
"""
if "String[] rangeLabels" not in s:
    anchor = "        addRenderableWidget(volumeBox);"
    if anchor not in s:
        raise SystemExit("Volume widget registration marker missing")
    s = s.replace(anchor, anchor + range_ui, 1)

# The clear button uses the bottom-right action slot. Add Delete in the same slot on Files.
if "deleteBtn = addRenderableWidget" not in s:
    anchor = "        clearHistoryBtn.visible = (tab == 3);"
    addition = anchor + """
        deleteBtn = addRenderableWidget(Button.builder(Component.literal("Удалить файл"), b -> deleteSelectedFile())
                .bounds(x0 + 246, y0 + 238, 104, 22).build());
        deleteBtn.visible = false;

        seekSlider = addRenderableWidget(new SeekSlider(x0 + 246, y0 + 238, 104, 22));
        seekSlider.visible = false;
        MfaNet.CHANNEL.sendToServer(new PlaybackStateRequestPacket());
"""
    if anchor not in s:
        raise SystemExit("History clear button visibility marker missing")
    s = s.replace(anchor, addition, 1)

# Poll the server's authoritative position once per second while the screen is open.
if "playbackPollTicks++" not in s:
    anchor = "        super.tick();"
    s = s.replace(anchor, anchor + """
        if (++playbackPollTicks >= 20) {
            playbackPollTicks = 0;
            MfaNet.CHANNEL.sendToServer(new PlaybackStateRequestPacket());
        }
""", 1)

# Add range confirmation and delete/seek helpers before requestPlaylists.
helpers = r'''
    private void requestRangeMode(int mode) {
        if (mode == 3) {
            if (!rangeGlassOpen) {
                rangeGlassOpen = true;
                rangeConfirmMode = -1;
                rangeConfirmCount = 0;
                status = "Защитное стекло откинуто. Нажми 8k ещё раз для выбора";
                return;
            }
            rangeGlassOpen = false;
            selectRangeMode(mode);
            return;
        }
        int required = mode == 4 ? 3 : 1;
        if (required == 1) {
            selectRangeMode(mode);
            return;
        }
        long now = System.currentTimeMillis();
        if (rangeConfirmMode != mode || now > rangeConfirmUntil) {
            rangeConfirmMode = mode;
            rangeConfirmCount = 1;
            rangeConfirmUntil = now + 2500L;
            status = mode == 3
                    ? "Нажми 8192 ещё раз для выбора"
                    : "Нажми 16k ещё 2 раза для выбора";
            return;
        }
        rangeConfirmCount++;
        if (rangeConfirmCount >= required) {
            rangeConfirmMode = -1;
            rangeConfirmCount = 0;
            if (mode == 4) {
                this.minecraft.setScreen(new ConfirmScreen(yes -> {
                    if (yes) {
                        selectRangeMode(mode);
                    } else {
                        status = "Выбор 16k отменён";
                    }
                    this.minecraft.setScreen(this);
                }, Component.literal("Внимание: экстремальная дальность"),
                        Component.literal("Дальность 16 384 блока может значительно увеличить нагрузку на сервер и сеть. Включить режим?")));
                return;
            }
            selectRangeMode(mode);
        } else {
            status = "Нажми 16k ещё раз для подтверждения";
        }
    }

    private void selectRangeMode(int mode) {
        rangeConfirmMode = -1;
        rangeConfirmCount = 0;
        MfaClient.rangeMode = mode;
        MfaNet.CHANNEL.sendToServer(new RangeModePacket(mode));
        int[] values = {1024, 2048, 4096, 8192, 16384};
        status = "Дальность звука: " + values[mode] + " блоков";
    }

    private void deleteSelectedFile() {
        if (list == null || list.current == null || list.current.packet == null
                || list.current.packet.type != 1) {
            status = "Сначала выбери музыкальный файл";
            return;
        }
        String uuid = list.current.packet.arg;
        String name = list.current.title;
        this.minecraft.setScreen(new ConfirmScreen(yes -> {
            if (yes) {
                MfaNet.CHANNEL.sendToServer(new DeleteLibraryFilePacket(uuid));
                status = "Запрос на удаление отправлен";
            }
            this.minecraft.setScreen(this);
        }, Component.literal("Удалить музыкальный файл?"),
                Component.literal("Файл будет удалён с сервера. Воспроизведение и ссылки IAM проверяются перед удалением.")));
    }

    public void refreshPlaybackState() {
        if (seekSlider != null) seekSlider.syncFromServer();
    }

    private class SeekSlider extends AbstractWidget {
        private double progress = 0.0;
        private boolean dragging = false;
        private boolean moved = false;

        SeekSlider(int x, int y, int width, int height) {
            super(x, y, width, height, Component.literal("Перемотка"));
        }

        private void setFromMouse(double mouseX) {
            double usable = Math.max(1.0, this.width - 12.0);
            progress = Math.max(0.0, Math.min(1.0, (mouseX - (this.getX() + 6.0)) / usable));
        }

        void syncFromServer() {
            if (!dragging && MfaClient.playbackDurationMs > 0L) {
                progress = Math.max(0.0, Math.min(1.0,
                        (double) MfaClient.playbackPositionMs / (double) MfaClient.playbackDurationMs));
            }
        }

        @Override
        public void onClick(double mouseX, double mouseY) {
            dragging = true;
            moved = true;
            setFromMouse(mouseX);
        }

        @Override
        protected void onDrag(double mouseX, double mouseY, double dragX, double dragY) {
            if (dragging) {
                moved = true;
                setFromMouse(mouseX);
            }
        }

        @Override
        public void onRelease(double mouseX, double mouseY) {
            if (dragging && moved && MfaClient.playbackDurationMs > 0L) {
                long target = (long) (progress * MfaClient.playbackDurationMs);
                MfaNet.CHANNEL.sendToServer(new SeekRequestPacket(target));
            }
            dragging = false;
            moved = false;
        }

        @Override
        protected void renderWidget(net.minecraft.client.gui.GuiGraphics g, int mouseX, int mouseY, float partialTick) {
            long duration = MfaClient.playbackDurationMs;
            if (duration > 0L) {
                long position = dragging ? (long) (progress * duration) : MfaClient.playbackPositionMs;
                String label = DurationParser.fmt(position) + " / " + DurationParser.fmt(duration);
                g.drawString(Minecraft.getInstance().font, label, this.getX() + 5, this.getY() + 2, 0xFFE8E8E8, false);
                int left = this.getX() + 6;
                int right = this.getX() + this.width - 6;
                int trackY = this.getY() + this.height - 5;
                g.fill(left, trackY, right, trackY + 3, 0xFF45454F);
                int knob = left + (int) ((right - left) * progress);
                g.fill(left, trackY, knob, trackY + 3, 0xFF70B8FF);
                g.fill(knob - 2, trackY - 3, knob + 3, trackY + 6, 0xFFFFFFFF);
            } else {
                g.drawString(Minecraft.getInstance().font, "Нет перематываемого трека", this.getX() + 5,
                        this.getY() + 6, 0xFF9A9A9A, false);
            }
        }

        @Override
        protected void updateWidgetNarration(NarrationElementOutput output) {
            this.defaultButtonNarrationText(output);
        }
    }

'''
if "private void requestRangeMode(int mode)" not in s:
    anchor = "    private void requestPlaylists() {"
    if anchor not in s:
        raise SystemExit("MfaScreen requestPlaylists marker missing")
    s = s.replace(anchor, helpers + anchor, 1)

# Update widget visibility and slider position before widgets render.
if "deleteBtn.visible = tab == 0" not in s:
    anchor = "        super.render(g, mx, my, pt);"
    replacement = """        if (deleteBtn != null) {
            deleteBtn.visible = tab == 0 && list != null && list.current != null
                    && list.current.packet != null && list.current.packet.type == 1;
        }
        if (seekSlider != null) {
            seekSlider.visible = tab != 2 && MfaClient.playbackDurationMs > 0L;
            seekSlider.syncFromServer();
        }
        super.render(g, mx, my, pt);
        if (rangeButtons[3] != null) {
            int selected = Math.max(0, Math.min(4, MfaClient.rangeMode));
            Button active = rangeButtons[selected];
            int bx = active.getX();
            int by = active.getY();
            g.fill(bx - 1, by - 1, bx + active.getWidth() + 1, by + 1, 0xFF70B8FF);
            g.fill(bx - 1, by + active.getHeight() - 1, bx + active.getWidth() + 1,
                    by + active.getHeight() + 1, 0xFF70B8FF);
            Button protectedButton = rangeButtons[3];
            int gx = protectedButton.getX();
            int gy = protectedButton.getY();
            if (!rangeGlassOpen) {
                // A visible translucent glass pane covers the 8k control until the first click.
                g.fill(gx, gy, gx + protectedButton.getWidth(), gy + protectedButton.getHeight(), 0xAAB8DCEB);
                g.fill(gx + 1, gy + 1, gx + protectedButton.getWidth() - 1, gy + 3, 0xDDF4FFFF);
                g.fill(gx + 1, gy + protectedButton.getHeight() - 3,
                        gx + protectedButton.getWidth() - 1, gy + protectedButton.getHeight() - 1, 0x6680A8C0);
                g.drawCenteredString(this.font, "◇", gx + protectedButton.getWidth() / 2,
                        gy + 5, 0xFF27445A);
                if (mx >= gx && mx <= gx + protectedButton.getWidth()
                        && my >= gy && my <= gy + protectedButton.getHeight()) {
                    g.renderTooltip(this.font,
                            Component.literal("Защита: 8192 блока. Нажми, чтобы откинуть стекло; затем нажми ещё раз."),
                            mx, my);
                }
            }
        }"""
    if anchor not in s:
        raise SystemExit("MfaScreen render tail marker missing")
    s = s.replace(anchor, replacement, 1)

# Keep the status line above the seek slider.
s = s.replace("g.drawString(this.font, st.isEmpty() ? \"Выберите файл и загрузите на сервер\" : st, x0 + 8, y0 + 238, 0xE0E0E0, false);",
              "g.drawString(this.font, st.isEmpty() ? \"Выберите файл и загрузите на сервер\" : st, x0 + 8, y0 + 218, 0xE0E0E0, false);")
s = s.replace("g.drawString(this.font, status, x0 + 8, y0 + 238, 0xE0E0E0, false);",
              "g.drawString(this.font, status, x0 + 8, y0 + 218, 0xE0E0E0, false);")

write(screen, s)

# 8) Add concise documentation to the project status files.
for filename in ("README.md", "BUILD_STATUS.md"):
    path = root / filename
    if path.exists():
        content = read(path)
        heading = "## Feature batch: safe file deletion, range modes and seek"
        if heading not in content:
            content += ("\n\n" + heading + "\n\n"
                "The History clear button is moved above the Secret Slot control. The Files tab has a confirmation-protected "
                "delete action; the server refuses deletion while a file is playing or referenced by an IAM music entry, "
                "then removes only the selected MFA upload and its library record. Per-player range modes are 1024, 2048, "
                "4096, 8192 and 16384 blocks; 8192 is covered by a visible glass pane with a hover warning and requires "
                "one click to uncover and a second to select. 16384 requires three clicks and a separate confirmation. "
                "The IAM boombox seek slider polls the authoritative server position and uses IAM's seek API. "
                "Runtime performance and multiplayer synchronization still require in-game testing.\n")
            write(path, content)

print("Applied safe file deletion, five range modes, real IAM seek and History button layout fix")

# Final compact playback layout: seek slider sits beside the right-side controls.
# Keep the History clear action below Refresh and above Secret Slot.
