from pathlib import Path

root = Path("extracted/mfa_work")
path = root / "src/main/java/dev/arkadievka/musicforall/server/MfaHttpServer.java"
source = path.read_text(encoding="utf-8")
start = source.find("    private static void handle(HttpExchange exchange) throws IOException {")
end = source.find("    private static String contentType(String ext) {", start)
if start < 0 or end < 0:
    raise SystemExit("Could not locate MfaHttpServer.handle boundaries")

replacement = r'''    private static void handle(HttpExchange exchange) throws IOException {
        try {
            String method = exchange.getRequestMethod();
            if (!"GET".equals(method) && !"HEAD".equals(method)) {
                exchange.getResponseHeaders().set("Allow", "GET, HEAD");
                exchange.sendResponseHeaders(405, -1);
                return;
            }
            String path = exchange.getRequestURI().getRawPath();
            String rawId = path.substring("/mfa/".length());
            if (rawId.contains("/") || rawId.contains("%") || rawId.isBlank()) {
                exchange.sendResponseHeaders(404, -1);
                return;
            }
            UUID id;
            try { id = UUID.fromString(rawId); }
            catch (IllegalArgumentException ex) { exchange.sendResponseHeaders(404, -1); return; }

            LibEntry entry = PlaybackManager.findByUuid(id.toString());
            if (entry == null || entry.ext == null || !entry.ext.matches("(?i)mp3|wav|ogg|flac|m4a")) {
                exchange.sendResponseHeaders(404, -1);
                return;
            }
            Path file = MfaConfig.uploadsDir().resolve(id + "." + entry.ext).normalize();
            if (!file.getParent().equals(MfaConfig.uploadsDir().normalize()) || !Files.isRegularFile(file)) {
                exchange.sendResponseHeaders(404, -1);
                return;
            }

            long total = Files.size(file);
            long startByte = 0L;
            long endByte = Math.max(0L, total - 1L);
            int status = 200;
            String range = exchange.getRequestHeaders().getFirst("Range");
            if (range != null) {
                try {
                    if (!range.startsWith("bytes=") || range.indexOf(',') >= 0 || total <= 0L) {
                        throw new IllegalArgumentException("Unsupported byte range");
                    }
                    String[] bounds = range.substring(6).trim().split("-", -1);
                    if (bounds.length != 2) throw new IllegalArgumentException("Malformed byte range");
                    if (bounds[0].isEmpty()) {
                        long suffix = Long.parseLong(bounds[1]);
                        if (suffix <= 0L) throw new IllegalArgumentException("Invalid suffix range");
                        startByte = Math.max(0L, total - suffix);
                        endByte = total - 1L;
                    } else {
                        startByte = Long.parseLong(bounds[0]);
                        endByte = bounds[1].isEmpty() ? total - 1L : Long.parseLong(bounds[1]);
                    }
                    if (startByte < 0L || startByte >= total || endByte < startByte) {
                        throw new IllegalArgumentException("Unsatisfiable byte range");
                    }
                    endByte = Math.min(endByte, total - 1L);
                    status = 206;
                } catch (RuntimeException invalidRange) {
                    Headers headers = exchange.getResponseHeaders();
                    headers.set("Accept-Ranges", "bytes");
                    headers.set("Content-Range", "bytes */" + total);
                    headers.set("Content-Length", "0");
                    exchange.sendResponseHeaders(416, -1);
                    return;
                }
            }

            long length = total == 0L ? 0L : endByte - startByte + 1L;
            Headers headers = exchange.getResponseHeaders();
            headers.set("Content-Type", contentType(entry.ext));
            headers.set("Content-Length", Long.toString(length));
            headers.set("Accept-Ranges", "bytes");
            headers.set("Cache-Control", "no-store");
            if (status == 206) {
                headers.set("Content-Range", "bytes " + startByte + "-" + endByte + "/" + total);
            }
            if ("HEAD".equals(method)) {
                exchange.sendResponseHeaders(status, -1);
                return;
            }

            exchange.sendResponseHeaders(status, length);
            if (length <= 0L) return;
            try (java.nio.channels.SeekableByteChannel channel =
                         Files.newByteChannel(file, java.nio.file.StandardOpenOption.READ);
                 OutputStream out = exchange.getResponseBody()) {
                channel.position(startByte);
                java.nio.ByteBuffer buffer = java.nio.ByteBuffer.allocate(64 * 1024);
                long remaining = length;
                while (remaining > 0L) {
                    buffer.clear();
                    buffer.limit((int) Math.min(buffer.capacity(), remaining));
                    int read = channel.read(buffer);
                    if (read < 0) break;
                    if (read == 0) continue;
                    out.write(buffer.array(), 0, read);
                    remaining -= read;
                }
            }
        } catch (Exception e) {
            try { exchange.sendResponseHeaders(500, -1); } catch (Exception ignored) {}
        } finally {
            exchange.close();
        }
    }

'''
source = source[:start] + replacement + source[end:]
path.write_text(source, encoding="utf-8")
print("Enabled HTTP byte-range requests (206/Content-Range) for uploaded MFA audio.")
