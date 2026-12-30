from pathlib import Path

root = Path("extracted/mfa_work")
java = root / "src/main/java/dev/arkadievka/musicforall"
server = java / "server"
server.mkdir(parents=True, exist_ok=True)

# Keep the secret ItemStack as a live server-side object so IAM's normal
# BoomboxData mutations update the same object. Flush it periodically to NBT.
storage = server / "SecretBoomboxStorage.java"
storage.write_text("""package dev.arkadievka.musicforall.server;

import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

public final class SecretBoomboxStorage {
    private static final String ROOT_KEY = "musicforall";
    private static final String SLOT_KEY = "secret_boombox";
    private static final Map<UUID, ItemStack> CACHE = new ConcurrentHashMap<>();

    private SecretBoomboxStorage() {}

    private static CompoundTag root(ServerPlayer player) {
        CompoundTag persistent = player.getPersistentData();
        if (!persistent.contains(ROOT_KEY, 10)) {
            persistent.put(ROOT_KEY, new CompoundTag());
        }
        return persistent.getCompound(ROOT_KEY);
    }

    public static boolean has(ServerPlayer player) {
        ItemStack cached = CACHE.get(player.getUUID());
        if (cached != null) return !cached.isEmpty();
        CompoundTag tag = root(player);
        return tag.contains(SLOT_KEY, 10) && !ItemStack.of(tag.getCompound(SLOT_KEY)).isEmpty();
    }

    public static ItemStack get(ServerPlayer player) {
        UUID id = player.getUUID();
        ItemStack cached = CACHE.get(id);
        if (cached != null) return cached;
        CompoundTag tag = root(player);
        if (!tag.contains(SLOT_KEY, 10)) return ItemStack.EMPTY;
        ItemStack loaded = ItemStack.of(tag.getCompound(SLOT_KEY));
        if (!loaded.isEmpty()) {
            ItemStack previous = CACHE.putIfAbsent(id, loaded);
            return previous == null ? loaded : previous;
        }
        return ItemStack.EMPTY;
    }

    public static void set(ServerPlayer player, ItemStack stack) {
        UUID id = player.getUUID();
        CompoundTag tag = root(player);
        if (stack == null || stack.isEmpty()) {
            CACHE.remove(id);
            tag.remove(SLOT_KEY);
        } else {
            ItemStack live = stack.copy();
            CACHE.put(id, live);
            tag.put(SLOT_KEY, live.save(new CompoundTag()));
        }
        player.getPersistentData().put(ROOT_KEY, tag);
    }

    public static void flush(ServerPlayer player) {
        ItemStack live = CACHE.get(player.getUUID());
        if (live == null || live.isEmpty()) return;
        CompoundTag tag = root(player);
        tag.put(SLOT_KEY, live.save(new CompoundTag()));
        player.getPersistentData().put(ROOT_KEY, tag);
    }

    public static void clear(ServerPlayer player) {
        set(player, ItemStack.EMPTY);
    }
}
""", encoding="utf-8")

# Use IAM's native ringer. The Mixin below teaches its normal item lookup
# to also find the same special UUID in MFA's secret slot.
pm = server / "PlaybackManager.java"
s = pm.read_text(encoding="utf-8")
if "new MfaSecretBoomboxRinger(p, ringerId)" in s:
    s = s.replace("new MfaSecretBoomboxRinger(p, ringerId)",
                  "new dev.felnull.imp.item.BoomboxEntityRinger(p, ringerId)")
if "new MfaSecretBoomboxRinger" in s:
    raise SystemExit("Could not replace every custom secret ringer constructor")
if "import dev.felnull.imp.item.BoomboxEntityRinger;" not in s:
    s = s.replace("import dev.felnull.imp.music.resource.MusicSource;",
                  "import dev.felnull.imp.music.resource.MusicSource;\nimport dev.felnull.imp.item.BoomboxEntityRinger;")
pm.write_text(s, encoding="utf-8")

# Mixin: intercept IAM's private getBoombox() lookup and return the live
# secret-slot stack only when its UUID matches this exact IAM ringer.
mixin_dir = java / "mixin"
mixin_dir.mkdir(parents=True, exist_ok=True)
(mixin_dir / "BoomboxEntityRingerMixin.java").write_text("""package dev.arkadievka.musicforall.mixin;

import dev.arkadievka.musicforall.server.SecretBoomboxStorage;
import dev.felnull.imp.item.BoomboxEntityRinger;
import dev.felnull.imp.item.BoomboxItem;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

import java.util.UUID;

@Mixin(value = BoomboxEntityRinger.class, remap = false)
public abstract class BoomboxEntityRingerMixin {
    @Shadow @Final private Entity entity;
    @Shadow @Final private UUID uuid;

    @Inject(method = "getBoombox", at = @At("HEAD"), cancellable = true, remap = false)
    private void musicforall$findSecretSlot(CallbackInfoReturnable<ItemStack> cir) {
        if (!(entity instanceof ServerPlayer player)) return;
        ItemStack hidden = SecretBoomboxStorage.get(player);
        if (!hidden.isEmpty() && uuid.equals(BoomboxItem.getRingerUUID(hidden))) {
            cir.setReturnValue(hidden);
        }
    }
}
""", encoding="utf-8")

(root / "src/main/resources/musicforall.mixins.json").write_text("""{
  "required": true,
  "minVersion": "0.8",
  "package": "dev.arkadievka.musicforall.mixin",
  "compatibilityLevel": "JAVA_17",
  "mixins": ["BoomboxEntityRingerMixin"],
  "injectors": { "defaultRequire": 1 }
}
""", encoding="utf-8")

# Flush live mutations periodically and at logout.
mod = java / "MusicForAll.java"
s = mod.read_text(encoding="utf-8")
if "import net.minecraftforge.event.TickEvent;" not in s:
    s = s.replace("import net.minecraftforge.event.entity.player.PlayerEvent;",
                  "import net.minecraftforge.event.entity.player.PlayerEvent;\nimport net.minecraftforge.event.TickEvent;\nimport net.minecraft.server.level.ServerPlayer;\nimport dev.arkadievka.musicforall.server.SecretBoomboxStorage;")
if "onSecretBoomboxTick" not in s:
    marker = "    @SubscribeEvent\n    public void onPlayerLogout(PlayerEvent.PlayerLoggedOutEvent event) {"
    method = """    @SubscribeEvent
    public void onSecretBoomboxTick(TickEvent.PlayerTickEvent event) {
        if (event.phase == TickEvent.Phase.END && event.player instanceof ServerPlayer player
                && player.tickCount % 100 == 0) {
            SecretBoomboxStorage.flush(player);
        }
    }

"""
    if marker not in s:
        raise SystemExit("Player logout event marker missing")
    s = s.replace(marker, method + marker)
    s = s.replace("    public void onPlayerLogout(PlayerEvent.PlayerLoggedOutEvent event) {\n        FileTransfer.onPlayerLogout(event.getEntity().getUUID());",
                  "    public void onPlayerLogout(PlayerEvent.PlayerLoggedOutEvent event) {\n        if (event.getEntity() instanceof ServerPlayer player) SecretBoomboxStorage.flush(player);\n        FileTransfer.onPlayerLogout(event.getEntity().getUUID());")
mod.write_text(s, encoding="utf-8")

# Register the Mixin config in the MFA JAR, as IAM does for its own mixins.
gradle = root / "build.gradle"
g = gradle.read_text(encoding="utf-8")
if "repo.spongepowered.org" not in g:
    g = g.replace("mavenCentral()\n}", "mavenCentral()\n    maven { url = 'https://repo.spongepowered.org/repository/maven-public/' }\n}", 1)
if "org.spongepowered:mixin:0.8.5" not in g:
    g = g.replace("dependencies {\n    minecraft", "dependencies {\n    compileOnly 'org.spongepowered:mixin:0.8.5'\n    minecraft")
g = g.replace("jar {\n    finalizedBy 'reobfJar'\n}",
              "jar {\n    manifest { attributes(['MixinConfigs': 'musicforall.mixins.json']) }\n    finalizedBy 'reobfJar'\n}")
gradle.write_text(g, encoding="utf-8")

for filename in ("README.md", "BUILD_STATUS.md"):
    path = root / filename
    if path.exists():
        text = path.read_text(encoding="utf-8")
        note = (
            "\n\n## IAM secret-slot lookup bridge\n\n"
            "IAM's native BoomboxEntityRinger lookup is extended by an MFA Mixin to check the persistent secret slot "
            "for the exact matching ringer UUID. The native IAM ringer is used; its data mutations update a live cached "
            "ItemStack which MFA flushes to player persistent NBT every 100 ticks and on logout. This replaces the "
            "custom ringer path for secret-slot playback. Runtime testing is still required.\n"
        )
        if "## IAM secret-slot lookup bridge" not in text:
            path.write_text(text + note, encoding="utf-8")

print("Added IAM native secret-slot lookup Mixin and persistent live-stack cache")
