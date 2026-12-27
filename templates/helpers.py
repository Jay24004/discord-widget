import html
from datetime import datetime, timezone

def format_ms(ms):
    if not ms or ms < 0:
        return "0:00"
    total_seconds = ms // 1000
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes}:{seconds:02d}"

def format_played_at(iso_str):
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        diff = now - dt
        if diff.total_seconds() < 60:
            return "Just now"
        elif diff.total_seconds() < 3600:
            mins = int(diff.total_seconds() // 60)
            return f"{mins}m ago"
        elif diff.total_seconds() < 86400:
            hours = int(diff.total_seconds() // 3600)
            return f"{hours}h ago"
        else:
            days = int(diff.total_seconds() // 86400)
            return f"{days}d ago"
    except Exception:
        return ""

def _cover(images, element_id: str = "") -> str:
    url = images[0].get("url") if images else ""
    id_attr = f' id="{element_id}"' if element_id else ""
    if url:
        return f'<img{id_attr} src="{html.escape(url)}" class="track-cover" alt="">'
    return f'<img{id_attr} class="track-cover" alt="" hidden>' if element_id else '<div class="track-cover"></div>'


def _artists(track: dict) -> str:
    return html.escape(", ".join(a.get("name") or "" for a in track.get("artists") or []))


def render_playback_widget_html(playback, notice=None):
    item = (playback or {}).get("item") or {}
    is_playing = bool(playback and playback.get("is_playing") and item)
    if not is_playing:
        item = {}
    progress_ms = (playback.get("progress_ms") or 0) if is_playing else 0
    duration_ms = item.get("duration_ms") or 1
    images = (item.get("album") or {}).get("images") or item.get("images") or []
    empty_text = html.escape(notice or "Start a song on Spotify and it will show up here.")

    return f"""
    <section class="card" aria-label="Now playing">
        <div id="playback-content" {"" if is_playing else "hidden"}>
            <div class="flex-row">
                <div class="now-playing">
                    {_cover(images, "track-cover")}
                    <div class="track-info">
                        <h2 id="track-title" style="overflow-wrap: anywhere;">{html.escape(item.get("name") or "")}</h2>
                        <p id="track-artist">{_artists(item)}</p>
                    </div>
                </div>
                <button id="playPauseBtn" class="btn" type="button" onclick="togglePlayback()">Pause</button>
            </div>
            <div class="progress-bar"><div id="progress-fill" class="progress-fill" style="width: {min(100, progress_ms / duration_ms * 100):.1f}%;"></div></div>
            <div class="progress-times">
                <span id="progress-time">{format_ms(progress_ms)}</span>
                <span id="duration-time">{format_ms(duration_ms)}</span>
            </div>
        </div>
        <div id="playback-empty" {"hidden" if is_playing else ""}>
            <h2>{"Playback unavailable" if notice else "Nothing playing"}</h2>
            <p>{empty_text}</p>
        </div>
    </section>
    <script>
    let currentProgressMs = {progress_ms};
    let currentDurationMs = {duration_ms};
    let isPlaying = {"true" if is_playing else "false"};
    let syncedAt = Date.now();
    let pausedHere = false;

    async function togglePlayback() {{
        const btn = document.getElementById('playPauseBtn');
        btn.disabled = true;
        try {{
            const res = await fetch('/player/toggle', {{ method: 'POST' }});
            const data = await res.json();
            if (data.status !== 'success') {{
                showToast(data.message || 'Could not change playback');
                return;
            }}
            if (isPlaying) currentProgressMs += Date.now() - syncedAt;
            syncedAt = Date.now();
            isPlaying = data.is_playing;
            pausedHere = !isPlaying;
            btn.textContent = isPlaying ? 'Pause' : 'Play';
        }} catch (err) {{
            showToast('Could not reach the server. Check your connection.');
        }} finally {{
            btn.disabled = false;
        }}
    }}

    function formatMsJs(ms) {{
        const s = Math.max(0, Math.floor((ms || 0) / 1000));
        return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
    }}

    function tickPlayback() {{
        if (!isPlaying) return;
        const now = Math.min(currentDurationMs, currentProgressMs + Date.now() - syncedAt);
        document.getElementById('progress-fill').style.width = (now / currentDurationMs * 100) + '%';
        document.getElementById('progress-time').textContent = formatMsJs(now);
        document.getElementById('duration-time').textContent = formatMsJs(currentDurationMs);
    }}

    async function pollPlayback() {{
        try {{
            const res = await fetch('/player/current');
            if (!res.ok) return;
            const data = await res.json();
            // Keep the track on screen after pausing here, so Play stays reachable
            if (!data.is_playing && pausedHere) return;
            isPlaying = data.is_playing;
            document.getElementById('playback-content').hidden = !isPlaying;
            document.getElementById('playback-empty').hidden = isPlaying;
            if (!isPlaying) return;
            pausedHere = false;
            currentProgressMs = data.progress_ms || 0;
            currentDurationMs = data.duration_ms || 1;
            syncedAt = Date.now();
            document.getElementById('playPauseBtn').textContent = 'Pause';
            document.getElementById('track-title').textContent = data.title;
            document.getElementById('track-artist').textContent = data.artists || '';
            const cover = document.getElementById('track-cover');
            cover.hidden = !data.cover_url;
            if (data.cover_url) cover.src = data.cover_url;
            tickPlayback();
        }} catch (err) {{ /* offline: the next poll retries */ }}
    }}

    setInterval(tickPlayback, 1000);
    setInterval(pollPlayback, 10000);
    </script>
    """


def _track_row(track: dict, meta: str, number: int | None = None) -> str:
    number_html = f'<span class="track-number">{number}</span>' if number else ""
    return f"""
        <li class="track-item">
            {number_html}
            {_cover((track.get("album") or {}).get("images") or [])}
            <div class="track-info">
                <div class="track-title">{html.escape(track.get("name") or "Unknown Track")}</div>
                <div class="track-artist">{_artists(track)}</div>
            </div>
            <span class="track-meta">{meta}</span>
        </li>"""


def _track_card(title: str, rows: str) -> str:
    return f"""
    <section class="card">
        <h2>{title}</h2>
        <ul class="track-list scroll-list" tabindex="0" aria-label="{title}">{rows}</ul>
    </section>
    """


def render_recently_played_html(recently_played):
    items = (recently_played or {}).get("items") or []
    if not items:
        return ""
    return _track_card("Recently played", "".join(
        _track_row(i.get("track") or {}, format_played_at(i.get("played_at"))) for i in items
    ))


def render_top_tracks_html(top_tracks):
    items = (top_tracks or {}).get("items") or []
    if not items:
        return ""
    # Spotify's default time range for top tracks is about six months, not all time
    return _track_card("Your top tracks lately", "".join(
        _track_row(t, format_ms(t.get("duration_ms", 0)), n) for n, t in enumerate(items, 1)
    ))
