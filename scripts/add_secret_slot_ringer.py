from pathlib import Path

root = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server")
root.mkdir(parents=True, exist_ok=True)
target = root / "MfaSecretBoomboxRinger.java"
if target.exists():
    raise SystemExit("MfaSecretBoomboxRinger.java already exists; refusing to overwrite")

target.write_text("""package dev.arkadievka.musicforall.server;

import dev.felnull.imp.block.BoomboxData;
import dev.felnull.imp.item.BoomboxItem;
import dev.felnull.imp.block.IMPBlocks;
import dev.felnull.imp.music.tracker.IMPMusicTrackers;
import dev.felnull.imp.music.tracker.MusicTrackerEntry;
import dev.felnull.imp.server.music.ringer.IBoomboxRinger;
import dev.felnull.imp.server.music.ringer.IMusicRinger;
import net.minecraft.network.chat.Component;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.Vec3;

import java.util.UUID;

/**
 * One stable IAM-compatible ringer for the MFA boombox, whether it is visible
 * in inventory or stored in MFA's persistent secret slot.
 */
public final class MfaSecretBoomboxRinger implements IBoomboxRinger {
    private final ServerPlayer player;
    private final UUID uuid;

    public MfaSecretBoomboxRinger(ServerPlayer player, UUID uuid) {
        this.player = player;
        this.uuid = uuid;
    }

    private ItemStack findStack() {
        if (SecretBoomboxStorage.has(player)) {
            ItemStack hidden = SecretBoomboxStorage.get(player);
            if (!hidden.isEmpty() && uuid.equals(BoomboxItem.getRingerUUID(hidden))) {
                return hidden;
            }
        }
        for (int i = 0; i < player.getInventory().getContainerSize(); i++) {
            ItemStack candidate = player.getInventory().getItem(i);
            if (!candidate.isEmpty()
                    && candidate.getItem() == IMPBlocks.BOOMBOX.get().asItem()
                    && uuid.equals(BoomboxItem.getRingerUUID(candidate))) {
                return candidate;
            }
        }
        return ItemStack.EMPTY;
    }

    private void saveStack(ItemStack stack) {
        if (stack == null || stack.isEmpty()) return;
        if (SecretBoomboxStorage.has(player)) {
            ItemStack hidden = SecretBoomboxStorage.get(player);
            if (uuid.equals(BoomboxItem.getRingerUUID(hidden))) {
                SecretBoomboxStorage.set(player, stack);
                return;
            }
        }
        for (int i = 0; i < player.getInventory().getContainerSize(); i++) {
            ItemStack candidate = player.getInventory().getItem(i);
            if (!candidate.isEmpty()
                    && candidate.getItem() == IMPBlocks.BOOMBOX.get().asItem()
                    && uuid.equals(BoomboxItem.getRingerUUID(candidate))) {
                player.getInventory().setItem(i, stack.copy());
                return;
            }
        }
    }

    @Override
    public BoomboxData getRingerBoomboxData() {
        ItemStack stack = findStack();
        if (stack.isEmpty()) stack = new ItemStack(IMPBlocks.BOOMBOX.get());
        final ItemStack activeStack = stack;
        return new BoomboxData(BoomboxItem.getBoomboxTag(activeStack), new BoomboxData.DataAccess() {
            @Override
            public ItemStack getCassetteTape() {
                return BoomboxItem.getCassetteTape(activeStack);
            }

            @Override
            public ItemStack getAntenna() {
                return BoomboxItem.getAntenna(activeStack);
            }

            @Override
            public boolean isPowered() {
                return BoomboxItem.isPowered(activeStack);
            }

            @Override
            public void setPower(boolean powered) {
                BoomboxItem.setPower(activeStack, powered);
                saveStack(activeStack);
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
                BoomboxItem.setCassetteTape(activeStack, cassette);
                saveStack(activeStack);
            }

            @Override
            public void dataUpdate(BoomboxData data) {
                BoomboxItem.setData(activeStack, data);
                saveStack(activeStack);
            }
        });
    }

    @Override
    public Component getRingerName() {
        return Component.literal("Music For All — Boombox");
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
        return player.isAlive() && !player.isRemoved() && !findStack().isEmpty();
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

print("Added inventory/secret-slot persistent IAM ringer")
