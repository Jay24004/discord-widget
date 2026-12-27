import html
import json
from templates.styles import TOAST_SNIPPET, render_page


ICON_PLAY = '<svg id="icon-play" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15a1 1 0 0 0 1.53.85l12-7.5a1 1 0 0 0 0-1.7l-12-7.5A1 1 0 0 0 7 4.5z"/></svg>'
ICON_PAUSE = '<svg id="icon-pause" viewBox="0 0 24 24" aria-hidden="true"><rect x="5.5" y="4" width="4.5" height="16" rx="1.3"/><rect x="14" y="4" width="4.5" height="16" rx="1.3"/></svg>'
ICON_NEXT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5.5v13a1 1 0 0 0 1.55.83L15.5 12.8a1 1 0 0 0 0-1.6L5.55 4.67A1 1 0 0 0 4 5.5z"/><rect x="17" y="4.5" width="3" height="15" rx="1.2"/></svg>'


def _script_json(value) -> str:
    """JSON that is safe inside <script>: names come from guests and could contain </script>."""
    return json.dumps(value).replace("<", "\\u003c")


def render_room_page(room: dict, is_owner: bool, state: dict) -> str:
    code = html.escape(room["code"])
    name = html.escape(room["name"])
    votes = int(room["vote_threshold"])
    vote_text = "1 vote" if votes == 1 else f"{votes} votes"

    close_form = f"""
            <form method="POST" action="/room/{code}/close" onsubmit="return confirm('Close this room for everyone?')">
                <button type="submit" class="btn btn-danger">Close</button>
            </form>""" if is_owner else ""
    # Playback controls act on the host's Spotify, so guests only get the vote
    transport = f"""
                    <button class="btn round round-main" id="play-btn" type="button">{ICON_PLAY}{ICON_PAUSE}</button>
                    <button class="btn round" id="skip-btn" type="button" aria-label="Next song" title="Next song">{ICON_NEXT}</button>
    """ if is_owner else ""

    body = f"""
<div class="shell" id="shell" data-view="player">
    <header class="room-bar glass">
        <div>
            <h1>{name}</h1>
            <p class="muted">Code <span class="room-code">{code}</span></p>
        </div>
        <div class="cluster">
            <button class="btn" id="copy-btn" type="button">Invite</button>
            <a href="/" class="btn room-home">Home</a>
            {close_form}
        </div>
    </header>

    <main class="player" aria-label="Now playing">
        <div class="player-body" id="player-active" hidden>
            <img id="cover" class="room-cover" alt="">
            <h2 class="room-title" id="track-title"></h2>
            <p class="room-artist" id="track-artist"></p>
            <div class="progress-bar"><div id="progress-fill" class="progress-fill"></div></div>
            <div class="progress-times"><span id="progress-time"></span><span id="duration-time"></span></div>
            <div class="transport">
                <button class="btn btn-sm" id="vote-skip-btn" type="button"></button>
                <div class="transport-main">{transport}</div>
                <a class="btn btn-sm" id="spotify-link" target="_blank" rel="noopener" aria-label="Listen on Spotify">Open Spotify</a>
            </div>
            <button class="next-up" id="next-up" type="button" hidden></button>
            <p class="notice" id="spotify-notice" role="status" style="margin-top: 0.8rem;" hidden></p>
        </div>
        <div class="player-body idle" id="player-idle" hidden>
            <h2 class="room-title" id="idle-title"></h2>
            <p class="room-artist" id="idle-text"></p>
            <p class="notice" id="idle-notice" role="status" style="margin-top: 0.8rem;" hidden></p>
        </div>
    </main>

    <nav class="tabs glass" aria-label="Room">
        <button class="tab tab-player" type="button" data-tab="player">Player</button>
        <button class="tab" type="button" data-tab="queue">Up next<span class="tab-count" id="tab-queue-count"></span></button>
        <button class="tab" type="button" data-tab="add">Add songs</button>
        <button class="tab" type="button" data-tab="people">People<span class="tab-count" id="tab-people-count"></span></button>
    </nav>

    <div class="panel glass">
        <button class="mini" id="mini" type="button" aria-label="Back to player" hidden>
            <img class="track-cover" id="mini-cover" alt="">
            <span class="track-info"><span class="track-title" id="mini-title" style="display: block;"></span><span class="track-artist" id="mini-artist" style="display: block;"></span></span>
        </button>

        <div class="view" data-panel="queue">
            <section>
                <div class="flex-row">
                    <h2>Room queue</h2>
                    <span class="muted" id="queue-count"></span>
                </div>
                <div id="queue-empty">
                    <p class="muted" style="margin: 0.4rem 0 0.8rem;">No songs added yet. Songs added here play first.</p>
                    <button class="btn btn-spotify" type="button" data-tab="add">Add songs</button>
                </div>
                <ul id="queue" class="track-list"></ul>
            </section>
            <section>
                <div class="flex-row">
                    <h2>Then, from the host's Spotify</h2>
                    <span class="muted" id="spotify-count"></span>
                </div>
                <p class="muted" id="spotify-empty"></p>
                <ul id="spotify-queue" class="track-list"></ul>
            </section>
        </div>

        <div class="view" data-panel="add">
            <h2>Add songs</h2>
            <form class="search-form" id="search-form" role="search">
                <input class="input" id="search-input" type="search" placeholder="Search or paste a link" aria-label="Search Spotify or paste a song, playlist or album link" maxlength="4000" autocomplete="off" required>
                <button type="submit" id="search-btn" class="btn btn-spotify">Search</button>
            </form>
            <p class="notice" id="cooldown" style="margin-top: 0.75rem;" hidden></p>
            <p class="muted" id="search-status" role="status" style="margin-top: 0.75rem;" hidden></p>
            <button type="button" id="add-all-btn" class="btn btn-spotify" style="margin-top: 0.75rem;" hidden></button>
            <ul id="search-results" class="track-list"></ul>
        </div>

        <div class="view" data-panel="people">
            <h2>In the room</h2>
            <ul class="people" id="participants"></ul>
            <p class="muted">It takes {vote_text} to skip or remove a song.</p>
        </div>
    </div>
</div>
{TOAST_SNIPPET}
<script>
const ROOM_URL = '/room/' + {_script_json(room["code"])};
const INITIAL_STATE = {_script_json(state)};
</script>
{ROOM_SCRIPT}
"""
    return render_page(f"{name} - Music room", body, "room")


# Plain string (not an f-string) so the JavaScript keeps its normal braces
ROOM_SCRIPT = """
<script>
const $ = id => document.getElementById(id);
let state = INITIAL_STATE;
let syncedAt = Date.now();
let cooldownUntil = 0;
let searching = false;
const rendered = {};

function formatMs(ms) {
    const s = Math.max(0, Math.floor((ms || 0) / 1000));
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
}

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

// Polling runs every 5s: skip lists that did not change so hover and focus survive
function changed(key, value) {
    const json = JSON.stringify(value);
    if (rendered[key] === json) return false;
    rendered[key] = json;
    return true;
}

function songCount(n) {
    return n ? n + (n === 1 ? ' song' : ' songs') : '';
}

function trackRow(track, number) {
    const li = el('li', 'track-item');
    if (number) li.append(el('span', 'track-number', number));
    const cover = el(track.cover ? 'img' : 'div', 'track-cover');
    if (track.cover) { cover.src = track.cover; cover.alt = ''; cover.loading = 'lazy'; }
    const info = el('div', 'track-info');
    const title = el('div', 'track-title');
    const link = el('a', '', track.title);
    link.href = spotifyUrl(track.uri);
    link.target = '_blank';
    link.rel = 'noopener';
    title.append(link);
    title.title = track.title;
    info.append(title, el('div', 'track-artist', track.detail));
    li.append(cover, info, el('span', 'track-meta', formatMs(track.duration)));
    return li;
}

function iconButton(symbol, label, onClick, disabled) {
    const btn = el('button', 'btn btn-icon', symbol);
    btn.type = 'button';
    btn.setAttribute('aria-label', label);
    btn.title = label;
    btn.disabled = !!disabled;
    btn.onclick = onClick;
    return btn;
}

async function request(path, options) {
    let res;
    try {
        res = await fetch(ROOM_URL + path, options);
    } catch (e) {
        throw new Error('Could not reach the server. Check your connection.');
    }
    let data = {};
    try { data = await res.json(); } catch (e) { /* handled by the status check */ }
    if (!res.ok || data.status === 'error') {
        const error = new Error(data.message || data.error || 'Something went wrong (HTTP ' + res.status + ').');
        error.data = data;
        throw error;
    }
    return data;
}

async function act(path, button, body) {
    if (button) button.disabled = true;
    const options = { method: 'POST' };
    if (body) {
        options.headers = { 'Content-Type': 'application/json' };
        options.body = JSON.stringify(body);
    }
    try {
        return await request(path, options);
    } catch (e) {
        showToast(e.message);
        if (button) button.disabled = false;
        return null;
    } finally {
        refresh();
    }
}

// 'spotify:track:abc' -> 'https://open.spotify.com/track/abc'
function spotifyUrl(uri) {
    const parts = String(uri || '').split(':');
    return 'https://open.spotify.com/' + parts.slice(1).map(encodeURIComponent).join('/');
}

function luminance(rgb) {
    const [r, g, b] = rgb.map(v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// Darkens a colour until white text on it is comfortably readable (about 7:1)
function readable(rgb) {
    while (luminance(rgb) > 0.075) rgb = rgb.map(v => v * 0.94);
    return 'rgb(' + rgb.map(Math.round).join(',') + ')';
}

// The two strongest, clearly different colours in an image, vivid ones preferred
function pickColors(img) {
    const size = 40;
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = size;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, size, size);
    const data = ctx.getImageData(0, 0, size, size).data;
    const buckets = new Map();
    for (let i = 0; i < data.length; i += 4) {
        const rgb = [data[i], data[i + 1], data[i + 2]];
        const key = rgb.map(v => v >> 5).join();
        const b = buckets.get(key) || { n: 0, sum: [0, 0, 0] };
        b.n++;
        rgb.forEach((v, c) => { b.sum[c] += v; });
        buckets.set(key, b);
    }
    const ranked = [...buckets.values()].map(b => {
        const rgb = b.sum.map(v => v / b.n);
        return { rgb, score: b.n * (0.04 + (Math.max(...rgb) - Math.min(...rgb)) / 255) };
    }).sort((a, b) => b.score - a.score);
    const first = ranked[0].rgb;
    const second = ranked.find(c => Math.hypot(...c.rgb.map((v, i) => v - first[i])) > 90);
    return [first, second ? second.rgb : first];
}

let artUrl = '';
function applyArtColors(url) {
    if (url === artUrl) return;
    artUrl = url;
    const paint = colors => ['--art-1', '--art-2'].forEach((name, i) => {
        if (colors) document.body.style.setProperty(name, readable(colors[i]));
        else document.body.style.removeProperty(name);  // back to Spotify's #191414
    });
    if (!url) return paint(null);
    const img = new Image();
    img.crossOrigin = 'anonymous';  // needed to read pixels; Spotify's image host allows it
    img.onload = () => {
        if (url !== artUrl) return;
        try { paint(pickColors(img)); } catch (e) { paint(null); }
    };
    img.onerror = () => { if (url === artUrl) paint(null); };
    img.src = url;
}

function renderPlayer() {
    const pb = state.playback;
    const hasTrack = !!pb.track_id;
    const notice = state.spotify_notice || '';
    $('player-active').hidden = !hasTrack;
    $('player-idle').hidden = hasTrack;
    $('mini').hidden = !hasTrack;
    for (const id of ['spotify-notice', 'idle-notice']) {
        $(id).hidden = !notice;
        $(id).textContent = notice;
    }
    applyArtColors(pb.cover_url);
    if (hasTrack) {
        $('track-title').textContent = $('mini-title').textContent = $('track-title').title = pb.title;
        $('track-artist').textContent = $('mini-artist').textContent = pb.artists;
        $('spotify-link').href = spotifyUrl('spotify:track:' + pb.track_id);
        for (const id of ['cover', 'mini-cover']) {
            $(id).hidden = !pb.cover_url;
            if (pb.cover_url && $(id).src !== pb.cover_url) $(id).src = pb.cover_url;
        }
        $('vote-skip-btn').textContent = (state.user_voted_skip ? 'Voted ' : 'Vote skip ')
            + state.skip_votes + '/' + state.vote_threshold;
        $('vote-skip-btn').disabled = state.user_voted_skip || !pb.is_playing;
        if (state.is_owner) {
            $('icon-play').toggleAttribute('hidden', pb.is_playing);
            $('icon-pause').toggleAttribute('hidden', !pb.is_playing);
            $('play-btn').setAttribute('aria-label', pb.is_playing ? 'Pause' : 'Play');
            $('skip-btn').disabled = false;
        }
        const room = state.queue[0], host = state.spotify_queue[0];
        $('next-up').hidden = !room && !host;
        $('next-up').textContent = 'Up next: ' + (room ? room.track_name : host ? host.name : '');
    } else if (notice) {
        $('idle-title').textContent = 'Playback unavailable';
        $('idle-text').textContent = 'Search and the room queue still work.';
    } else {
        $('idle-title').textContent = 'Nothing playing';
        $('idle-text').textContent = 'Playback appears here when the host starts a song on Spotify.';
    }
    tick();
}

const wide = window.matchMedia('(min-width: 861px)');
let view = 'player';
function showView(next) {
    view = next;
    // Wide screens always show the player, so its tab means "show the queue beside it"
    const panel = view === 'player' ? 'queue' : view;
    $('shell').dataset.view = view;
    document.querySelectorAll('[data-panel]').forEach(p => { p.hidden = p.dataset.panel !== panel; });
    document.querySelectorAll('.tab').forEach(t => {
        t.setAttribute('aria-pressed', String(t.dataset.tab === (wide.matches ? panel : view)));
    });
}
wide.addEventListener('change', () => showView(view));

async function togglePlay() {
    const btn = $('play-btn');
    btn.disabled = true;
    try {
        const data = await (await fetch('/player/toggle', { method: 'POST' })).json();
        if (data.status !== 'success') throw new Error(data.message || 'Could not change playback');
        const pb = state.playback;
        if (pb.is_playing) pb.progress_ms += Date.now() - syncedAt;
        syncedAt = Date.now();
        pb.is_playing = data.is_playing;
        renderPlayer();
        // Spotify needs a moment before it reports the change
        setTimeout(refresh, 1500);
    } catch (e) {
        showToast(e.message);
    } finally {
        btn.disabled = false;
    }
}

function renderParticipants() {
    if (!changed('people', state.participants)) return;
    $('tab-people-count').textContent = state.participants.length;
    $('participants').replaceChildren(...state.participants.map(p => {
        const li = el('li', 'person');
        const img = el('img', 'person-avatar');
        img.alt = '';
        img.referrerPolicy = 'no-referrer';  // the room code is in this page's address
        img.onerror = () => img.replaceWith(el('span', 'person-avatar avatar-initial', p.display_name.slice(0, 1).toUpperCase()));
        img.src = p.avatar_url;
        const role = [p.is_owner && 'Host', p.is_you && 'You'].filter(Boolean).join(', ');
        li.append(img, el('span', 'person-name', p.display_name), el('span', 'muted', role));
        return li;
    }));
}

function renderQueue() {
    const items = state.queue;
    if (!changed('queue', [items, state.vote_threshold])) return;
    $('queue-count').textContent = songCount(items.length);
    $('tab-queue-count').textContent = items.length || '';
    $('queue-empty').hidden = items.length > 0;
    $('queue').replaceChildren(...items.map((item, i) => {
        const li = trackRow({
            title: item.track_name,
            uri: item.track_uri,
            detail: item.artist_name + ', added by ' + item.added_by_name,
            cover: item.album_cover,
            duration: item.duration_ms
        }, i + 1);
        li.classList.add('queue-item');
        const path = '/queue/' + item.id;
        const actions = el('div', 'track-actions');
        if (state.is_owner) {
            const post = (suffix, body) => e => act(path + suffix, e.currentTarget, body);
            actions.append(
                iconButton('\\u25B6\\uFE0E', 'Play ' + item.track_name + ' now', post('/play')),
                iconButton('\\u2191', 'Move ' + item.track_name + ' up', post('/move', { direction: 'up' }), i === 0),
                iconButton('\\u2193', 'Move ' + item.track_name + ' down', post('/move', { direction: 'down' }), i === items.length - 1),
                iconButton('\\u2715', 'Remove ' + item.track_name, post('/remove'))
            );
        } else {
            const vote = el('button', 'btn btn-sm',
                (item.user_voted_remove ? 'Voted ' : 'Vote to remove ') + item.remove_votes + '/' + state.vote_threshold);
            vote.type = 'button';
            vote.disabled = item.user_voted_remove;
            vote.onclick = () => act(path + '/vote-remove', vote);
            actions.append(vote);
        }
        li.append(actions);
        return li;
    }));
}

function renderSpotifyQueue() {
    const items = state.spotify_queue;
    $('spotify-empty').hidden = items.length > 0;
    $('spotify-empty').textContent = state.spotify_notice
        ? 'The queue will show here once Spotify updates resume.'
        : 'Nothing is lined up on the host\\u2019s Spotify.';
    if (!changed('spotify', items)) return;
    $('spotify-count').textContent = songCount(items.length);
    $('spotify-queue').replaceChildren(...items.map((t, i) => trackRow(
        { title: t.name, uri: t.uri, detail: t.artists, cover: t.album_cover, duration: t.duration_ms }, i + 1)));
}

function applyState(next) {
    state = next;
    syncedAt = Date.now();
    cooldownUntil = Date.now() + (state.cooldown_remaining || 0) * 1000;
    renderPlayer();
    renderParticipants();
    renderQueue();
    renderSpotifyQueue();
}

function tick() {
    const wait = Math.ceil((cooldownUntil - Date.now()) / 1000);
    $('cooldown').hidden = wait <= 0;
    if (wait > 0) $('cooldown').textContent = 'You can add another song in ' + wait + ' sec.';
    document.querySelectorAll('.add-btn').forEach(b => { b.disabled = wait > 0 || !!b.dataset.busy; });

    const pb = state.playback;
    if (!pb.track_id) return;
    const now = Math.min(pb.duration_ms, pb.progress_ms + (pb.is_playing ? Date.now() - syncedAt : 0));
    $('progress-fill').style.width = (now / pb.duration_ms * 100) + '%';
    $('progress-time').textContent = formatMs(now);
    $('duration-time').textContent = formatMs(pb.duration_ms);
}

let refreshSeq = 0;
async function refresh() {
    const seq = ++refreshSeq;
    try {
        const res = await fetch(ROOM_URL + '/state');
        if (res.status === 404 || res.status === 401) {
            window.location.href = res.status === 404 ? '/join' : ROOM_URL;
            return;
        }
        // A newer refresh may already have finished; never paint older data over it
        if (res.ok && seq === refreshSeq) applyState(await res.json());
    } catch (e) { /* offline: keep the last state, the next poll retries */ }
}

function searchStatus(text, isError) {
    $('search-status').hidden = !text;
    $('search-status').textContent = text;
    $('search-status').classList.toggle('error-text', !!isError);
}

$('search-form').onsubmit = async e => {
    e.preventDefault();
    const q = $('search-input').value.trim();
    if (!q || searching) return;
    searching = true;
    $('search-btn').disabled = true;
    clearResults();
    searchStatus('Searching...');
    try {
        const found = await request('/search?q=' + encodeURIComponent(q));
        const tracks = found.tracks;
        const fromLink = found.total !== undefined;
        if (!tracks.length) {
            searchStatus(fromLink ? 'There are no songs to add in that link.'
                : 'No songs found for "' + q + '". Try a different spelling.');
        } else if (fromLink && (found.name || tracks.length > 1)) {
            const count = found.total > tracks.length
                ? 'showing ' + tracks.length + ' of ' + found.total + ' songs' : songCount(tracks.length);
            searchStatus((found.name ? found.name + ': ' : '') + count
                + (state.is_owner ? '' : '. Pick the ones you want to add.'));
            if (state.is_owner) showAddAll(tracks);
        } else {
            searchStatus('');
        }
        $('search-results').replaceChildren(...tracks.map(resultRow));
        tick();
    } catch (err) {
        searchStatus(err.message, true);
    } finally {
        searching = false;
        $('search-btn').disabled = false;
    }
};

function clearResults() {
    $('search-results').replaceChildren();
    $('add-all-btn').hidden = true;
}

function trackBody(t) {
    return {
        track_id: t.id, track_uri: t.uri, track_name: t.name,
        artist_name: t.artists, album_cover: t.album_cover, duration_ms: t.duration_ms
    };
}

function showAddAll(tracks) {
    const btn = $('add-all-btn');
    btn.hidden = false;
    btn.disabled = false;
    btn.textContent = 'Add all ' + songCount(tracks.length);
    btn.onclick = async () => {
        const data = await act('/queue/bulk', btn, { tracks: tracks.map(trackBody) });
        if (!data) return;
        clearResults();
        $('search-input').value = '';
        searchStatus('');
        showToast('Added ' + songCount(data.added));
    };
}

function resultRow(t) {
    const li = trackRow({ title: t.name, uri: t.uri, detail: t.artists, cover: t.album_cover, duration: t.duration_ms });
    const add = el('button', 'btn btn-sm btn-spotify add-btn', 'Add');
    add.type = 'button';
    add.setAttribute('aria-label', 'Add ' + t.name);
    add.onclick = async () => {
        add.dataset.busy = '1';
        const data = await act('/queue', add, trackBody(t));
        if (data) {
            add.textContent = 'Added';
        } else {
            delete add.dataset.busy;
        }
    };
    li.append(add);
    return li;
}

$('search-input').addEventListener('input', () => {
    if (!$('search-input').value) { clearResults(); searchStatus(''); }
});
$('vote-skip-btn').onclick = () => act('/vote-skip', $('vote-skip-btn'));
if ($('skip-btn')) $('skip-btn').onclick = () => act('/skip', $('skip-btn'));
$('copy-btn').onclick = async () => {
    const url = location.origin + ROOM_URL;
    try {
        await navigator.clipboard.writeText(url);
        showToast('Invite link copied');
    } catch (e) {
        // The clipboard API needs HTTPS or localhost
        window.prompt('Copy this invite link:', url);
    }
};

document.querySelectorAll('[data-tab]').forEach(b => { b.onclick = () => showView(b.dataset.tab); });
$('next-up').onclick = () => showView('queue');
$('mini').onclick = () => showView('player');
if ($('play-btn')) $('play-btn').onclick = togglePlay;
showView('player');
applyState(state);
setInterval(tick, 1000);
setInterval(refresh, 5000);  // also in background tabs: presence expires after 2 minutes
document.addEventListener('visibilitychange', () => { if (!document.hidden) refresh(); });
</script>
"""
