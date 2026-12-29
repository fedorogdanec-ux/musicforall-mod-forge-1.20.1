from pathlib import Path

root = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server/commands/MfaCommands.java")
s = root.read_text(encoding="utf-8")
if 'MfaDiagnostics' not in s:
    s = s.replace('import dev.arkadievka.musicforall.server.PlaybackManager;',
                  'import dev.arkadievka.musicforall.server.PlaybackManager;\nimport dev.arkadievka.musicforall.server.MfaDiagnostics;')
    needle = '.then(Commands.literal("list")'
    s = s.replace(needle, '.then(Commands.literal("status").executes(MfaCommands::status))\n                ' + needle)
    marker = '    private static int gui(CommandContext<CommandSourceStack> ctx) {'
    method = '''    private static int status(CommandContext<CommandSourceStack> ctx) {
        ServerPlayer p = ctx.getSource().getPlayer();
        if (p == null) {
            ctx.getSource().sendFailure(Component.literal("Эта команда доступна только игроку."));
            return 0;
        }
        MfaDiagnostics.report(p);
        return 1;
    }

'''
    if marker not in s:
        raise SystemExit("Cannot find gui method insertion point")
    s = s.replace(marker, method + marker)
    root.write_text(s, encoding="utf-8")

diag = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server/MfaDiagnostics.java")
diag.write_text(r'''package dev.arkadievka.musicforall.server;

import dev.felnull.imp.server.music.ringer.MusicRing;
import dev.felnull.imp.server.music.ringer.MusicRingManager;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerPlayer;

import java.lang.reflect.Field;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.UUID;

public final class MfaDiagnostics {
    private MfaDiagnostics() {}

    public static void report(ServerPlayer viewer) {
        try {
            MusicRing ring = MusicRingManager.getInstance().getMusicRing(viewer.serverLevel());
            if (ring == null || ring.getRingers().isEmpty()) {
                viewer.sendSystemMessage(Component.literal("§e[MFA-DIAG] IAM: в этом измерении активного рингера нет."));
                return;
            }

            viewer.sendSystemMessage(Component.literal("§6[MFA-DIAG] IAM ringers: " + ring.getRingers().size()));
            Field infosField = MusicRing.class.getDeclaredField("playerInfos");
            infosField.setAccessible(true);
            Object rawInfos = infosField.get(ring);
            if (!(rawInfos instanceof Map<?, ?> infos)) {
                viewer.sendSystemMessage(Component.literal("§c[MFA-DIAG] Не удалось прочитать playerInfos."));
                return;
            }

            for (Map.Entry<UUID, ?> ringerEntry : ring.getRingers().entrySet()) {
                UUID ringerId = ringerEntry.getKey();
                Object ringer = ringerEntry.getValue();
                viewer.sendSystemMessage(Component.literal("§b[MFA-DIAG] Рингер " + ringerId
                        + " | playing=" + invokeBoolean(ringer, "isRingerPlaying")
                        + " | exists=" + invokeBoolean(ringer, "exists")
                        + " | duration=" + invokeLong(ringer, "getRingerMusicSource", "getDuration")
                        + " | pos=" + invokeLong(ringer, "getRingerPosition")));

                Object info = infos.get(ringerId);
                if (info == null) {
                    viewer.sendSystemMessage(Component.literal("§c[MFA-DIAG] Для рингера нет playerInfos."));
                    continue;
                }
                reportPlayers(viewer, info, "firstWaitPlayers", "WAIT");
                reportPlayers(viewer, info, "firstReadyPlayers", "READY");
                reportPlayers(viewer, info, "middleLoadPlayers", "MIDDLE_LOAD");
                reportPlayers(viewer, info, "listenPlayers", "PLAYING");
                reportPlayers(viewer, info, "failurePlayers", "FAILED");
            }
        } catch (Throwable t) {
            viewer.sendSystemMessage(Component.literal("§c[MFA-DIAG] Ошибка диагностики: "
                    + t.getClass().getSimpleName() + ": " + String.valueOf(t.getMessage())));
        }
    }

    private static void reportPlayers(ServerPlayer viewer, Object info, String fieldName, String label) throws Exception {
        Field field = info.getClass().getDeclaredField(fieldName);
        field.setAccessible(true);
        Object value = field.get(info);
        if (value instanceof Map<?, ?> map) {
            viewer.sendSystemMessage(Component.literal("§7[MFA-DIAG] " + label + ": " + names(viewer, map.keySet())));
        } else if (value instanceof Collection<?> collection) {
            viewer.sendSystemMessage(Component.literal("§7[MFA-DIAG] " + label + ": " + names(viewer, collection)));
        } else {
            viewer.sendSystemMessage(Component.literal("§7[MFA-DIAG] " + label + ": " + String.valueOf(value)));
        }
    }

    private static String names(ServerPlayer viewer, Collection<?> ids) {
        if (ids.isEmpty()) return "нет";
        StringBuilder out = new StringBuilder();
        for (Object id : ids) {
            if (out.length() > 0) out.append(", ");
            net.minecraft.world.entity.player.Player player = id instanceof UUID uuid ? viewer.serverLevel().getPlayerByUUID(uuid) : null;
            out.append(player == null ? String.valueOf(id) : player.getGameProfile().getName());
        }
        return out.toString();
    }

    private static boolean invokeBoolean(Object target, String method) {
        try { return (boolean) target.getClass().getMethod(method).invoke(target); }
        catch (Throwable ignored) { return false; }
    }

    private static long invokeLong(Object target, String method) {
        try { return ((Number) target.getClass().getMethod(method).invoke(target)).longValue(); }
        catch (Throwable ignored) { return -1; }
    }

    private static long invokeLong(Object target, String outer, String inner) {
        try {
            Object value = target.getClass().getMethod(outer).invoke(target);
            return ((Number) value.getClass().getMethod(inner).invoke(value)).longValue();
        } catch (Throwable ignored) { return -1; }
    }
}
''', encoding="utf-8")

# Add client-side IAM engine telemetry. This is intentionally observational:
# it does not alter playback behavior or the v11 baseline.
client = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/client/MfaClient.java")
cs = client.read_text(encoding="utf-8")
if "logIamClientState" not in cs:
    tick_marker = """    @SubscribeEvent
    public static void onTick(ClientTickEvent e) {
        if (e.phase == net.minecraftforge.event.TickEvent.Phase.END && OPEN_GUI_KEY.consumeClick()) {
            openGui();
        }
    }
"""
    tick_replacement = """    private static long lastIamDiagLog = 0L;

    @SubscribeEvent
    public static void onTick(ClientTickEvent e) {
        if (e.phase == net.minecraftforge.event.TickEvent.Phase.END) {
            if (OPEN_GUI_KEY.consumeClick()) openGui();
            logIamClientState();
        }
    }

    private static void logIamClientState() {
        Minecraft mc = Minecraft.getInstance();
        if (mc.player == null || mc.level == null) return;
        long now = System.currentTimeMillis();
        if (now - lastIamDiagLog < 5000L) return;
        lastIamDiagLog = now;
        try {
            dev.felnull.imp.client.music.MusicEngine engine =
                    dev.felnull.imp.client.music.MusicEngine.getInstance();
            java.util.Map<java.util.UUID, dev.felnull.imp.client.music.MusicEntry> entries =
                    engine.getMusicEntries();
            if (entries.isEmpty()) return;
            org.apache.logging.log4j.Logger logger =
                    org.apache.logging.log4j.LogManager.getLogger("MusicForAll-IAM-Diagnostics");
            logger.info("[MFA-DIAG-CLIENT] IAM engine: {}", engine.getDebugString());
            for (java.util.Map.Entry<java.util.UUID, dev.felnull.imp.client.music.MusicEntry> item
                    : entries.entrySet()) {
                dev.felnull.imp.client.music.MusicEntry entry = item.getValue();
                dev.felnull.imp.music.resource.MusicSource source = entry.getSource();
                boolean loadFailed = false;
                try {
                    java.lang.reflect.Field field =
                            dev.felnull.imp.client.music.MusicEntry.class.getDeclaredField("loadFailed");
                    field.setAccessible(true);
                    loadFailed = field.getBoolean(entry);
                } catch (Throwable ignored) { }
                logger.info("[MFA-DIAG-CLIENT] entry={} loaded={} playing={} loadFailed={} progress={} loaderType={} duration={} identifier={}",
                        item.getKey(), entry.isLoaded(), entry.isPlaying(), loadFailed,
                        entry.getCurrentPositionProgress(),
                        source == null ? "null" : source.getLoaderType(),
                        source == null ? -1L : source.getDuration(),
                        source == null ? "null" : source.getIdentifier());
            }
        } catch (Throwable t) {
            org.apache.logging.log4j.LogManager.getLogger("MusicForAll-IAM-Diagnostics")
                    .error("[MFA-DIAG-CLIENT] Failed to inspect IAM client engine", t);
        }
    }
"""
    if tick_marker not in cs:
        raise Error("MfaClient tick block not found");
    cs = cs.replace(tick_marker, tick_replacement)
    client.write_text(cs, encoding="utf-8")


print("diagnostic patch applied")

readme = Path("extracted/mfa_work/README.md")
if readme.exists():
    text = readme.read_text(encoding="utf-8")
    note = """\n\n## Playback diagnostics test\n\nThe separate `mfa-playback-diagnostics` test build is based on the v11 source archive and adds the server command `/mfa status`. It reports IAM ring presence and the server-side per-player states (WAIT, READY, MIDDLE_LOAD, PLAYING, FAILED). The PLAYING state confirms IAM's client response, not audible output. This diagnostic build does not replace the v11 baseline.\n"""
    if "## Playback diagnostics test" not in text:
        readme.write_text(text + note, encoding="utf-8")

status = Path("extracted/mfa_work/BUILD_STATUS.md")
if status.exists():
    text = status.read_text(encoding="utf-8")
    note = """\n\n## Playback diagnostics test\n\nA separate CI build from the v11 source archive adds `/mfa status` to inspect IAM ring state and per-player response queues. PLAYING means the IAM client reported playback state; it does not prove that sound was audible. The baseline v11 source remains unchanged.\n"""
    if "## Playback diagnostics test" not in text:
        status.write_text(text + note, encoding="utf-8")


# Instrument the MFA HTTP audio endpoint to record request/transfer outcomes.
http_server = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server/MfaHttpServer.java")
hs = http_server.read_text(encoding="utf-8")
start = hs.index("    private static void handle(HttpExchange exchange) throws IOException {")
end = hs.index("    private static String contentType(String ext) {", start)
new_handle = r'''    private static void handle(HttpExchange exchange) throws IOException {
        long started = System.currentTimeMillis();
        String method = exchange.getRequestMethod();
        String requestPath = exchange.getRequestURI().getRawPath();
        String remote = String.valueOf(exchange.getRemoteAddress());
        String fileId = "unknown";
        long expectedBytes = -1L;
        long sentBytes = -1L;
        int status = 500;
        try {
            if (!"GET".equals(method) && !"HEAD".equals(method)) {
                status = 405;
                exchange.getResponseHeaders().set("Allow", "GET, HEAD");
                exchange.sendResponseHeaders(status, -1);
                return;
            }
            String path = requestPath;
            String rawId = path.startsWith("/mfa/") ? path.substring("/mfa/".length()) : "";
            if (rawId.contains("/") || rawId.contains("%") || rawId.isBlank()) {
                status = 404;
                exchange.sendResponseHeaders(status, -1);
                return;
            }
            UUID id;
            try { id = UUID.fromString(rawId); }
            catch (IllegalArgumentException ex) {
                status = 404;
                exchange.sendResponseHeaders(status, -1);
                return;
            }
            fileId = id.toString();

            LibEntry entry = PlaybackManager.findByUuid(fileId);
            if (entry == null || entry.ext == null || !entry.ext.matches("(?i)mp3|wav|ogg|flac|m4a")) {
                status = 404;
                exchange.sendResponseHeaders(status, -1);
                return;
            }
            Path file = MfaConfig.uploadsDir().resolve(id + "." + entry.ext).normalize();
            if (!file.getParent().equals(MfaConfig.uploadsDir().normalize()) || !Files.isRegularFile(file)) {
                status = 404;
                exchange.sendResponseHeaders(status, -1);
                return;
            }
            expectedBytes = Files.size(file);
            Headers headers = exchange.getResponseHeaders();
            headers.set("Content-Type", contentType(entry.ext));
            headers.set("Content-Length", Long.toString(expectedBytes));
            headers.set("Accept-Ranges", "none");
            headers.set("Cache-Control", "no-store");
            if ("HEAD".equals(method)) {
                status = 200;
                exchange.sendResponseHeaders(status, -1);
                return;
            }
            status = 200;
            exchange.sendResponseHeaders(status, expectedBytes);
            try (OutputStream out = exchange.getResponseBody()) {
                sentBytes = Files.copy(file, out);
            }
        } catch (Exception ex) {
            System.err.println("[MFA-HTTP-DIAG] ERROR method=" + method + " path=" + requestPath
                    + " file=" + fileId + " expected=" + expectedBytes + " sent=" + sentBytes
                    + " remote=" + remote + " error=" + ex);
            ex.printStackTrace(System.err);
            try {
                if (status == 500) exchange.sendResponseHeaders(500, -1);
            } catch (Exception ignored) {}
        } finally {
            long elapsed = System.currentTimeMillis() - started;
            System.out.println("[MFA-HTTP-DIAG] method=" + method + " status=" + status
                    + " file=" + fileId + " expected=" + expectedBytes + " sent=" + sentBytes
                    + " elapsedMs=" + elapsed + " remote=" + remote);
            exchange.close();
        }
    }

'''
hs = hs[:start] + new_handle + hs[end:]
http_server.write_text(hs, encoding="utf-8")
