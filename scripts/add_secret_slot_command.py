from pathlib import Path

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall")
pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")
if "onSecretSlotRequest" not in s:
    s = s.replace(
        "import dev.felnull.imp.music.resource.MusicSource;",
        "import dev.felnull.imp.music.resource.MusicSource;\n"
        "import dev.felnull.imp.block.IMPBlocks;\n"
        "import dev.felnull.imp.item.BoomboxItem;"
    )
    marker = "    public static void onStopRequest(ServerPlayer p) {"
    method = r'''    /**
     * Toggle the MFA-owned IAM boombox between inventory and persistent storage.
     * The same stable UUID and ringer instance are used in both locations.
     */
    public static void onSecretSlotRequest(ServerPlayer p) {
        ensureInit();
        if (!canPlay(p)) {
            p.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав"));
            return;
        }
        try {
            UUID ringerId = UUID.nameUUIDFromBytes(
                    ("MusicForAll-IAM-Boombox-" + p.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            if (SecretBoomboxStorage.has(p)) {
                var hidden = SecretBoomboxStorage.get(p);
                if (hidden.isEmpty()) {
                    SecretBoomboxStorage.clear(p);
                    p.sendSystemMessage(Component.literal("§e[MFA] Секретный слот пуст."));
                    return;
                }
                BoomboxItem.setRingerUUID(hidden, ringerId);
                if (!p.getInventory().add(hidden)) {
                    p.sendSystemMessage(Component.literal("§c[MFA] Нет места в инвентаре. Бумбокс остался в секретном слоте."));
                    return;
                }
                SecretBoomboxStorage.clear(p);
                p.sendSystemMessage(Component.literal("§a[MFA] Бумбокс возвращён в инвентарь. Воспроизведение не должно прерываться."));
                return;
            }

            int found = -1;
            for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
                var stack = p.getInventory().getItem(i);
                if (!stack.isEmpty() && stack.getItem() == IMPBlocks.BOOMBOX.get().asItem()
                        && ringerId.equals(BoomboxItem.getRingerUUID(stack))) {
                    found = i;
                    break;
                }
            }
            if (found < 0) {
                p.sendSystemMessage(Component.literal("§e[MFA] Не найден бумбокс Music For All. Сначала запусти /mfa testboombox с названием трека."));
                return;
            }

            var boombox = p.getInventory().getItem(found).copy();
            BoomboxItem.setRingerUUID(boombox, ringerId);
            SecretBoomboxStorage.set(p, boombox);
            p.getInventory().setItem(found, net.minecraft.world.item.ItemStack.EMPTY);

            MusicRingManager manager = MusicRingManager.getInstance();
            if (manager.hasRinger(p.serverLevel(), ringerId)) {
                manager.restartRinger(p.serverLevel(), ringerId);
            } else {
                manager.addRinger(p.serverLevel(), new MfaSecretBoomboxRinger(p, ringerId));
            }
            p.sendSystemMessage(Component.literal("§a[MFA] Бумбокс Music For All помещён в секретный слот. IAM-рингер сохранён."));
        } catch (Throwable t) {
            p.sendSystemMessage(Component.literal("§c[MFA] Ошибка секретного слота: "
                    + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage())));
            t.printStackTrace();
        }
    }

'''
    if marker not in s:
        raise SystemExit("PlaybackManager stop marker missing")
    s = s.replace(marker, method + marker)
    pm.write_text(s, encoding="utf-8")

cmd = base / "server/commands/MfaCommands.java"
s = cmd.read_text(encoding="utf-8")
if 'Commands.literal("secret")' not in s:
    s = s.replace(
        '.then(Commands.literal("stop")',
        '.then(Commands.literal("secret").executes(MfaCommands::secret))\n'
        '                .then(Commands.literal("stop")'
    )
    marker = "    private static int stop(CommandContext<CommandSourceStack> ctx) {"
    method = '''    private static int secret(CommandContext<CommandSourceStack> ctx) {
        ServerPlayer p = ctx.getSource().getPlayer();
        if (p == null) {
            ctx.getSource().sendFailure(Component.literal("Эта команда доступна только игроку."));
            return 0;
        }
        PlaybackManager.onSecretSlotRequest(p);
        return 1;
    }

'''
    if marker not in s:
        raise SystemExit("MfaCommands stop method marker missing")
    s = s.replace(marker, method + marker)
    cmd.write_text(s, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / filename
    if path.exists():
        text = path.read_text(encoding="utf-8")
        note = "\n\n## Secret boombox slot (stable ringer integration)\n\n/mfa secret toggles the MFA-owned IAM boombox between inventory and persistent per-player storage. The same stable UUID and dynamic IAM-compatible ringer are used in both locations. Ordinary IAM boomboxes are not eligible for the secret slot. The playback command updates the hidden boombox instead of creating a duplicate. Runtime behavior must be verified in-game.\n"
        if "## Secret boombox slot (stable ringer integration)" not in text:
            path.write_text(text + note, encoding="utf-8")

print("Integrated /mfa secret with the stable MFA-owned boombox")
