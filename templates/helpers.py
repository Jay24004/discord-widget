from datetime import datetime, timezone

def format_seconds(secs):
    if not secs or secs < 0:
        return "0h 0m"
    hours = secs // 3600
    minutes = (secs % 3600) // 60
    return f"{hours}h {minutes}m"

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

def render_playback_widget_html(playback):
    is_playing = playback and playback.get("is_playing", False)
    item = playback.get("item", {}) if is_playing else {}
    title = item.get("name", "Unknown Track") if is_playing else ""
    artists = ", ".join([a.get("name") for a in item.get("artists", [])]) if is_playing else ""
    images = item.get("album", {}).get("images", []) if is_playing else []
    cover_url = images[0].get("url") if images else ""
    
    progress_ms = playback.get("progress_ms", 0) if is_playing else 0
    duration_ms = item.get("duration_ms", 1) if is_playing else 1
    progress_pct = min(100, int((progress_ms / duration_ms) * 100)) if (is_playing and duration_ms > 0) else 0
    
    display_content = "block" if is_playing else "none"
    display_empty = "none" if is_playing else "block"
    cover_display = "block" if cover_url else "none"
    
    return f"""
    <div class="card" id="playback-card">
        <div id="playback-content" style="display: {display_content};">
            <div class="flex-row">
                <div style="display: flex; align-items: center; gap: 1rem;">
                    <img id="track-cover" src="{cover_url}" class="track-cover" style="width: 64px; height: 64px; display: {cover_display};">
                    <div>
                        <h3 style="color: var(--accent-spotify); margin-bottom: 0.2rem;">Currently Playing</h3>
                        <div id="track-title" style="font-weight: 600; font-size: 1.1rem;">{title}</div>
                        <div id="track-artist" style="color: var(--text-secondary); font-size: 0.9rem;">{artists}</div>
                    </div>
                </div>
                <button id="playPauseBtn" class="btn btn-secondary" onclick="togglePlayback()">Pause</button>
            </div>
            <div class="progress-bar">
                <div id="progress-fill" class="progress-fill" style="width: {progress_pct}%;"></div>
            </div>
            <div style="display: flex; justify-content: space-between; font-size: 0.75rem; color: var(--text-secondary); margin-top: 0.25rem;">
                <span id="progress-time">{format_ms(progress_ms)}</span>
                <span id="duration-time">{format_ms(duration_ms)}</span>
            </div>
        </div>
        <div id="playback-empty" style="display: {display_empty};">
            <h3>Currently Playing</h3>
            <p style="margin-top: 0.5rem; color: var(--text-secondary);">No active playback detected.</p>
        </div>
    </div>
    <script>
    let currentProgressMs = {progress_ms};
    let currentDurationMs = {duration_ms};
    let isPlaying = {"true" if is_playing else "false"};
    let serverSyncTimestamp = Date.now();

    async function togglePlayback() {{
        const btn = document.getElementById('playPauseBtn');
        btn.disabled = true;
        try {{
            const res = await fetch('/player/toggle', {{ method: 'POST' }});
            const data = await res.json();
            if (data.status === 'success') {{
                isPlaying = data.is_playing;
                btn.innerText = isPlaying ? 'Pause' : 'Play';
                if (isPlaying) {{
                    serverSyncTimestamp = Date.now();
                }}
                pollCurrentlyPlaying();
            }} else {{
                alert(data.message || 'Failed to toggle playback');
            }}
        }} catch (err) {{
            alert('Error communicating with server');
        }} finally {{
            btn.disabled = false;
        }}
    }}

    function formatMsJs(ms) {{
        if (!ms || ms < 0) return "0:00";
        const totalSecs = Math.floor(ms / 1000);
        const mins = Math.floor(totalSecs / 60);
        const secs = totalSecs % 60;
        return mins + ":" + (secs < 10 ? "0" : "") + secs;
    }}

    function clientSideTick() {{
        if (!isPlaying || currentDurationMs <= 0) return;
        
        const elapsed = Date.now() - serverSyncTimestamp;
        const estimatedProgress = Math.min(currentDurationMs, currentProgressMs + elapsed);
        
        const progressPct = Math.min(100, Math.round((estimatedProgress / currentDurationMs) * 100));
        const fillEl = document.getElementById('progress-fill');
        const progEl = document.getElementById('progress-time');
        const durEl = document.getElementById('duration-time');
        
        if (fillEl) fillEl.style.width = progressPct + '%';
        if (progEl) progEl.innerText = formatMsJs(estimatedProgress);
        if (durEl) durEl.innerText = formatMsJs(currentDurationMs);
    }}

    async function pollCurrentlyPlaying() {{
        try {{
            const res = await fetch('/player/current');
            if (!res.ok) return;
            const data = await res.json();
            
            const contentDiv = document.getElementById('playback-content');
            const emptyDiv = document.getElementById('playback-empty');
            if (!contentDiv || !emptyDiv) return;
            
            if (data.is_playing) {{
                isPlaying = true;
                currentProgressMs = data.progress_ms || 0;
                currentDurationMs = data.duration_ms || 1;
                serverSyncTimestamp = Date.now();
                
                contentDiv.style.display = 'block';
                emptyDiv.style.display = 'none';
                
                document.getElementById('track-title').innerText = data.title || 'Unknown Track';
                document.getElementById('track-artist').innerText = data.artists || '';
                
                const coverImg = document.getElementById('track-cover');
                if (data.cover_url) {{
                    coverImg.src = data.cover_url;
                    coverImg.style.display = 'block';
                }} else {{
                    coverImg.style.display = 'none';
                }}
                
                clientSideTick();
            }} else {{
                isPlaying = false;
                contentDiv.style.display = 'none';
                emptyDiv.style.display = 'block';
            }}
        }} catch (err) {{
            // Silently ignore polling errors
        }}
    }}

    // Client-side fake updates every 500ms for smooth progress interpolation
    setInterval(clientSideTick, 500);
    // Server polling every 10 seconds
    setInterval(pollCurrentlyPlaying, 10000);
    </script>
    """

def render_db_stats_grid_html(stats):
    if not stats:
        return ""
    
    listening_time = format_seconds(stats.get("total_listening_seconds", 0))
    total_plays = stats.get("total_plays", 0)
    fav_artist = stats.get("artist_name") or "None yet"
    fav_track = stats.get("track_name") or "None yet"
    fav_genre = stats.get("favorite_genre") or "None yet"
    days = lambda n: f"{n or 0} day" if (n or 0) == 1 else f"{n or 0} days"
    streak = days(stats.get("current_streak"))
    best_streak = days(stats.get("longest_streak"))
    session = format_seconds(stats.get("current_session_seconds", 0)) if stats.get("current_session_seconds") else "Not listening"
    explored = stats.get("songs_explored", 0) or 0
    
    return f"""
    <div class="card">
        <h2>Listening Statistics</h2>
        <div class="stats-grid">
            <div class="stat-box">
                <div class="stat-label">Total Time</div>
                <div class="stat-value">{listening_time}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Total Plays</div>
                <div class="stat-value">{total_plays}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Top Artist</div>
                <div class="stat-value" style="font-size: 1.1rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">{fav_artist}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Top Track</div>
                <div class="stat-value" style="font-size: 1.1rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">{fav_track}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Top Genre</div>
                <div class="stat-value" style="font-size: 1.1rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">{fav_genre}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Current Streak</div>
                <div class="stat-value">{streak}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Best Streak</div>
                <div class="stat-value">{best_streak}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Current Session</div>
                <div class="stat-value">{session}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Songs Explored</div>
                <div class="stat-value">{explored}</div>
            </div>
        </div>
    </div>
    """

def render_recently_played_html(recently_played):
    if not recently_played or not recently_played.get("items"):
        return ""
    
    items_html = ""
    for item in recently_played.get("items", []):
        track = item.get("track", {})
        title = track.get("name", "Unknown Track")
        artists = ", ".join([a.get("name") for a in track.get("artists", [])])
        images = track.get("album", {}).get("images", [])
        cover_url = images[0].get("url") if images else ""
        played_at = format_played_at(item.get("played_at"))
        
        cover_html = f'<img src="{cover_url}" class="track-cover">' if cover_url else '<div class="track-cover" style="background:#2f3442;"></div>'
        
        items_html += f"""
        <li class="track-item">
            {cover_html}
            <div class="track-info">
                <div class="track-title">{title}</div>
                <div class="track-artist">{artists}</div>
            </div>
            <div style="font-size: 0.75rem; color: var(--text-secondary); white-space: nowrap;">{played_at}</div>
        </li>
        """
        
    return f"""
    <div class="card" style="flex: 1; min-width: 280px;">
        <h3>Recently Played</h3>
        <ul class="track-list">
            {items_html}
        </ul>
    </div>
    """

def render_top_tracks_html(top_tracks):
    if not top_tracks or not top_tracks.get("items"):
        return ""
        
    items_html = ""
    for idx, track in enumerate(top_tracks.get("items", []), 1):
        title = track.get("name", "Unknown Track")
        artists = ", ".join([a.get("name") for a in track.get("artists", [])])
        images = track.get("album", {}).get("images", [])
        cover_url = images[0].get("url") if images else ""
        duration = format_ms(track.get("duration_ms", 0))
        
        cover_html = f'<img src="{cover_url}" class="track-cover">' if cover_url else '<div class="track-cover" style="background:#2f3442;"></div>'
        
        items_html += f"""
        <li class="track-item">
            <span style="font-weight: 600; color: var(--text-secondary); width: 20px;">{idx}.</span>
            {cover_html}
            <div class="track-info">
                <div class="track-title">{title}</div>
                <div class="track-artist">{artists}</div>
            </div>
            <div style="font-size: 0.8rem; color: var(--text-secondary);">{duration}</div>
        </li>
        """
        
    return f"""
    <div class="card" style="flex: 1; min-width: 280px;">
        <h3>Top Tracks of All Time</h3>
        <ul class="track-list">
            {items_html}
        </ul>
    </div>
    """
