from pathlib import Path

root = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server")
root.mkdir(parents=True, exist_ok=True)
target = root / "MfaSecretBoomboxRinger.java"
if target.exists():
    raise SystemExit("MfaSecretBoomboxRinger.java already exists; refusing to overwrite")

target.write_text("""package dev.arkadievka.musicforall.server;

import dev.felnull.imp.block.BoomboxData;
import dev.felnull.imp.item.BoomboxItem;
import dev.felnull.imp.music.tracker.IMPMusicTrackers;
import dev.felnull.imp.music.tracker.MusicTrackerEntry;
import dev.felnull.imp.server.music.ringer.IBoomboxRinger;
import dev.felnull.imp.server.music.ringer.IMusicRinger;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.Vec3;

import java.util.UUID;

/**
 * IAM-compatible ringer backed by the player's persistent MFA secret slot.
 * Every BoomboxData update is written back to the persistent ItemStack.
 */
public final class MfaSecretBoomboxRinger implements IBoomboxRinger {
    private final ServerPlayer player;
    private final UUID uuid;
    private final ItemStack stack;

    public MfaSecretBoomboxRinger(ServerPlayer player, ItemStack stack, UUID uuid) {
        this.player = player;
        this.stack = stack.copy();
        this.uuid = uuid;
        BoomboxItem.setRingerUUID(this.stack, uuid);
        SecretBoomboxStorage.set(player, this.stack);
    }

    @Override
    public BoomboxData getRingerBoomboxData() {
        return new BoomboxData(BoomboxItem.getBoomboxTag(stack), new BoomboxData.DataAccess() {
            @Override
            public ItemStack getCassetteTape() {
                return BoomboxItem.getCassetteTape(stack);
            }

            @Override
            public ItemStack getAntenna() {
                return BoomboxItem.getAntenna(stack);
            }

            @Override
            public boolean isPowered() {
                return BoomboxItem.isPowered(stack);
            }

            @Override
            public void setPower(boolean powered) {
                BoomboxItem.setPower(stack, powered);
                SecretBoomboxStorage.set(player, stack);
            }

            @Override
            public IMusicRinger getRinger() {
                return MfaSecretBoomboxRinger.this;
            }

            @Override
            public Vec3 getPosition() {
                return player.position();
            }

            @Override
            public void setCassetteTape(ItemStack cassette) {
                BoomboxItem.setCassetteTape(stack, cassette);
                SecretBoomboxStorage.set(player, stack);
            }

            @Override
            public void dataUpdate(BoomboxData data) {
                BoomboxItem.setData(stack, data);
                SecretBoomboxStorage.set(player, stack);
            }
        });
    }

    @Override
    public Component getRingerName() {
        return Component.literal("Music For All — Secret Boombox");
    }

    @Override
    public ServerLevel getRingerLevel() {
        return player.serverLevel();
    }

    @Override
    public UUID getRingerUUID() {
        return uuid;
    }

    @Override
    public boolean exists() {
        return player.isAlive() && !player.isRemoved() && SecretBoomboxStorage.has(player);
    }

    @Override
    public MusicTrackerEntry getRingerTracker() {
        return IMPMusicTrackers.createEntityTracker(player, getRingerVolume(), getRingerRange());
    }

    @Override
    public Vec3 getRingerSpatialPosition() {
        return player.position();
    }
}
""", encoding="utf-8")

print("Added IAM-compatible custom ringer for persistent secret slot")
