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
import dev.felnull.imp.item.CassetteTapeItem;
import dev.felnull.imp.item.IMPItems;
import net.minecraft.world.item.ItemStack;"""
    s = s.replace("import dev.felnull.imp.music.resource.MusicSource;", imports)

    marker = "    public static void onStopRequest(ServerPlayer p) {"
    method = r'''    /**
     * Experimental IAM path. The MFA-owned boombox has one stable UUID and
     * is updated in-place whether it is visible or stored in the secret slot.
     */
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

            UUID ringerId = UUID.nameUUIDFromBytes(
                    ("MusicForAll-IAM-Boombox-" + p.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            boolean hidden = SecretBoomboxStorage.has(p);
            ItemStack boombox = hidden ? SecretBoomboxStorage.get(p) : ItemStack.EMPTY;

            if (boombox.isEmpty()) {
                for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
                    ItemStack candidate = p.getInventory().getItem(i);
                    if (!candidate.isEmpty() && candidate.getItem() == IMPBlocks.BOOMBOX.get().asItem()
                            && ringerId.equals(BoomboxItem.getRingerUUID(candidate))) {
                        boombox = candidate;
                        break;
                    }
                }
            }

            if (boombox.isEmpty()) {
                ItemStack created = new ItemStack(IMPBlocks.BOOMBOX.get());
                BoomboxItem.setRingerUUID(created, ringerId);
                if (!p.getInventory().add(created.copy())) {
                    p.sendSystemMessage(Component.literal("§c[MFA] Нет места в инвентаре для бумбокса Music For All."));
                    return;
                }
                for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
                    ItemStack candidate = p.getInventory().getItem(i);
                    if (!candidate.isEmpty() && candidate.getItem() == IMPBlocks.BOOMBOX.get().asItem()
                            && ringerId.equals(BoomboxItem.getRingerUUID(candidate))) {
                        boombox = candidate;
                        break;
                    }
                }
            }

            if (boombox.isEmpty()) {
                p.sendSystemMessage(Component.literal("§c[MFA] Не удалось найти бумбокс после помещения в инвентарь."));
                return;
            }

            BoomboxItem.setRingerUUID(boombox, ringerId);
            ItemStack cassette = new ItemStack(IMPItems.CASSETTE_TAPE.get());
            CassetteTapeItem.setMusic(cassette, music);

            BoomboxData data = BoomboxItem.getData(boombox);
            data.setCassetteTape(cassette);
            data.setMusicPosition(0L);
            data.setMonitorType(BoomboxData.MonitorType.PLAYBACK);
            data.setVolume(600);
            data.setPower(true);
            data.setPlaying(true);
            BoomboxItem.setData(boombox, data);

            if (hidden) {
                SecretBoomboxStorage.set(p, boombox);
            }

            MusicRingManager manager = MusicRingManager.getInstance();
            if (manager.hasRinger(level, ringerId)) {
                manager.restartRinger(level, ringerId);
            } else {
                manager.addRinger(level, new MfaSecretBoomboxRinger(p, ringerId));
            }
            p.sendSystemMessage(Component.literal("§d[MFA-EXPERIMENT] Трек запущен через бумбокс Music For All: "
                    + entry.name + (hidden ? " (секретный слот)" : "")));
            System.out.println("[MFA-BOOMBOX-TEST] player=" + p.getGameProfile().getName()
                    + " ringer=" + ringerId + " track=" + entry.name
                    + " hidden=" + hidden + " source=" + source.getIdentifier()
                    + " duration=" + source.getDuration());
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
            "\n\n## IAM boombox experiment (secret-slot aware)\n\n"
            "The experimental /mfa testboombox command uses the same MFA-owned IAM boombox in inventory or in the persistent secret slot. "
            "It no longer creates a second item when the MFA boombox is hidden. Playback uses the dynamic MFA IAM-compatible ringer "
            "with a stable per-player UUID. Runtime audio and multiplayer behavior must be verified in-game.\n"
        )
        if "## IAM boombox experiment (secret-slot aware)" not in text:
            path.write_text(text + note, encoding="utf-8")

print("Updated IAM boombox playback to reuse the secret-slot item")
