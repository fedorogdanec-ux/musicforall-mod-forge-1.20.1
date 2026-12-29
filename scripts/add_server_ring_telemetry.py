from pathlib import Path

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server")
diag = base / "MfaDiagnostics.java"
s = diag.read_text(encoding="utf-8")

if "logPeriodicRingState" not in s:
    s = s.replace(
        "import net.minecraft.server.level.ServerPlayer;",
        "import net.minecraft.server.level.ServerPlayer;\n"
        "import net.minecraftforge.event.TickEvent;\n"
        "import net.minecraftforge.eventbus.api.SubscribeEvent;\n"
        "import net.minecraftforge.fml.common.Mod;\n"
        "import net.minecraft.server.level.ServerLevel;"
    )
    s = s.replace(
        "public final class MfaDiagnostics {",
        '@Mod.EventBusSubscriber(modid = "musicforall")\npublic final class MfaDiagnostics {'
    )
    marker = "    private MfaDiagnostics() {}"
    methods = r'''
    private static long lastPeriodicLog = Long.MIN_VALUE;

    @SubscribeEvent
    public static void onLevelTick(TickEvent.LevelTickEvent event) {
        if (event.phase != TickEvent.Phase.END || !(event.level instanceof ServerLevel level)) return;
        long tick = level.getGameTime();
        if (tick % 100L != 0L || tick == lastPeriodicLog) return;
        lastPeriodicLog = tick;
        logPeriodicRingState(level);
    }

    private static void logPeriodicRingState(ServerLevel level) {
        try {
            MusicRing ring = MusicRingManager.getInstance().getMusicRing(level);
            if (ring == null) {
                System.out.println("[MFA-RING-DIAG] dimension=" + level.dimension()
                        + " ring=null tick=" + level.getGameTime());
                return;
            }
            System.out.println("[MFA-RING-DIAG] dimension=" + level.dimension()
                    + " tick=" + level.getGameTime()
                    + " ringClass=" + ring.getClass().getName()
                    + " ringers=" + ring.getRingers().size());
            Field infosField = findField(ring.getClass(), "playerInfos");
            if (infosField == null) {
                System.out.println("[MFA-RING-DIAG] playerInfos field missing; fields="
                        + java.util.Arrays.toString(ring.getClass().getDeclaredFields()));
            } else {
                infosField.setAccessible(true);
                Object raw = infosField.get(ring);
                System.out.println("[MFA-RING-DIAG] playerInfosType="
                        + (raw == null ? "null" : raw.getClass().getName()));
                if (raw instanceof Map<?, ?> infos) {
                    for (Map.Entry<?, ?> item : infos.entrySet()) {
                        Object info = item.getValue();
                        System.out.println("[MFA-RING-DIAG] infoKey=" + item.getKey()
                                + " infoClass=" + (info == null ? "null" : info.getClass().getName()));
                        if (info != null) {
                            for (String fieldName : new String[]{"ringerUUID", "infoUUID",
                                    "firstWaitPlayers", "firstReadyPlayers", "middleLoadPlayers",
                                    "listenPlayers", "failurePlayers"}) {
                                Field f = findField(info.getClass(), fieldName);
                                if (f == null) continue;
                                f.setAccessible(true);
                                Object value = f.get(info);
                                System.out.println("[MFA-RING-DIAG] " + fieldName + "="
                                        + describePlayers(level, value));
                            }
                        }
                    }
                }
            }
            for (Map.Entry<?, ?> item : ((Map<?, ?>) ring.getRingers()).entrySet()) {
                Object ringer = item.getValue();
                System.out.println("[MFA-RING-DIAG] ringer=" + item.getKey()
                        + " playing=" + call(ringer, "isRingerPlaying")
                        + " exists=" + call(ringer, "exists")
                        + " position=" + call(ringer, "getRingerPosition"));
            }
        } catch (Throwable t) {
            System.err.println("[MFA-RING-DIAG] snapshot failed: " + t);
            t.printStackTrace(System.err);
        }
    }

    private static Field findField(Class<?> type, String name) {
        for (Class<?> c = type; c != null; c = c.getSuperclass()) {
            try { return c.getDeclaredField(name); }
            catch (NoSuchFieldException ignored) { }
        }
        return null;
    }

    private static Object call(Object target, String method) {
        try { return target.getClass().getMethod(method).invoke(target); }
        catch (Throwable t) { return "n/a"; }
    }

    private static String describePlayers(ServerLevel level, Object value) {
        if (value == null) return "null";
        if (value instanceof Map<?, ?> map) return describePlayers(level, map.keySet());
        if (value instanceof Collection<?> collection) {
            StringBuilder out = new StringBuilder("[");
            for (Object item : collection) {
                if (out.length() > 1) out.append(", ");
                if (item instanceof UUID id) {
                    ServerPlayer player = level.getServer().getPlayerList().getPlayer(id);
                    out.append(player == null ? id : player.getGameProfile().getName() + "/" + id);
                } else out.append(item);
            }
            return out.append("]").toString();
        }
        return String.valueOf(value);
    }

'''
    if marker not in s:
        raise SystemExit("MfaDiagnostics insertion marker not found")
    s = s.replace(marker, methods + marker)
    diag.write_text(s, encoding="utf-8")

pm = base / "PlaybackManager.java"
p = pm.read_text(encoding="utf-8")
needle = "        MusicRingManager.getInstance().addRinger(level, ringer);"
if "[MFA-PLAY-DIAG]" not in p:
    p = p.replace(needle, needle + '''
        System.out.println("[MFA-PLAY-DIAG] request accepted by MFA"
                + " player=" + by.getGameProfile().getName()
                + " dimension=" + level.dimension()
                + " ringer=" + ringer.getRingerUUID()
                + " name=" + name
                + " type=" + type
                + " loaderType=" + source.getLoaderType()
                + " duration=" + source.getDuration()
                + " identifier=" + source.getIdentifier()
                + " volume=" + volume);
''')
    pm.write_text(p, encoding="utf-8")

print("Added periodic IAM ring/player queue telemetry and playback request logging.")
