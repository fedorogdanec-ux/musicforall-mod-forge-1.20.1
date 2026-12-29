from pathlib import Path

root = Path("extracted/mfa_work/src/main/java/dev/arkadievka/musicforall/server")
ringer = root / "MfaRinger.java"
playback = root / "PlaybackManager.java"

r = ringer.read_text(encoding="utf-8")
replacements = [
    ("import net.minecraft.server.level.ServerLevel;\n", "import net.minecraft.server.level.ServerLevel;\nimport net.minecraft.server.level.ServerPlayer;\n"),
    ("    private final ServerLevel level;\n", "    private final ServerLevel level;\n    private final ServerPlayer owner;\n"),
    ("    public MfaRinger(ServerLevel level, String name, MusicSource source, float volume) {\n        this.level = level;\n", "    public MfaRinger(ServerLevel level, ServerPlayer owner, String name, MusicSource source, float volume) {\n        this.level = level;\n        this.owner = owner;\n"),
    ("        // Use IAM's standard fixed-tracker overload. It sets channel=-1 and\n        // SpatialType.ENTRUST, matching the default behavior used by IAM.\n        return IMPMusicTrackers.createFixedTracker(Vec3.ZERO, volume, 1.0e9f);", "        // Follow the player who started playback. IAM routes player entities\n        // through its UUID-based PlayerMusicTracker implementation.\n        return IMPMusicTrackers.createEntityTracker(owner, volume, 1.0e9f);"),
    ("        return Vec3.ZERO;\n", "        return owner.position();\n"),
]
for old, new in replacements:
    count = r.count(old)
    if count != 1:
        raise SystemExit(f"MfaRinger.java: expected one match, got {count}: {old[:80]!r}")
    r = r.replace(old, new, 1)
ringer.write_text(r, encoding="utf-8")

p = playback.read_text(encoding="utf-8")
old = "new MfaRinger(level, name, source, volume)"
if p.count(old) != 1:
    raise SystemExit(f"PlaybackManager.java: expected one constructor call, got {p.count(old)}")
p = p.replace(old, "new MfaRinger(level, by, name, source, volume)", 1)
playback.write_text(p, encoding="utf-8")

note = """

## Экспериментальная ветка tracker-player-test

В тестовой сборке MFA источник IAM привязывается к игроку, запустившему воспроизведение, через IAM createEntityTracker(player, ...) (внутри IAM этот вызов перенаправляется на UUID-based PlayerMusicTracker). Это эксперимент для проверки позиционирования/слышимости; результат требует проверки в игре. Базовый ZIP-архив не изменяется — патч применяется сборочным сценарием из scripts/apply_player_tracker.py.
"""
for name in ("README.md", "BUILD_STATUS.md"):
    path = Path("extracted/mfa_work") / name
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if "Экспериментальная ветка tracker-player-test" not in text:
            path.write_text(text + note, encoding="utf-8")

print("Applied player-tracker experiment patch.")
