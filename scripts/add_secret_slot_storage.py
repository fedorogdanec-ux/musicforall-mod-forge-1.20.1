from pathlib import Path

root = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server")
root.mkdir(parents=True, exist_ok=True)
target = root / "SecretBoomboxStorage.java"
if target.exists():
    raise SystemExit("SecretBoomboxStorage.java already exists; refusing to overwrite")

target.write_text("""package dev.arkadievka.musicforall.server;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;

/**
 * Persistent per-player storage for the future MFA secret boombox slot.
 * This class intentionally does not register a ringer or move items yet:
 * playback remains on the proven IAM boombox path until the custom ringer
 * is implemented and tested.
 */
public final class SecretBoomboxStorage {
    private static final String ROOT_KEY = "musicforall";
    private static final String SLOT_KEY = "secret_boombox";

    private SecretBoomboxStorage() {}

    private static CompoundTag root(ServerPlayer player) {
        CompoundTag persistent = player.getPersistentData();
        if (!persistent.contains(ROOT_KEY, CompoundTag.TAG_COMPOUND)) {
            persistent.put(ROOT_KEY, new CompoundTag());
        }
        return persistent.getCompound(ROOT_KEY);
    }

    public static boolean has(ServerPlayer player) {
        CompoundTag root = root(player);
        return root.contains(SLOT_KEY, CompoundTag.TAG_COMPOUND)
                && !ItemStack.of(root.getCompound(SLOT_KEY)).isEmpty();
    }

    public static ItemStack get(ServerPlayer player) {
        CompoundTag root = root(player);
        if (!root.contains(SLOT_KEY, CompoundTag.TAG_COMPOUND)) {
            return ItemStack.EMPTY;
        }
        return ItemStack.of(root.getCompound(SLOT_KEY));
    }

    public static void set(ServerPlayer player, ItemStack stack) {
        CompoundTag root = root(player);
        if (stack == null || stack.isEmpty()) {
            root.remove(SLOT_KEY);
        } else {
            root.put(SLOT_KEY, stack.copy().save(new CompoundTag()));
        }
        player.getPersistentData().put(ROOT_KEY, root);
    }

    public static void clear(ServerPlayer player) {
        set(player, ItemStack.EMPTY);
    }
}
""", encoding="utf-8")
print("Added persistent secret-slot storage helper")
