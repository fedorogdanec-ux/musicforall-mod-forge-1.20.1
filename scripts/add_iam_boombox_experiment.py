from pathlib import Path

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall")
pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")

if "onBoomboxTestRequest" not in s:
    imports = """import dev.felnull.imp.music.resource.MusicSource;
import dev.felnull.imp.music.resource.Music;
import dev.felnull.imp.music.resource.ImageInfo;
import dev.felnull.imp.block.BoomboxData;
import dev.felnull.imp.block.IMPBlocks;
import dev.felnull.imp.item.BoomboxItem;
import dev.felnull.imp.item.BoomboxEntityRinger;
import dev.felnull.imp.item.CassetteTapeItem;
import dev.felnull.imp.item.IMPItems;
import net.minecraft.world.item.ItemStack;"""
    s = s.replace("import dev.felnull.imp.music.resource.MusicSource;", imports)

    marker = "    public static void onStopRequest(ServerPlayer p) {"
    method = r'''    /** Experimental path: use IAM's own cassette + inventory boombox ringer. */
    public static void onBoomboxTestRequest(ServerPlayer p, String trackName) {
        ensureInit();
        if (!canPlay(p)) {
            p.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав"));
            return;
        }
        LibEntry entry = findByName(trackName);
        if (entry == null) {
            p.sendSystemMessage(Component.literal("§c[MFA] Файл не найден. /mfa list"));
            return;
        }
        try {
            ServerLevel level = p.serverLevel();
            stopLevel(level);

            MusicSource source = new MusicSource("http", MfaHttpServer.urlFor(entry.uuid), entry.durationMs);
            Music music = new Music(UUID.randomUUID(), entry.name, "Music For All", source,
                    ImageInfo.EMPTY, p.getUUID(), System.currentTimeMillis());

            ItemStack cassette = new ItemStack(IMPItems.CASSETTE_TAPE.get());
            CassetteTapeItem.setMusic(cassette, music);

            // Stable per-player UUID: repeated commands update/restart one IAM ringer.
            UUID ringerId = UUID.nameUUIDFromBytes(
                    ("MusicForAll-IAM-Boombox-" + p.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            ItemStack boombox = ItemStack.EMPTY;
            for (ItemStack stack : p.getInventory().items) {
                if (!stack.isEmpty() && stack.getItem() == IMPBlocks.BOOMBOX.get().asItem()
                        && ringerId.equals(BoomboxItem.getRingerUUID(stack))) {
                    boombox = stack;
                    break;
                }
            }
            if (boombox.isEmpty()) {
                boombox = new ItemStack(IMPBlocks.BOOMBOX.get());
                BoomboxItem.setRingerUUID(boombox, ringerId);
                if (!p.getInventory().add(boombox)) {
                    p.sendSystemMessage(Component.literal("§c[MFA] Нет места в инвентаре для экспериментального бумбокса."));
                    return;
                }
            }

            BoomboxData data = BoomboxItem.getData(boombox);
            data.setCassetteTape(cassette);
            data.setMusicPosition(0L); // Never inherit the previous track's saved position.
            data.setMonitorType(BoomboxData.MonitorType.PLAYBACK);
            data.setVolume(600); // 200% of IAM's normal 300 volume
            data.setPower(true);
            data.setPlaying(true);
            BoomboxItem.setData(boombox, data);

            MusicRingManager manager = MusicRingManager.getInstance();
            if (manager.hasRinger(level, ringerId)) {
                manager.restartRinger(level, ringerId);
            } else {
                manager.addRinger(level, new BoomboxEntityRinger(p, ringerId));
            }
            p.sendSystemMessage(Component.literal("§d[MFA-EXPERIMENT] IAM-бумбокс выдан и привязан к игроку. Трек: "
                    + entry.name + ". Проверьте звук у обоих игроков."));
            System.out.println("[MFA-BOOMBOX-TEST] player=" + p.getGameProfile().getName()
                    + " ringer=" + ringerId + " track=" + entry.name
                    + " source=" + source.getIdentifier() + " duration=" + source.getDuration());
        } catch (Throwable t) {
            p.sendSystemMessage(Component.literal("§c[MFA-EXPERIMENT] Ошибка IAM-бумбокса: "
                    + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage())));
            t.printStackTrace();
        }
    }

'''
    if marker not in s:
        raise SystemExit("PlaybackManager insertion marker missing")
    s = s.replace(marker, method + marker)
    pm.write_text(s, encoding="utf-8")

cmd = base / "server/commands/MfaCommands.java"
s = cmd.read_text(encoding="utf-8")
if "testboombox" not in s:
    needle = '.then(Commands.literal("stop")'
    s = s.replace(needle, '''.then(Commands.literal("testboombox")
                        .then(Commands.argument("name", StringArgumentType.string())
                                .suggests(FILES)
                                .executes(MfaCommands::testBoombox)))
                ''' + needle)
    marker = "    private static int stop(CommandContext<CommandSourceStack> ctx) {"
    method = '''    private static int testBoombox(CommandContext<CommandSourceStack> ctx) {
        ServerPlayer p = ctx.getSource().getPlayer();
        if (p == null) {
            ctx.getSource().sendFailure(Component.literal("Эта команда доступна только игроку."));
            return 0;
        }
        PlaybackManager.onBoomboxTestRequest(p, StringArgumentType.getString(ctx, "name"));
        return 1;
    }

'''
    if marker not in s:
        raise SystemExit("MfaCommands insertion marker missing")
    s = s.replace(marker, method + marker)
    cmd.write_text(s, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / filename
    if path.exists():
        text = path.read_text(encoding="utf-8")
        note = (
            "\n\n## IAM boombox experiment (experimental, not yet validated in-game)\n\n"
            "A separate /mfa testboombox command creates a real IAM cassette containing the selected MFA HTTP source, "
            "puts it into a real IAM boombox item, gives the boombox to the player, and registers IAM's "
            "BoomboxEntityRinger. The item is visible for this experiment; hiding it in a future secret GUI slot "
            "is deferred until audio is proven. /mfa stop does not remove this experimental item/ringer.\n"
        )
        if "## IAM boombox experiment" not in text:
            path.write_text(text + note, encoding="utf-8")

print("IAM boombox experiment patch applied")
