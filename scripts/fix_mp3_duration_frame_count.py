from pathlib import Path
import re

root = Path("extracted/mfa_work")
path = root / "src/main/java/dev/arkadievka/musicforall/server/DurationParser.java"
source = path.read_text(encoding="utf-8")

start = source.find("    private static long mp3(PathLike pl) throws IOException {")
end = source.find("    private static long ogg(PathLike pl) throws IOException {", start)
if start < 0 or end < 0:
    raise SystemExit("Could not locate MP3 parser boundaries")

replacement = r'''    private static long mp3(PathLike pl) throws IOException {
        try (RandomAccessFile r = pl.open()) {
            long fileSize = pl.length();
            if (fileSize < 4) return -1L;

            // Skip ID3v2, including its optional 10-byte footer.
            long pos = 0L;
            if (fileSize >= 10L) {
                byte[] id3 = new byte[10];
                r.seek(0L);
                r.readFully(id3);
                if (id3[0] == 'I' && id3[1] == 'D' && id3[2] == '3') {
                    for (int i = 6; i < 10; i++) {
                        if ((id3[i] & 0x80) != 0) return -1L; // invalid synchsafe size
                    }
                    long tagSize = ((id3[6] & 0x7FL) << 21)
                            | ((id3[7] & 0x7FL) << 14)
                            | ((id3[8] & 0x7FL) << 7)
                            | (id3[9] & 0x7FL);
                    pos = 10L + tagSize + ((id3[5] & 0x10) != 0 ? 10L : 0L);
                }
            }
            if (pos >= fileSize) return -1L;

            // Find the first valid MPEG Layer III frame. Free-format MP3 is
            // deliberately rejected because its frame length cannot be inferred safely.
            long firstFrame = -1L;
            int mpegVersion = -1;
            int sampleRate = -1;
            int samplesPerFrame = -1;
            r.seek(pos);
            byte[] scan = new byte[8192];
            while (r.getFilePointer() < fileSize && firstFrame < 0L) {
                long chunkStart = r.getFilePointer();
                int n = r.read(scan);
                if (n < 4) break;
                for (int i = 0; i <= n - 4; i++) {
                    int b0 = scan[i] & 0xFF;
                    int b1 = scan[i + 1] & 0xFF;
                    int b2 = scan[i + 2] & 0xFF;
                    if (b0 != 0xFF || (b1 & 0xE0) != 0xE0) continue;
                    int version = (b1 >>> 3) & 0x03;
                    int layer = (b1 >>> 1) & 0x03;
                    int bitrateIndex = (b2 >>> 4) & 0x0F;
                    int sampleIndex = (b2 >>> 2) & 0x03;
                    if (version == 1 || layer != 1 || bitrateIndex == 0
                            || bitrateIndex == 15 || sampleIndex == 3) continue;
                    int[] rates = version == 3
                            ? new int[]{44100, 48000, 32000}
                            : version == 2
                                ? new int[]{22050, 24000, 16000}
                                : new int[]{11025, 12000, 8000};
                    firstFrame = chunkStart + i;
                    mpegVersion = version;
                    sampleRate = rates[sampleIndex];
                    samplesPerFrame = version == 3 ? 1152 : 576;
                    break;
                }
                if (firstFrame < 0L) {
                    r.seek(chunkStart + Math.max(1, n - 3));
                }
            }
            if (firstFrame < 0L || sampleRate <= 0 || samplesPerFrame <= 0) return -1L;

            // Count actual MPEG audio frames instead of estimating VBR duration
            // from a tiny sample of the first frames. This works for CBR and VBR.
            int[] brV1L3 = {0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320};
            int[] brV2L3 = {0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160};
            long frameCount = 0L;
            long cursor = firstFrame;
            while (cursor + 4L <= fileSize) {
                r.seek(cursor);
                int b0 = r.read();
                int b1 = r.read();
                int b2 = r.read();
                int b3 = r.read();
                if (b3 < 0 || b0 != 0xFF || (b1 & 0xE0) != 0xE0) break;

                int version = (b1 >>> 3) & 0x03;
                int layer = (b1 >>> 1) & 0x03;
                int bitrateIndex = (b2 >>> 4) & 0x0F;
                int sampleIndex = (b2 >>> 2) & 0x03;
                if (version != mpegVersion || layer != 1 || bitrateIndex == 0
                        || bitrateIndex == 15 || sampleIndex == 3) break;

                int[] rates = version == 3
                        ? new int[]{44100, 48000, 32000}
                        : version == 2
                            ? new int[]{22050, 24000, 16000}
                            : new int[]{11025, 12000, 8000};
                if (rates[sampleIndex] != sampleRate) break;

                int bitrateKbps = (version == 3 ? brV1L3 : brV2L3)[bitrateIndex];
                int bitrate = bitrateKbps * 1000;
                int padding = (b2 >>> 1) & 1;
                int frameLength = ((version == 3 ? 144 : 72) * bitrate / sampleRate) + padding;
                if (frameLength < 4 || cursor + frameLength > fileSize) break;

                frameCount++;
                cursor += frameLength;
            }

            if (frameCount <= 0L) return -1L;
            return frameCount * samplesPerFrame * 1000L / sampleRate;
        }
    }

'''
source = source[:start] + replacement + source[end:]
path.write_text(source, encoding="utf-8")
print("Updated MP3 duration parsing: counts MPEG frames across the full file, including VBR.")
