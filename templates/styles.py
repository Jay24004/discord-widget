# Shared styling for every page. Green is reserved for playback and add actions.
CSS_STYLING = """
<style>
    :root {
        color-scheme: dark;
        --bg-main: #17141f;
        --bg-card: #211d2c;
        --bg-raised: #2e283b;
        --bg-raised-hover: #3a334a;
        --text-primary: #f3eff8;
        --text-secondary: #b3aac3;
        --accent-discord: #5865f2;
        --accent-spotify: #1ed760;
        --on-spotify: #08240f;
        --border-color: #383147;
        --scroll-thumb: #574d6e;
        --chart-bar: #9178e0;
        --error-color: #ff8f8f;
        --notice-color: #f4c56a;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    html, .scroll-list { scrollbar-color: var(--scroll-thumb) transparent; scrollbar-width: thin; }

    body {
        font-family: 'Segoe UI Variable Text', 'Segoe UI', system-ui, -apple-system, sans-serif;
        background: var(--bg-main);
        color: var(--text-primary);
        line-height: 1.5;
        padding: 2rem 1.25rem 4rem;
    }
    button, input { font: inherit; }
    a { color: inherit; }
    [hidden] { display: none !important; }
    .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    :focus-visible { outline: 2px solid var(--accent-spotify); outline-offset: 2px; }

    .container { max-width: 1080px; margin: 0 auto; }
    .center-page { min-height: calc(100vh - 6rem); display: flex; align-items: center; justify-content: center; }
    .center-page > .card { width: 100%; max-width: 440px; margin: 0; }

    /* Type */
    h1, h2, h3 { font-family: 'Segoe UI Variable Display', 'Segoe UI', system-ui, sans-serif; line-height: 1.2; font-weight: 650; text-wrap: balance; }
    h1 { font-size: 1.9rem; letter-spacing: -0.02em; }
    h2 { font-size: 1.2rem; letter-spacing: -0.01em; }
    h3 { font-size: 1rem; }
    p { color: var(--text-secondary); max-width: 65ch; }
    .muted { color: var(--text-secondary); font-size: 0.875rem; }
    .notice { color: var(--notice-color); font-size: 0.875rem; }
    .error-text { color: var(--error-color); }

    /* Surfaces and layout */
    .card { background: var(--bg-card); border-radius: 14px; padding: 1.5rem; margin-bottom: 1.25rem; }
    .stack > * + * { margin-top: 1rem; }
    .flex-row { display: flex; align-items: center; justify-content: space-between; gap: 1rem; flex-wrap: wrap; }
    .cluster { display: flex; align-items: center; gap: 0.6rem; flex-wrap: wrap; }
    .page-header { margin-bottom: 1.75rem; }
    .two-up { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 1.25rem; align-items: start; }
    .two-up > .card { margin-bottom: 0; }

    /* Buttons */
    .btn {
        display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem;
        min-height: 40px; padding: 0.45rem 1.1rem; border: 0; border-radius: 999px;
        background: var(--bg-raised); color: var(--text-primary);
        font-size: 0.925rem; font-weight: 600; text-decoration: none; white-space: nowrap; cursor: pointer;
    }
    .btn:hover { background: var(--bg-raised-hover); }
    .btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .btn-spotify { background: var(--accent-spotify); color: var(--on-spotify); }
    .btn-spotify:hover { background: #3be477; }
    .btn-discord { background: var(--accent-discord); color: #fff; }
    .btn-discord:hover { background: #4752c4; }
    .btn-danger { background: transparent; color: var(--error-color); box-shadow: inset 0 0 0 1px currentColor; }
    .btn-danger:hover { background: rgba(255, 143, 143, 0.12); }
    .btn-sm { min-height: 34px; padding: 0.25rem 0.8rem; font-size: 0.85rem; }
    .btn-icon { width: 34px; min-height: 34px; padding: 0; background: transparent; color: var(--text-secondary); font-size: 1rem; }
    .btn-icon:hover { color: var(--text-primary); }
    .btn-block { width: 100%; }

    /* Forms */
    .form-group { margin-bottom: 1rem; }
    .form-label { display: block; font-size: 0.875rem; color: var(--text-secondary); margin-bottom: 0.35rem; }
    .form-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 0 1rem; }
    .input {
        width: 100%; min-height: 42px; padding: 0.5rem 0.85rem; border-radius: 8px;
        border: 1px solid var(--border-color); background: var(--bg-main); color: var(--text-primary);
    }
    .input::placeholder { color: #8d84a0; }
    .input-code { text-transform: uppercase; letter-spacing: 0.08em; }
    .input-code::placeholder { text-transform: none; letter-spacing: 0; }
    .alert-error { background: rgba(255, 143, 143, 0.12); color: var(--error-color); padding: 0.65rem 0.9rem; border-radius: 8px; font-size: 0.9rem; margin-bottom: 1rem; }

    /* People */
    .avatar { width: 40px; height: 40px; border-radius: 50%; object-fit: cover; }
    .avatar-initial { display: grid; place-items: center; background: var(--bg-raised); font-weight: 650; }
    .account { display: flex; align-items: center; gap: 0.7rem; }
    .people { list-style: none; display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 1.25rem 0.75rem; margin: 1.1rem 0 1.5rem; }
    .person { display: flex; flex-direction: column; align-items: center; text-align: center; min-width: 0; }
    .person-avatar { width: 76px; height: 76px; border-radius: 50%; margin-bottom: 0.5rem; font-size: 1.6rem; box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.35); }
    .person-name { max-width: 100%; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    /* Track lists */
    .track-list { list-style: none; }
    /* Long lists scroll inside their card. Side padding makes room for the rows' hover area. */
    .scroll-list { max-height: min(25rem, 65vh); overflow-y: auto; overscroll-behavior: contain; margin: 0.6rem -0.75rem 0 -0.5rem; padding: 0 0.75rem 0 0.5rem; }
    .scroll-list:hover { --scroll-thumb: #7a6d98; }
    .room .scroll-list:hover { --scroll-thumb: rgba(255, 255, 255, 0.55); }
    .track-item { display: flex; align-items: center; gap: 0.8rem; padding: 0.5rem; margin: 0 -0.5rem; border-radius: 8px; }
    .track-item:hover { background: var(--bg-raised); }
    .track-number { width: 1.4rem; text-align: right; color: var(--text-secondary); font-variant-numeric: tabular-nums; font-size: 0.875rem; }
    .track-cover { width: 44px; height: 44px; border-radius: 4px; object-fit: cover; background: var(--bg-raised); flex: none; }
    .track-info { flex: 1; min-width: 0; }
    .track-title, .track-artist { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .track-title { font-weight: 600; }
    .track-artist { font-size: 0.85rem; color: var(--text-secondary); }
    .track-meta { font-size: 0.85rem; color: var(--text-secondary); font-variant-numeric: tabular-nums; white-space: nowrap; }
    .track-actions { display: flex; align-items: center; gap: 0.15rem; }

    /* Player */
    .progress-bar { height: 5px; background: rgba(255, 255, 255, 0.16); border-radius: 3px; overflow: hidden; margin-top: 1rem; }
    .progress-fill { height: 100%; background: var(--accent-spotify); border-radius: inherit; }
    .progress-times { display: flex; justify-content: space-between; margin-top: 0.35rem; font-size: 0.8rem; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
    .now-playing { display: flex; align-items: center; gap: 1rem; min-width: 0; flex: 1 1 260px; }
    .now-playing .track-cover { width: 76px; height: 76px; border-radius: 6px; }

    /* Statistics */
    .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 1.25rem 1.5rem; margin-top: 1.1rem; }
    .stats dt { color: var(--text-secondary); font-size: 0.875rem; }
    .stats dd { font-size: 1.2rem; font-weight: 650; overflow-wrap: anywhere; line-height: 1.3; }

    .charts { margin-top: 1.75rem; gap: 2rem; }
    .chart figcaption { display: flex; justify-content: space-between; gap: 1rem; font-weight: 600; font-size: 0.925rem; margin-bottom: 0.75rem; }
    .chart figcaption .muted { font-weight: 400; }
    .bars { list-style: none; display: flex; gap: 2px; height: 120px; border-bottom: 1px solid var(--border-color); }
    .bar { position: relative; flex: 1; display: flex; align-items: flex-end; justify-content: center; }
    .bar-fill { width: 100%; max-width: 24px; background: var(--chart-bar); border-radius: 4px 4px 0 0; }
    .bar:hover { background: rgba(255, 255, 255, 0.06); }
    .bar:hover::after {
        content: attr(data-tip); position: absolute; bottom: calc(100% + 6px); left: 50%; transform: translateX(-50%); z-index: 2;
        padding: 0.3rem 0.6rem; border-radius: 6px; background: var(--text-primary); color: var(--bg-main);
        font-size: 0.8rem; font-weight: 600; white-space: nowrap; pointer-events: none;
    }
    .bar-start:hover::after { left: 0; transform: none; }
    .bar-end:hover::after { left: auto; right: 0; transform: none; }
    .chart-ticks { display: flex; justify-content: space-between; margin-top: 0.4rem; font-size: 0.8rem; color: var(--text-secondary); font-variant-numeric: tabular-nums; }
    .facts { list-style: none; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 280px), 1fr)); gap: 0.9rem 2rem; }

    /* Room: a full-screen player whose colours come from the current cover (templates/room.py).
       Spotify's design rules: never blur, crop or cover artwork; extract its colours for
       backgrounds and fall back to #191414. So the glass only ever sits over the colour
       backdrop, and lists end above the tab bar instead of scrolling behind it. */
    @property --art-1 { syntax: '<color>'; inherits: true; initial-value: #191414; }
    @property --art-2 { syntax: '<color>'; inherits: true; initial-value: #191414; }
    html:has(.room) { --scroll-thumb: rgba(255, 255, 255, 0.34); }
    .room {
        --bg-main: #191414;
        --bg-raised: rgba(255, 255, 255, 0.14);
        --bg-raised-hover: rgba(255, 255, 255, 0.24);
        --text-primary: #fff;
        --text-secondary: rgba(255, 255, 255, 0.8);
        --border-color: rgba(255, 255, 255, 0.2);
        --scroll-thumb: rgba(255, 255, 255, 0.34);
        --error-color: #ffc2c2;
        --notice-color: #ffe2a8;
        height: 100vh; height: 100dvh; padding: 1rem; overflow: hidden;
        transition: --art-1 1.2s ease, --art-2 1.2s ease;
    }
    .room::before {
        content: ''; position: fixed; inset: 0; z-index: -1;
        background:
            radial-gradient(48vmax 42vmax at 88% 8%, var(--art-2), transparent 72%),
            radial-gradient(40vmax 40vmax at 62% 96%, var(--art-1), transparent 70%),
            radial-gradient(52vmax 46vmax at 6% 30%, var(--art-1), transparent 74%),
            color-mix(in srgb, var(--art-1) 40%, #191414);
    }
    .glass {
        background: linear-gradient(155deg, rgba(255, 255, 255, 0.17), rgba(255, 255, 255, 0.04) 42%, rgba(255, 255, 255, 0.08)), rgba(20, 16, 16, 0.26);
        -webkit-backdrop-filter: blur(30px) saturate(175%); backdrop-filter: blur(30px) saturate(175%);
        border: 1px solid rgba(255, 255, 255, 0.16);
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.32), inset 0 -1px 0 rgba(255, 255, 255, 0.07), 0 18px 48px rgba(0, 0, 0, 0.26);
    }
    @media (prefers-reduced-transparency: reduce) { .glass { background: #2a2323; -webkit-backdrop-filter: none; backdrop-filter: none; } }
    .room :focus-visible { outline-color: #fff; }
    .room .btn-spotify { background: #fff; color: #191414; }
    .room .btn-spotify:hover { background: #e4e0e0; }
    .room .btn:active, .room .tab:active { transform: scale(0.96); }
    .room .progress-fill { background: #fff; }
    .room .input { background: rgba(0, 0, 0, 0.24); border-radius: 999px; padding-inline: 1.1rem; }
    .room .input::placeholder { color: rgba(255, 255, 255, 0.72); }
    .room .toast { background: #fff; color: #191414; border-radius: 999px; bottom: auto; top: 1.25rem; }

    .shell { height: 100%; max-width: 1320px; margin: 0 auto; display: grid; gap: 1rem;
        grid-template: 'bar bar' auto 'player tabs' auto 'player panel' minmax(0, 1fr) / minmax(0, 1.1fr) minmax(400px, 1fr); }
    .room-bar { grid-area: bar; border-radius: 24px; padding: 0.6rem 0.7rem 0.6rem 1.25rem; display: flex; align-items: center; justify-content: space-between; gap: 1rem; }
    .room-bar h1 { font-size: 1.05rem; letter-spacing: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .room-bar > div:first-child { min-width: 0; }
    .room-bar .cluster { flex-wrap: nowrap; }
    .room-code { font-weight: 700; letter-spacing: 0.12em; user-select: all; }

    .player { grid-area: player; display: grid; place-items: center; min-height: 0; overflow-y: auto; }
    .player-body { width: max(220px, min(100%, 460px, calc(100dvh - 440px))); }
    .player-body.idle { width: min(100%, 460px); }
    .room-cover { display: block; width: 100%; height: auto; border-radius: 8px; box-shadow: 0 26px 60px rgba(0, 0, 0, 0.42); margin-bottom: 1.4rem; }
    .room-title { font-size: 1.75rem; font-weight: 700; letter-spacing: -0.02em; line-height: 1.15; overflow-wrap: anywhere;
        display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; padding-bottom: 0.1em; }
    .room-artist { font-size: 1.1rem; }
    .transport { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 0.75rem; margin-top: 0.9rem; }
    .transport > :first-child { justify-self: start; }
    .transport > :last-child { justify-self: end; }
    .transport-main { display: flex; align-items: center; gap: 0.6rem; }
    .round { width: 52px; height: 52px; min-height: 0; padding: 0; border-radius: 50%; }
    .round svg { width: 24px; height: 24px; fill: currentColor; }
    .round-main { width: 68px; height: 68px; background: #fff; color: #191414; }
    .round-main:hover { background: #e4e0e0; }
    .round-main svg { width: 30px; height: 30px; }
    .next-up { display: block; width: 100%; margin-top: 1.1rem; padding: 0.55rem 1rem; border: 0; border-radius: 999px; background: rgba(255, 255, 255, 0.1);
        color: var(--text-secondary); font-size: 0.9rem; text-align: center; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .next-up:hover { background: var(--bg-raised-hover); }

    .tabs { grid-area: tabs; display: flex; gap: 0.25rem; padding: 0.3rem; border-radius: 999px; }
    .tab { flex: 1; min-height: 42px; padding: 0 0.75rem; border: 0; border-radius: 999px; background: transparent; color: var(--text-secondary);
        font-weight: 600; font-size: 0.925rem; white-space: nowrap; cursor: pointer; }
    .tab:hover { color: #fff; }
    .tab[aria-pressed='true'] { background: rgba(255, 255, 255, 0.22); color: #fff; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.3); }
    .tab-count { margin-left: 0.35rem; font-variant-numeric: tabular-nums; opacity: 0.85; }
    .tab-player, .mini { display: none; }

    .panel { grid-area: panel; border-radius: 28px; min-height: 0; overflow: hidden; }
    .view { height: 100%; overflow-y: auto; overscroll-behavior: contain; padding: 1.25rem 1.25rem 1.5rem; container-type: inline-size;
        scrollbar-width: thin; scrollbar-color: var(--scroll-thumb) transparent; }
    .view section + section { margin-top: 1.75rem; }
    .view .track-list { margin-top: 0.6rem; }
    .track-item:hover { background: rgba(255, 255, 255, 0.1); }
    @container (max-width: 560px) { .queue-item .track-meta { display: none; } }
    @container (max-width: 400px) {
        .queue-item { flex-wrap: wrap; }
        .queue-item .track-info { flex-basis: calc(100% - 7rem); }
        .queue-item .track-actions { margin-left: auto; }
    }
    .track-title a { text-decoration: none; }
    .track-title a:hover { text-decoration: underline; }
    .search-form { display: flex; gap: 0.6rem; margin-top: 0.9rem; }
    .search-form .input { flex: 1; min-width: 0; }

    .toast {
        position: fixed; left: 50%; bottom: 1.5rem; transform: translateX(-50%); z-index: 10;
        width: max-content; max-width: calc(100vw - 2rem); padding: 0.7rem 1.1rem; border-radius: 10px;
        background: var(--text-primary); color: var(--bg-main); font-weight: 600; font-size: 0.925rem;
        box-shadow: 0 8px 30px rgba(0, 0, 0, 0.45);
    }

    @media (max-width: 800px) {
        body { padding: 1.25rem 0.9rem 4rem; }
        .card { padding: 1.1rem; }
    }
    /* Phones: one view at a time, switched from the tab bar at the bottom */
    @media (max-width: 860px) {
        .room { padding: 0.75rem; }
        .shell { gap: 0.75rem; grid-template: 'bar' auto 'main' minmax(0, 1fr) 'tabs' auto / minmax(0, 1fr); }
        .player, .panel { grid-area: main; }
        .room-cover { border-radius: 4px; }
        .tab-player { display: block; }
        .tab { padding: 0 0.3rem; font-size: 0.875rem; min-height: 46px; }
        .shell[data-view='player'] .panel, .shell:not([data-view='player']) .player { display: none; }
        .shell:not([data-view='player']) .panel { display: flex; flex-direction: column; }
        .view { flex: 1; min-height: 0; padding: 1rem 1rem 1.25rem; }
        .mini:not([hidden]) { display: flex; align-items: center; gap: 0.75rem; width: 100%; padding: 0.7rem 1rem; border: 0; border-bottom: 1px solid var(--border-color);
            background: transparent; color: inherit; text-align: left; cursor: pointer; }
        .room-bar { padding-left: 1rem; }
        .room-bar .btn { padding-inline: 0.75rem; font-size: 0.85rem; min-height: 38px; }
    }
    @media (max-width: 860px) and (max-height: 720px) { .next-up { display: none; } }
    @media (max-width: 480px) {
        .room-home { display: none; }
        /* The host has more buttons: play and next get their own row */
        .transport:has(.round) { grid-template-columns: 1fr 1fr; }
        .transport:has(.round) .transport-main { grid-row: 1; grid-column: 1 / -1; justify-self: center; }
        .player-body:has(.round) { width: max(230px, min(100%, calc(100dvh - 490px))); }
    }
    @media (prefers-reduced-motion: reduce) { .room { transition: none; } }
</style>
"""

# showToast() for pages that report action results
TOAST_SNIPPET = """
<div id="toast" class="toast" role="status" hidden></div>
<script>
let toastTimer;
function showToast(message) {
    const el = document.getElementById('toast');
    el.textContent = message;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 5000);
}
</script>
"""


def render_page(title: str, body: str, body_class: str = "") -> str:
    """Wraps page content in the shared document. title and body must already be escaped."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    {CSS_STYLING}
</head>
<body class="{body_class}">
{body}
</body>
</html>"""
