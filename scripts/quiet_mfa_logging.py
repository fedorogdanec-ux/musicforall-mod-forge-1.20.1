from pathlib import Path
import re

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall")
client = base / "client/MfaClient.java"
s = client.read_text(encoding="utf-8")
s = re.sub(r"\n    private static long lastIamDiagLog = 0L;.*?(?=\n    @SubscribeEvent|\n    public static|\n})", "", s, count=1, flags=re.S)
s = re.sub(
    r"    @SubscribeEvent\s+public static void onTick\(ClientTickEvent e\)\s*\{.*?\n    \}",
    "    @SubscribeEvent\n    public static void onTick(ClientTickEvent e) {\n"
    "        if (e.phase == net.minecraftforge.event.TickEvent.Phase.END && OPEN_GUI_KEY.consumeClick()) {\n"
    "            openGui();\n        }\n    }",
    s, count=1, flags=re.S)
s = re.sub(r"\n\s*logIamClientState\(\);", "", s)
s = re.sub(r"\n    private static void logIamClientState\(\) \{.*?\n    \}", "", s, count=1, flags=re.S)
client.write_text(s, encoding="utf-8")

http = base / "server/MfaHttpServer.java"
s = http.read_text(encoding="utf-8")
s = re.sub(r'\s*System\.out\.println\("\[MFA-HTTP-DIAG\].*?;\s*', "\n", s, flags=re.S)
s = re.sub(r'\s*System\.err\.println\("\[MFA-HTTP-DIAG\].*?;\s*', "\n", s, flags=re.S)
s = s.replace("            ex.printStackTrace(System.err);", "")
# The HTTP diagnostic patch may change indentation; remove the stack trace call
# independent of whitespace so expected client disconnects never dump full traces.
s = re.sub(r"(?m)^[ \\t]*[A-Za-z_$][\\w$]*\\.printStackTrace\\(System\\.err\\);[ \\t]*\\n?", "", s)
if "printStackTrace(System.err)" in s:
    raise SystemExit("HTTP stack-trace suppression did not match")
http.write_text(s, encoding="utf-8")

pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")
s = re.sub(r'\n\s*System\.out\.println\("\[MFA-PLAY-DIAG\].*?\);\s*', "\n", s, flags=re.S)
pm.write_text(s, encoding="utf-8")

for name in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / name
    if path.exists():
        content = path.read_text(encoding="utf-8")
        content += (
            "\n\n## Logging policy\n\n"
            "Periodic playback diagnostics and per-request HTTP transfer logs are disabled in this build. "
            "Routine playback state is not printed to the server console. Existing critical runtime errors "
            "from Minecraft/Forge and dependencies remain available in the normal server log.\n"
        )
        path.write_text(content, encoding="utf-8")

# Remove the periodic server-side ring telemetry added by add_server_ring_telemetry.py.
# Keep MfaDiagnostics.report() for the manual /mfa status command.
diag = base / "server/MfaDiagnostics.java"
if diag.exists():
    ds = diag.read_text(encoding="utf-8")
    ds = re.sub(
        r"    private static long lastPeriodicLog = Long\.MIN_VALUE;.*?(?=    private MfaDiagnostics\(\) \{\})",
        "",
        ds,
        count=1,
        flags=re.S,
    )
    for imp in (
        "import net.minecraftforge.event.TickEvent;\n",
        "import net.minecraftforge.eventbus.api.SubscribeEvent;\n",
        "import net.minecraftforge.fml.common.Mod;\n",
        "import net.minecraft.server.level.ServerLevel;\n",
    ):
        ds = ds.replace(imp, "")
    ds = ds.replace('@Mod.EventBusSubscriber(modid = "musicforall")\n', "")
    diag.write_text(ds, encoding="utf-8")

print("Removed periodic MFA/IAM ring debug logging; kept manual player-only status diagnostics.")
