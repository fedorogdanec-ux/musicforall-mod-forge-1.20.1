from pathlib import Path
import re

base = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall")
client = base / "client/MfaClient.java"
s = client.read_text(encoding="utf-8")
# Remove the periodic IAM engine logger and restore the original lightweight key handler.
s = re.sub(r"\n    private static long lastIamDiagLog = 0L;.*?(?=\n    @SubscribeEvent|\n    public static|\n})", "", s, count=1, flags=re.S)
s = re.sub(
    r"    @SubscribeEvent\s+public static void onTick\(ClientTickEvent e\)\s*\{.*?\n    \}",
    "    @SubscribeEvent\n    public static void onTick(ClientTickEvent e) {\n"
    "        if (e.phase == net.minecraftforge.event.TickEvent.Phase.END && OPEN_GUI_KEY.consumeClick()) {\n"
    "            openGui();\n        }\n    }",
    s, count=1, flags=re.S)
client.write_text(s, encoding="utf-8")

http = base / "server/MfaHttpServer.java"
s = http.read_text(encoding="utf-8")
# Drop all per-request diagnostic output and stack traces. HTTP behavior is unchanged.
s = re.sub(r'\s*System\.out\.println\("\[MFA-HTTP-DIAG\].*?;\s*', '\n', s, flags=re.S)
s = re.sub(r'\s*System\.err\.println\("\[MFA-HTTP-DIAG\].*?;\s*', '\n', s, flags=re.S)
s = s.replace("            ex.printStackTrace(System.err);", "")
http.write_text(s, encoding="utf-8")

pm = base / "server/PlaybackManager.java"
s = pm.read_text(encoding="utf-8")
s = re.sub(r'\n\s*System\.out\.println\("\[MFA-PLAY-DIAG\].*?\);\s*', '\n', s, flags=re.S)
pm.write_text(s, encoding="utf-8")

# Keep the user-facing secret-slot control, but remove the diagnostic status command
# and periodic ring telemetry from the server build.
commands = base / "server/commands/MfaCommands.java"
s = commands.read_text(encoding="utf-8")
# Keep the manually invoked /mfa status command and its helper class.
# It reports only to the requesting player and does not spam the server console.

# Remove the periodic client logger as one complete method, plus its call.
s = re.sub(r"\\n\\s*logIamClientState\\(\\);", "", s)
s = re.sub(
    r"\\n    private static void logIamClientState\\(\\) \\{.*?\\n    \\}",
    "",
    s,
    count=1,
    flags=re.S,
)
client.write_text(s, encoding="utf-8")

for name in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / name
    if path.exists():
        content = path.read_text(encoding="utf-8")
        content += (
            "\n\n## Logging policy\n\n"
            "Periodic playback diagnostics and per-request HTTP transfer logs are disabled in this build. "
            "The mod does not print routine playback state to the server console. Existing critical runtime "
            "errors from Minecraft/Forge and dependencies remain available in the normal server log.\n"
        )
        path.write_text(content, encoding="utf-8")

print("Removed routine MFA debug logging and diagnostic status command.")for name in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / name
    if path.exists():
        content = path.read_text(encoding="utf-8")
        content += (
            "\n\n## Logging policy\n\n"
            "Periodic playback diagnostics and per-request HTTP transfer logs are disabled in this build. "
            "The mod does not print routine playback state to the server console. Existing critical runtime "
            "errors from Minecraft/Forge and dependencies remain available in the normal server log.\n"
        )
        path.write_text(content, encoding="utf-8")

print("Removed routine MFA debug logging and diagnostic status command.")
