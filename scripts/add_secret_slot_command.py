from pathlib import Path

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall")
pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")
if "onSecretSlotRequest" not in s:
    s = s.replace(
        "import dev.felnull.imp.music.resource.MusicSource;",
        "import dev.felnull.imp.music.resource.MusicSource;\\n"
        "import dev.felnull.imp.block.IMPBlocks;\\n"
        "import dev.felnull.imp.item.BoomboxItem;"
    )
    marker = "    public static void onStopRequest(ServerPlayer p) {"
    method = r'''    /**
     * Toggle the real IAM boombox between the player's inventory and MFA's
     * persistent secret slot. The custom IAM ringer remains server-managed.
     */
    public static void onSecretSlotRequest(ServerPlayer p) {
        ensureInit();
        if (!canPlay(p)) {
            p.sendSystemMessage(Component.literal("§c[MFA] Недостаточно прав"));
            return;
        }
        try {
            if (SecretBoomboxStorage.has(p)) {
                var hidden = SecretBoomboxStorage.get(p);
                SecretBoomboxStorage.clear(p);
                if (!p.getInventory().add(hidden)) {
                    SecretBoomboxStorage.set(p, hidden);
                    p.sendSystemMessage(Component.literal("§c[MFA] Нет места в инвентаре. Бумбокс остался в секретном слоте."));
                    return;
                }
                p.sendSystemMessage(Component.literal("§a[MFA] Бумбокс возвращён в инвентарь."));
                return;
            }
            int found = -1;
            for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
                var stack = p.getInventory().getItem(i);
                if (!stack.isEmpty() && stack.getItem() == IMPBlocks.BOOMBOX.get().asItem()) {
                    found = i;
                    break;
                }
            }
            if (found < 0) {
                p.sendSystemMessage(Component.literal("§e[MFA] Секретный слот пуст. Положи IAM-бумбокс в инвентарь и повтори /mfa secret."));
                return;
            }
            var boombox = p.getInventory().getItem(found).copy();
            UUID ringerId = UUID.nameUUIDFromBytes(
                    ("MusicForAll-Secret-Boombox-" + p.getUUID()).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            BoomboxItem.setRingerUUID(boombox, ringerId);
            SecretBoomboxStorage.set(p, boombox);
            p.getInventory().setItem(found, net.minecraft.world.item.ItemStack.EMPTY);
            MusicRingManager manager = MusicRingManager.getInstance();
            if (manager.hasRinger(p.serverLevel(), ringerId)) {
                manager.restartRinger(p.serverLevel(), ringerId);
            } else {
                manager.addRinger(p.serverLevel(), new MfaSecretBoomboxRinger(p, boombox, ringerId));
            }
            p.sendSystemMessage(Component.literal("§a[MFA] Бумбокс убран в секретный слот и подключён к IAM. Другие игроки должны слышать звук."));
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
        '.then(Commands.literal("secret").executes(MfaCommands::secret))\\n'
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
        note = "\\n\\n## Secret boombox slot (initial command workflow)\\n\\n/mfa secret moves an IAM boombox from the player's inventory into persistent per-player storage and registers an MFA IAM-compatible ringer for that hidden stack. Calling the command again returns the boombox to the inventory. This is the first command-driven storage workflow; a dedicated graphical screen and automatic ringer reattachment after reconnect/respawn are not yet implemented. Test on a backup world first.\\n"
        if "## Secret boombox slot (initial command workflow)" not in text:
            path.write_text(text + note, encoding="utf-8")

print("Added /mfa secret inventory <-> persistent slot toggle")