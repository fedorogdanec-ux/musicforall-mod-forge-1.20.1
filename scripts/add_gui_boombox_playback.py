from pathlib import Path

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall")
pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")

if "onBoomboxLibraryRequest" not in s:
    marker = "    public static void onStopRequest(ServerPlayer p) {"
    method = r'''    /**
     * Main GUI playback path: play library and IAM playlist tracks through the
     * same stable IAM boombox that was validated by the secret-slot bridge.
     */
    public static void onBoomboxLibraryRequest(ServerPlayer p, byte type, String arg, float volume) {
        ensureInit();
        if (!canPlay(p)) {
            p.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав"));
            return;
        }
        if (arg == null || arg.length() > 8192 || !Float.isFinite(volume)) {
            p.sendSystemMessage(Component.literal("§c[MFA] Некорректные параметры воспроизведения"));
            return;
        }

        try {
            Music music;
            if (type == 1) {
                LibEntry entry = findByUuid(arg);
                if (entry == null) {
                    p.sendSystemMessage(Component.literal("§c[MFA] Файл не найден в библиотеке."));
                    return;
                }
                MusicSource source = new MusicSource("http", MfaHttpServer.urlFor(entry.uuid), entry.durationMs);
                music = new Music(UUID.randomUUID(), entry.name, "Music For All", source,
                        ImageInfo.EMPTY, p.getUUID(), System.currentTimeMillis());
            } else if (type == 2) {
                music = MusicSaveData.get(p.server).getMusics().get(UUID.fromString(arg));
                if (music == null) {
                    p.sendSystemMessage(Component.literal("§c[MFA] Трек IAM не найден."));
                    return;
                }
            } else {
                // URL playback remains on the existing path until internet playback is revisited.
                onPlayRequest(p, type, arg, volume);
                return;
            }

            ServerLevel level = p.serverLevel();
            stopLevel(level);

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
                    p.sendSystemMessage(Component.literal("§c[MFA] Нет места для бумбокса Music For All."));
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
                p.sendSystemMessage(Component.literal("§c[MFA] Не удалось получить бумбокс Music For All."));
                return;
            }

            BoomboxItem.setRingerUUID(boombox, ringerId);
            ItemStack cassette = new ItemStack(IMPItems.CASSETTE_TAPE.get());
            CassetteTapeItem.setMusic(cassette, music);

            BoomboxData data = BoomboxItem.getData(boombox);
            data.setCassetteTape(cassette);
            data.setMusicPosition(0L);
            data.setMonitorType(BoomboxData.MonitorType.PLAYBACK);
            data.setVolume(Math.max(1, Math.min(1000, Math.round(600.0f * volume))));
            data.setPower(true);
            data.setPlaying(true);
            BoomboxItem.setData(boombox, data);

            if (hidden) SecretBoomboxStorage.set(p, boombox);

            MusicRingManager manager = MusicRingManager.getInstance();
            if (manager.hasRinger(level, ringerId)) {
                manager.restartRinger(level, ringerId);
            } else {
                manager.addRinger(level, new dev.felnull.imp.item.BoomboxEntityRinger(p, ringerId));
            }

            p.sendSystemMessage(Component.literal("§a[MFA] Запущено через IAM: " + music.getName()));
        } catch (Throwable t) {
            p.sendSystemMessage(Component.literal("§c[MFA] Ошибка запуска IAM-бумбокса: "
                    + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage())));
        }
    }

    /** Stop the same per-player IAM boombox used by the GUI playback path. */
    public static void onBoomboxStopRequest(ServerPlayer p) {
        ensureInit();
        if (!canPlay(p)) {
            p.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав"));
            return;
        }
        UUID ringerId = UUID.nameUUIDFromBytes(
                ("MusicForAll-IAM-Boombox-" + p.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
        var ringer = MusicRingManager.getInstance().getRinger(ringerId);
        if (ringer != null) ringer.setRingerPlaying(false);
        stopLevel(p.serverLevel());
        p.sendSystemMessage(Component.literal(ringer == null
                ? "§e[MFA] Активный бумбокс Music For All не найден."
                : "§a[MFA] Воспроизведение остановлено."));
    }

'''
    if marker not in s:
        raise SystemExit("PlaybackManager stop marker missing")
    s = s.replace(marker, method + marker)
    pm.write_text(s, encoding="utf-8")

packet = base / "net/PlayRequestPacket.java"
ps = packet.read_text(encoding="utf-8")
old = "        if (p != null) PlaybackManager.onPlayRequest(p, msg.type, msg.arg, msg.volume);"
new = """        if (p != null) {
            if (msg.type == 1 || msg.type == 2) {
                PlaybackManager.onBoomboxLibraryRequest(p, msg.type, msg.arg, msg.volume);
            } else {
                PlaybackManager.onPlayRequest(p, msg.type, msg.arg, msg.volume);
            }
        }"""
if old in ps:
    ps = ps.replace(old, new)
elif "onBoomboxLibraryRequest" not in ps:
    raise SystemExit("PlayRequestPacket handler marker missing")
packet.write_text(ps, encoding="utf-8")

stop_packet = base / "net/StopRequestPacket.java"
ss = stop_packet.read_text(encoding="utf-8")
old = "if (p != null) PlaybackManager.onStopRequest(p);"
new = "if (p != null) PlaybackManager.onBoomboxStopRequest(p);"
if old in ss:
    ss = ss.replace(old, new)
elif "onBoomboxStopRequest" not in ss:
    raise SystemExit("StopRequestPacket handler marker missing")
stop_packet.write_text(ss, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / filename
    if path.exists():
        content = path.read_text(encoding="utf-8")
        note = (
            "\n\n## GUI playback uses the tested IAM boombox\n\n"
            "The GUI Play action for uploaded library tracks and IAM playlist tracks now routes through "
            "the stable per-player IAM boombox and secret-slot lookup bridge. The Stop action targets that "
            "same ringer. Track names are transported by file/track UUID, so spaces and punctuation in "
            "display names do not require command-line quoting. URL playback remains on the previous path "
            "while internet playback is deferred. Runtime testing is required.\n"
        )
        if "## GUI playback uses the tested IAM boombox" not in content:
            path.write_text(content + note, encoding="utf-8")

print("Connected GUI play/stop to the stable IAM boombox playback path")
