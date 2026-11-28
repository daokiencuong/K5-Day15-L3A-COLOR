# -*- coding: utf-8 -*-
"""Build tour.html from food.html: adds prompt bar, Leaflet map, itinerary sidebar."""
from pathlib import Path

ROOT = Path(__file__).parent.parent
src = ROOT / "food.html"
dest = ROOT / "tour.html"

s = src.read_text(encoding="utf-8")

# ---------- head: title + leaflet ----------
OLD_TITLE = "<title>Hà Nội Ăn Gì? — Tour Ẩm Thực Hà Nội</title>"
assert OLD_TITLE in s, "title anchor not found"
s = s.replace(
    OLD_TITLE,
    "<title>Hà Nội Ăn Gì? · COLOR</title>")
s = s.replace(
    "</head>",
    '<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>\n'
    '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"><' + "/script>\n"
    '<link rel="stylesheet" href="https://api.mapbox.com/mapbox-gl-js/v3.17.0/mapbox-gl.css"/>\n'
    '<script src="https://api.mapbox.com/mapbox-gl-js/v3.17.0/mapbox-gl.js"><' + "/script>\n"
    '<script defer src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.100.0" '
    'integrity="sha384-NjOMWX/9jMIy9Lerrv8fNnbCxbdHWZ2eIND8LhjTaJ3jb9tkasA9+ITPvVcTGZFG" '
    'crossorigin="anonymous"></script>\n'
    '<script defer src="mapbox-token.js"></script>\n'
    '<script defer src="tour-map.js"></script>\n'
    '<script defer src="tour.js"></script>\n'
    '<script defer src="nearby.js"></script>\n</head>', 1)

# ---------- CSS ----------
EXTRA_CSS = r"""
/* ===== prompt bar ===== */
.prompt-wrap{position:fixed;left:50%;transform:translateX(-50%);bottom:calc(var(--n)*30);z-index:30;width:min(720px,92vw);display:flex;flex-direction:column;align-items:center;gap:10px}
.chips{display:flex;gap:8px;flex-wrap:wrap;justify-content:center}
.prompt-tools{display:flex;gap:8px;flex-wrap:wrap;justify-content:center}
.chip{min-height:38px;background:#31202e;border:1px solid #79576d;color:#fff5ea;font:inherit;font-size:13px;font-weight:650;padding:7px 14px;border-radius:999px;cursor:pointer;box-shadow:0 3px 10px #21182030;transition:background .2s,border-color .2s}
.chip:hover{background:#4a2c45;border-color:#e4abce}
.nearby-trigger{background:#ffe3a2;border-color:#e6b85d;color:#302016;font-weight:750;display:inline-flex;align-items:center;gap:7px}
.nearby-trigger:hover{background:#ffd47b;border-color:#a7772b}
.nearby-trigger::before{content:"";width:9px;height:9px;border:1.5px solid currentColor;border-radius:50%;box-shadow:5px 5px 0 -4px currentColor}
.prompt-bar{display:flex;align-items:center;gap:10px;width:100%;background:#211820f5;border:1px solid #ffffff38;border-radius:999px;padding:7px 7px 7px 16px;box-shadow:0 10px 30px #21182065}
.prompt-bar:focus-within{border-color:#e4abce;box-shadow:0 0 0 3px #e4abce55,0 10px 30px #21182065}
.prompt-icon{font-size:20px;line-height:1}
.prompt-bar input{flex:1;min-width:0;background:none;border:0;color:#fff;font-family:inherit;font-size:16px;font-weight:400}
.prompt-bar input:focus{outline:none}
.prompt-bar input::placeholder{color:#dccbd8;opacity:1}
.prompt-go{flex:0 0 auto;width:44px;height:44px;border-radius:50%;border:1px solid #e4abce66;background:linear-gradient(123deg,#9b008b,#7621b0 55%,#9f3d23);color:#fff;font-size:21px;cursor:pointer;display:grid;place-items:center;transition:filter .2s,transform .2s}
.prompt-go:hover:not(:disabled){filter:brightness(1.15)}
.prompt-go:active:not(:disabled){transform:scale(.94)}
.prompt-go:disabled{opacity:.55;cursor:default}
.tour-loading:not([hidden]){display:flex;align-items:center;align-self:flex-start;gap:8px;margin:0;padding:8px 14px;border:1px solid #79576d;border-radius:999px;background:#31202e;color:#fff5ea;font-size:14px;font-weight:650;box-shadow:0 3px 10px #21182030}
.tour-loading::before{content:"";width:12px;height:12px;border:2px solid #e4abce66;border-top-color:#ffe3a2;border-radius:50%;animation:tour-loading-spin .8s linear infinite}
@keyframes tour-loading-spin{to{transform:rotate(1turn)}}
@media (prefers-reduced-motion:reduce){.tour-loading::before{animation:none}}
body.map-mode .chips{display:none}
body.map-mode .prompt-tools{justify-content:flex-start}
body.map-mode .prompt-wrap{left:24px;transform:none;bottom:24px;width:min(420px,calc(100vw - 480px));align-items:stretch}

/* dark-look map from standard OSM tiles (no API key needed) */
.leaflet-tile-pane{filter:invert(1) hue-rotate(200deg) saturate(.35) brightness(.9) contrast(1.05)}
.leaflet-container{background:#0C0C0C}

/* ===== tour app / map mode ===== */
#tourApp{position:fixed;inset:0;z-index:20;opacity:0;visibility:hidden;transition:opacity .45s ease,visibility 0s linear .45s}
body.map-mode #tourApp{opacity:1;visibility:visible;transition:opacity .45s ease}
body.map-mode .stage,body.map-mode .ui .header,body.map-mode .ui .arrow,body.map-mode .ui .shop,body.map-mode .ui .tour-meta{opacity:0;pointer-events:none;transition:opacity .4s}
body.map-mode .stage{transform:scale(1.05)}
#map{position:absolute;inset:0;background:#0C0C0C}
.map-back{position:absolute;top:18px;left:18px;width:42px;height:42px;border-radius:999px;border:1px solid rgba(255,255,255,.16);background:rgba(12,12,12,.8);color:#fff;font-size:16px;cursor:pointer;z-index:1001;display:grid;place-items:center;backdrop-filter:blur(10px)}
.map-back:hover{background:rgba(255,255,255,.12)}

/* ===== sidebar ===== */
.sidebar{position:absolute;top:16px;right:16px;bottom:16px;width:min(408px,92vw);background:rgba(10,10,12,.94);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border:1px solid rgba(255,255,255,.09);border-radius:24px;display:flex;flex-direction:column;overflow:hidden;transform:translateX(120%);transition:transform .5s cubic-bezier(.22,.8,.3,1);z-index:1002}
body.map-mode .sidebar{transform:translateX(0);transition-delay:.12s}
.sb-handle{display:none}
.sb-head{padding:22px 22px 14px;border-bottom:1px solid rgba(255,255,255,.08)}
.sb-kicker{font-size:11px;font-weight:600;letter-spacing:.26em;text-transform:uppercase;color:#F5C542;margin-bottom:8px}
.sb-title{font-family:'Google Sans',sans-serif;font-weight:800;font-size:26px;line-height:1.15;color:#fff;letter-spacing:-.01em}
.sb-summary{margin-top:8px;font-size:13.5px;line-height:1.55;color:rgba(255,255,255,.78);font-weight:300}
.sb-stats{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.sb-stat{font-size:11.5px;font-weight:500;color:#fff;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.1);padding:5px 10px;border-radius:999px}
.mode-toggle{display:flex;gap:8px;margin-top:12px}
.mode-toggle button{flex:1;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.14);color:rgba(255,255,255,.75);font-family:inherit;font-size:12px;font-weight:500;padding:8px 0;border-radius:999px;cursor:pointer;transition:all .2s}
.mode-toggle button.on{background:rgba(245,197,66,.16);border-color:#F5C542;color:#F5C542}
.walk-tag{background:rgba(255,255,255,.1)!important}
.walk-tag.drive{border-color:#E0603F;color:#F2A08A}
.sb-stops{flex:1;overflow-y:auto;padding:10px 14px 12px;scrollbar-width:thin;scrollbar-color:rgba(255,255,255,.25) transparent}
.sb-stops::-webkit-scrollbar{width:6px}
.sb-stops::-webkit-scrollbar-thumb{background:rgba(255,255,255,.18);border-radius:6px}
.stop-card{position:relative;display:flex;gap:12px;padding:14px 10px;border-radius:16px;transition:background .2s;cursor:default;opacity:0;transform:translateY(14px);animation:stopIn .5s cubic-bezier(.22,.8,.3,1) forwards}
.stop-card:hover{background:rgba(255,255,255,.06)}
.stop-card.highlight{background:rgba(245,197,66,.12)}
@keyframes stopIn{to{opacity:1;transform:translateY(0)}}
.stop-no{flex:0 0 30px;height:30px;border-radius:999px;display:grid;place-items:center;font-weight:700;font-size:14px;color:#0C0C0C;background:var(--c,#F5C542)}
.stop-thumb{flex:0 0 62px;height:62px;border-radius:14px;display:grid;place-items:center;font-size:28px;background:linear-gradient(140deg,var(--g1,#333),var(--g2,#111));border:1px solid rgba(255,255,255,.12)}
.stop-body{flex:1;min-width:0}
.stop-dish{font-weight:600;font-size:14.5px;color:#fff;line-height:1.25}
.stop-venue{font-size:12.5px;color:rgba(255,255,255,.62);margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.stop-why{font-size:12px;color:rgba(255,255,255,.55);font-weight:300;margin-top:5px;line-height:1.45}
.stop-meta{display:flex;gap:8px;flex-wrap:wrap;margin-top:7px;font-size:11px;color:rgba(255,255,255,.75)}
.stop-meta span{background:rgba(255,255,255,.08);padding:3px 8px;border-radius:999px}
.stop-walk{display:flex;align-items:center;gap:8px;padding:2px 10px 10px 52px;font-size:11.5px;color:rgba(255,255,255,.45)}
.stop-walk .line{flex:1;border-top:1px dashed rgba(255,255,255,.18)}
.stop-actions{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.stop-actions button{background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.12);color:rgba(255,255,255,.85);font-family:inherit;font-size:11px;font-weight:500;padding:4px 10px;border-radius:999px;cursor:pointer}
.stop-actions button:hover{background:rgba(255,255,255,.15)}
.sb-foot{display:flex;gap:10px;padding:14px 18px;border-top:1px solid rgba(255,255,255,.08)}
.sb-nav{display:block;width:calc(100% - 36px);margin:12px 18px 0;background:#1A73E8;border:0;color:#fff;font-family:inherit;font-size:14px;font-weight:600;padding:12px 0;border-radius:999px;cursor:pointer;text-align:center;transition:filter .2s}
.sb-nav:hover{filter:brightness(1.12)}
body.no-mb .mode-toggle{display:none}
.sb-btn{flex:1;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);color:#fff;font-family:inherit;font-size:13px;font-weight:500;padding:11px 0;border-radius:999px;cursor:pointer;transition:background .2s}
.sb-btn:hover{background:rgba(255,255,255,.16)}
.sb-btn.primary{background:linear-gradient(123deg,#B600A8,#7621B0 55%,#BE4C00);border-color:transparent}
.sb-btn.primary:hover{filter:brightness(1.12)}
.skel{height:88px;border-radius:16px;background:linear-gradient(100deg,rgba(255,255,255,.05) 40%,rgba(255,255,255,.12) 50%,rgba(255,255,255,.05) 60%);background-size:200% 100%;animation:shimmer 1.1s infinite linear;margin:10px}
@keyframes shimmer{to{background-position:-200% 0}}

/* ===== markers ===== */
.mk{width:34px;height:34px;border-radius:999px 999px 999px 4px;display:grid;place-items:center;font-weight:700;font-size:15px;color:#0C0C0C;background:var(--c,#F5C542);box-shadow:0 4px 14px rgba(0,0,0,.5);border:2px solid #fff;transform:rotate(-0.001deg)}
.mk.hi{transform:scale(1.25);box-shadow:0 0 0 6px rgba(245,197,66,.35)}
.user-mk{width:18px;height:18px;border-radius:999px;background:#4A90E2;border:3px solid #fff;box-shadow:0 0 0 0 rgba(74,144,226,.6);animation:pulse 1.8s infinite}
@keyframes pulse{0%{box-shadow:0 0 0 0 rgba(74,144,226,.55)}70%{box-shadow:0 0 0 16px rgba(74,144,226,0)}100%{box-shadow:0 0 0 0 rgba(74,144,226,0)}}
.leaflet-container{font-family:inherit;background:#0C0C0C}
.leaflet-popup-content-wrapper{background:#141418;color:#fff;border-radius:14px}
.leaflet-popup-tip{background:#141418}
.leaflet-popup-content button.gnav{margin-top:8px;background:linear-gradient(123deg,#B600A8,#7621B0 55%,#BE4C00);border:0;color:#fff;font-family:inherit;font-size:12px;font-weight:600;padding:7px 14px;border-radius:999px;cursor:pointer}

/* ===== toast ===== */
.toast{position:fixed;left:50%;bottom:110px;transform:translateX(-50%) translateY(16px);background:#141418;border:1px solid rgba(255,255,255,.15);color:#fff;font-size:13px;font-weight:500;padding:10px 18px;border-radius:999px;opacity:0;pointer-events:none;transition:all .3s;z-index:1100;box-shadow:0 8px 26px rgba(0,0,0,.5)}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}

/* hide shop CTA in tour page (prompt bar replaces it) */
.ui .shop{display:none!important}
body.map-mode .prompt-wrap{bottom:calc(var(--n)*30)}

/* ===== mobile: sidebar becomes bottom sheet ===== */
@media (max-width:820px){
.sidebar{top:auto;left:0;right:0;bottom:0;width:auto;height:auto;max-height:72vh;border-radius:22px 22px 0 0;transform:translateY(calc(100% - 88px));transition:transform .45s cubic-bezier(.22,.8,.3,1);padding-bottom:0}
body.map-mode .sidebar{transform:translateY(calc(100% - 88px))}
body.map-mode .sidebar.open{transform:translateY(0)}
.sb-handle{display:grid;place-items:center;padding:10px 0 4px;cursor:pointer}
.sb-handle span{width:44px;height:4px;border-radius:4px;background:rgba(255,255,255,.3)}
.sb-head{padding:10px 18px 12px}
.sb-title{font-size:20px}
body.map-mode .prompt-wrap{bottom:0;left:0;right:0;transform:none;width:auto;padding:0 12px 14px}
.stop-thumb{flex-basis:52px;height:52px}
}

/* Account, saved chats and agent responses */
[hidden]{display:none!important}
button:focus-visible,input:focus-visible,a:focus-visible{outline:2px solid #FFDB8A;outline-offset:3px}
.tour-account{position:fixed;z-index:40;top:18px;right:18px;display:flex;gap:8px;align-items:center}
.tour-account button{
  min-height:42px;padding:8px 15px;border-radius:999px;border:1px solid #79576d;
  background:#31202e;color:#fff5ea;font:inherit;font-size:13px;font-weight:650;white-space:nowrap;
  box-shadow:0 4px 14px #21182035;cursor:pointer;transition:background .2s,border-color .2s
}
.tour-account button:hover:not(:disabled){background:#4a2c45;border-color:#e4abce}
.tour-account #signIn,.tour-account #btnLibrary{background:#ffe3a2;color:#302016;border-color:#e6b85d;font-weight:750}
.tour-account #signIn:hover:not(:disabled),.tour-account #btnLibrary:hover:not(:disabled),
.tour-account #btnLibrary[aria-expanded="true"]{background:#ffd47b;border-color:#a7772b}
.tour-account button:disabled{opacity:.55;cursor:default}
.tour-library button,.trip-options button{
  background:#211820;color:#fff;border:1px solid #ffffff40;border-radius:12px;
  padding:8px 12px;font:inherit;font-size:13px;cursor:pointer
}
.tour-library button:hover,.trip-options button:hover{background:#4a2c45}
body.map-mode .tour-account{right:436px}
.tour-library{
  position:fixed;z-index:41;right:18px;top:64px;width:min(345px,calc(100vw - 36px));max-height:65vh;
  overflow:auto;scrollbar-width:thin;scrollbar-color:rgba(245,197,66,.72) rgba(255,255,255,.06);
  background:#1b151d;color:#fff;border:1px solid #ffffff35;border-radius:18px;padding:16px;
  box-shadow:0 14px 42px #0009
}
.tour-library::-webkit-scrollbar{width:6px;height:6px}
.tour-library::-webkit-scrollbar-track{background:rgba(255,255,255,.04);border-radius:999px}
.tour-library::-webkit-scrollbar-thumb{background:linear-gradient(180deg,#f5c542,#e969aa);border:1px solid rgba(255,255,255,.18);border-radius:999px}
.tour-library::-webkit-scrollbar-thumb:hover{background:linear-gradient(180deg,#ffdc72,#f28ac0)}
.tour-library::-webkit-scrollbar-corner{background:transparent}
.tour-library h2,.trip-options h3{margin:0 0 10px;font-size:16px;line-height:1.3}
.tour-library ul,.trip-options ul,.trip-history ol{padding:0;margin:0;list-style:none}
.tour-library #btnNew{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;min-height:42px;margin:4px 0 0;padding:10px 14px;background:linear-gradient(123deg,#74125f,#482064 55%,#71320e);border:1px solid rgba(255,255,255,.2);color:#fff;text-shadow:0 1px 3px rgba(0,0,0,.75);font-weight:700;box-shadow:0 8px 20px rgba(72,32,100,.32)}
.tour-library #btnNew::before{content:"+";display:grid;place-items:center;width:20px;height:20px;border-radius:50%;background:rgba(255,255,255,.2);font-size:17px;line-height:1}
.tour-library #btnNew:hover{filter:brightness(1.12)}
.tour-library #savedChats{margin:14px 0 0;padding:12px 0 0;border-top:1px solid rgba(255,255,255,.12)}
.tour-library #savedChats:empty{display:none}
.tour-library li + li{margin-top:7px}
.tour-library li button{width:100%;text-align:left;overflow-wrap:anywhere}
.tour-library li button[aria-current="true"]{background:#4a2c45}
.tour-library button span{display:block;font-size:11px;opacity:.76;margin-top:4px}
.tour-status{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.map-empty{position:absolute;top:18%;left:clamp(16px,10vw,13vw);max-width:220px;padding:12px;border-radius:14px;color:#fff;background:#211820}
.trip-options{padding:12px 0;color:#f8eaf2;font-size:13px;overflow-wrap:anywhere}
.trip-options section{padding:9px 0;border-top:1px solid #ffffff26}
.trip-options p{margin:4px 0 8px;line-height:1.45}
.trip-options button{margin:4px 0}
.trip-history{height:min(240px,32vh);max-height:240px;overflow-y:auto;overscroll-behavior:contain;pointer-events:none;scrollbar-width:none;-webkit-mask-image:linear-gradient(to bottom,transparent 0%,black 35%,black 100%);mask-image:linear-gradient(to bottom,transparent 0%,black 35%,black 100%)}
body:not(.map-mode) .trip-history{display:none}
.trip-history::-webkit-scrollbar{display:none}
.trip-history ol{display:flex;flex-direction:column;justify-content:flex-end;gap:7px;min-height:100%;overflow-wrap:anywhere}
.trip-history li{align-self:flex-start;max-width:94%;padding:8px 10px;border-radius:12px;background:rgba(15,23,42,.72);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);border:1px solid rgba(255,255,255,.1);pointer-events:auto;animation:chatMessageIn .24s ease-out both}
.trip-history li.is-user{align-self:flex-end}
.trip-history li strong{display:block;margin-bottom:2px;color:#ffd08a;font-size:11px;font-weight:700}
.trip-history li.is-user strong{color:#e2e8f0}
.trip-history li p{margin:0;color:#fff;font-size:13px;line-height:1.4;white-space:pre-wrap;overflow-wrap:anywhere}
@keyframes chatMessageIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
.stop-body{overflow-wrap:anywhere}
.stop-actions a{color:#ffe0f1;text-decoration:none;font-size:11px}
.sb-handle{width:100%;background:transparent;border:0}
.sb-nav{text-align:center;text-decoration:none}
.nearby-dialog{width:min(640px,calc(100vw - 24px));max-height:85dvh;overflow:auto;background:#211820;color:#fff5ea;border:1px solid #79576d;border-radius:22px;padding:clamp(14px,4vw,24px);box-shadow:0 24px 80px #0008}
.nearby-dialog::backdrop{background:#171019b8}
.nearby-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:16px}
.nearby-head h2{font-size:22px;line-height:1.2;margin:0}
.nearby-close{width:40px;height:40px;background:#3a2838;color:inherit;border:1px solid #79576d;border-radius:50%;font-size:18px;cursor:pointer}
.nearby-form{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:end}
.nearby-form label{display:grid;gap:5px;font-size:13px}
.nearby-keyword{grid-column:1/-1}
.nearby-scope{grid-column:1/-1;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding:0;margin:0;border:0;min-width:0}
.nearby-scope label{min-width:0}
.nearby-note{grid-column:1/-1;margin:0;color:#dccbd8;font-size:12px}
.nearby-form input,.nearby-form select{width:100%;min-width:0;min-height:42px;padding:8px 10px;border:1px solid #79576d;border-radius:10px;background:#31202e;color:inherit;font:inherit;font-size:16px;color-scheme:dark}
.nearby-form input::placeholder{color:#dccbd8}
.nearby-actions{grid-column:1/-1;display:flex;gap:8px;justify-content:space-between;flex-wrap:wrap}
.nearby-submit,.nearby-directions{background:#ffe3a2;border-color:#e6b85d;color:#302016;font-weight:750}
.nearby-submit:hover,.nearby-directions:hover{background:#ffd47b;border-color:#a7772b}
.nearby-dialog button:disabled{opacity:.55;cursor:default}
.nearby-status{margin:14px 0 8px;color:#dccbd8;font-size:13px}
.nearby-status[data-error="true"]{color:#ffb4bb}
.nearby-results{display:grid;gap:8px}
.nearby-card{background:#31202e;border:1px solid #79576d;border-radius:13px}
.nearby-card summary{padding:12px;cursor:pointer}
.nearby-card summary:focus-visible{outline:2px solid #ffdb8a;outline-offset:2px;border-radius:12px}
.nearby-card summary strong{overflow-wrap:anywhere}
.nearby-distance{float:right;margin-left:10px;color:#ffe3a2;font-size:13px}
.nearby-details{padding:0 12px 12px;overflow-wrap:anywhere}
.nearby-details p{margin:4px 0 8px;color:#f2e1ed;font-size:13px}
.nearby-directions{display:inline-flex;align-items:center;margin-top:4px;text-decoration:none}
@media (max-width:820px){
  .tour-account,body.map-mode .tour-account{right:12px;top:12px;gap:5px}
  .tour-account button{padding-inline:10px;font-size:12px}
  .chip{min-height:36px;padding-inline:12px;font-size:12px}
  .sidebar{bottom:82px;max-height:calc(100dvh - 145px)}
  .map-empty{top:22%;left:16px}
  .trip-history{height:min(210px,28vh);max-height:210px}
}
@media (max-width:440px){
  body.mobile .header{left:12px;right:12px}
  body.mobile .logo{font-size:clamp(20px,6vw,27px)}
}
@media (max-width:360px){
  body.mobile .logo{font-size:19px}
  .tour-account button{padding-inline:8px}
}
@media (forced-colors:active){
  .prompt-bar:focus-within{outline:2px solid Highlight;outline-offset:2px}
}
"""
s = s.replace("</style>", EXTRA_CSS + "\n</style>", 1)

# ---------- guard autoplay while in map mode ----------
s = s.replace(
    "if(document.visibilityState==='visible' && performance.now()-lastInteraction>6000 && !busy) next();",
    "if(document.visibilityState==='visible' && !document.body.classList.contains('map-mode') && !document.querySelector('dialog[open]') && performance.now()-lastInteraction>6000 && !busy) next();")
s = s.replace("window.addEventListener('keydown',e=>{\n  if(e.key==='ArrowRight')",
              "window.addEventListener('keydown',e=>{\n  if(e.target.closest?.('input, select, dialog')) return;\n  if(e.key==='ArrowRight')", 1)
# expose an idle-reset the tour script can call (lastInteraction lives in this closure)
s = s.replace(
    "function next(){ goTo((current+1)%4,1); lastInteraction=performance.now(); }",
    "function next(){ goTo((current+1)%4,1); lastInteraction=performance.now(); }\n"
    "    window.__resetIdle=function(){ lastInteraction=performance.now(); };")
# swipe must only count when the press began on the stage (not clicks in UI/map)
OLD_SWIPE = """let downX=0,downY=0;
stage.addEventListener('pointerdown',e=>{ downX=e.clientX; downY=e.clientY; });
window.addEventListener('pointerup',e=>{
  const dx=e.clientX-downX, dy=e.clientY-downY;
  if(Math.abs(dx)>45 && Math.abs(dx)>Math.abs(dy)){
    if(dx<0) next(); else prev();
  }
});"""
NEW_SWIPE = """let downX=0,downY=0,swipeActive=false;
stage.addEventListener('pointerdown',e=>{ downX=e.clientX; downY=e.clientY; swipeActive=true; });
window.addEventListener('pointerup',e=>{
  if(!swipeActive) return;
  swipeActive=false;
  const dx=e.clientX-downX, dy=e.clientY-downY;
  if(Math.abs(dx)>45 && Math.abs(dx)>Math.abs(dy)){
    if(dx<0) next(); else prev();
  }
});"""
assert OLD_SWIPE in s, "swipe anchor not found"
s = s.replace(OLD_SWIPE, NEW_SWIPE, 1)

# ---------- HTML: account, prompt and itinerary ----------
s = s.replace('<div class="accounts" id="accounts"><a href="#">Lộ trình</a><span class="sep">|</span><a href="#">Giá tour</a></div>',
              '<div class="accounts" id="accounts"></div>', 1)
s = s.replace('Tour trong ngày · 4 chặng · 6 giờ · Hà Nội', 'Lịch ăn uống trong ngày · Hà Nội', 1)
s = s.replace('title="Tour ẩm thực Hà Nội — 4 chặng, một ngày"', 'title="Lên lịch ăn uống một ngày ở Hà Nội"', 1)
APP_HTML = """
<nav class="tour-account" aria-label="Tài khoản và lịch đã lưu">
  <button type="button" id="signIn" disabled>Đăng nhập Google</button>
  <button type="button" id="btnLibrary" aria-expanded="false" aria-controls="libraryPanel" hidden>Lịch của tôi</button>
  <button type="button" id="signOut" hidden>Đăng xuất</button>
</nav>
<aside class="tour-library" id="libraryPanel" aria-label="Lịch của tôi" hidden>
  <h2>Lịch của tôi</h2>
  <button type="button" id="btnNew">Lịch mới</button>
  <ul id="savedChats"></ul>
  <p id="emptyChats" hidden>Bạn chưa có lịch đã lưu.</p>
  <button type="button" id="btnMore" hidden>Xem thêm</button>
</aside>

<div class="prompt-wrap" id="promptWrap">
  <div class="prompt-tools">
    <div class="chips" id="chips">
      <button type="button" class="chip" data-q="Lập lịch ăn ở Hà Nội ngày 28/11/2026, ngân sách 200k, đi bộ.">Lịch 3 bữa · 200k</button>
      <button type="button" class="chip" data-q="Lập lịch ăn ở Hà Nội ngày 28/11/2026, ngân sách 300k và có bữa nhẹ.">Thêm bữa nhẹ · 300k</button>
    </div>
    <button type="button" class="chip nearby-trigger" id="openNearby" aria-haspopup="dialog" aria-controls="nearby">Tìm quán gần đây</button>
  </div>
  <p id="tourStatus" class="tour-status" role="status" aria-live="polite" hidden></p>
  <div id="tripHistory" class="trip-history" role="log" aria-label="Tin nhắn gần đây" aria-live="polite" hidden>
    <ol id="turnHistory"></ol>
  </div>
  <p id="tourLoading" class="tour-loading" role="status" hidden>Đang xử lý yêu cầu…</p>
  <form class="prompt-bar" id="promptForm">
    <span class="prompt-icon" aria-hidden="true">🍜</span>
    <input id="promptInput" type="text" aria-label="Yêu cầu lịch ăn uống"
           placeholder="Nhập ngày đi, ngân sách và món bạn thích" maxlength="4000" autocomplete="off" required>
    <button type="submit" class="prompt-go" id="promptGo" aria-label="Gửi yêu cầu">➜</button>
  </form>
</div>

<dialog class="nearby-dialog" id="nearby" aria-labelledby="nearbyTitle">
  <div class="nearby-head">
    <h2 id="nearbyTitle">Tìm quán ở Hà Nội</h2>
    <button type="button" class="nearby-close" id="closeNearby" aria-label="Đóng tìm quán" autofocus>×</button>
  </div>
  <form class="nearby-form" id="nearbyForm">
    <label class="nearby-keyword">Tên quán hoặc món
      <input type="search" id="nearbyKeyword" maxlength="100" placeholder="Ví dụ: phở, cơm tấm">
    </label>
    <label class="nearby-keyword">Cách tìm
      <select id="nearbyMode">
        <option value="area">Theo quận hoặc phường</option>
        <option value="radius">Quanh một điểm</option>
      </select>
    </label>
    <fieldset class="nearby-scope" id="nearbyAreaFields" aria-label="Khu vực tìm">
      <label>Quận, huyện theo địa chỉ cũ
        <select id="nearbyDistrict"><option value="">Tất cả quận, huyện</option></select>
      </label>
      <label>Phường
        <select id="nearbyWard"><option value="">Tất cả phường</option></select>
      </label>
      <p class="nearby-note">Có thể chọn riêng quận, huyện hoặc phường.</p>
    </fieldset>
    <fieldset class="nearby-scope" id="nearbyRadiusFields" aria-label="Tìm trong bán kính" hidden disabled>
    <label>Tìm quanh
      <input type="text" id="nearbyOrigin" value="Hồ Hoàn Kiếm" list="nearbyPlaces" maxlength="160" required>
    </label>
    <datalist id="nearbyPlaces">
      <option value="Hồ Hoàn Kiếm"></option>
      <option value="Nhà hát Lớn"></option>
      <option value="Phường Tây Hồ"></option>
    </datalist>
    <label>Bán kính
      <select id="nearbyRadius">
        <option value="500">500 m</option>
        <option value="1000">1 km</option>
        <option value="2000" selected>2 km</option>
        <option value="3000">3 km</option>
        <option value="5000">5 km</option>
        <option value="10000">10 km</option>
      </select>
    </label>
    </fieldset>
    <div class="nearby-actions">
      <button type="button" class="chip" id="nearbyLocation" hidden>Dùng vị trí của tôi</button>
      <button type="submit" class="chip nearby-submit" id="nearbySearch">Tìm quán</button>
    </div>
  </form>
  <p class="nearby-status" id="nearbyStatus" role="status" aria-live="polite"></p>
  <div class="nearby-results" id="nearbyResults"></div>
</dialog>

<div class="tour-app" id="tourApp" aria-hidden="true">
  <div id="map" aria-label="Bản đồ các điểm ăn"></div>
  <p class="map-empty" id="mapEmpty" hidden></p>
  <button type="button" class="map-back" id="mapBack" aria-label="Quay lại trang chính">✕</button>
  <aside class="sidebar" id="sidebar">
    <button type="button" class="sb-handle" id="sbHandle" aria-label="Thu gọn hoặc mở lộ trình"><span></span></button>
    <div class="sb-head">
      <h2 class="sb-title" id="sbTitle">Lịch ăn uống</h2>
      <p class="sb-summary" id="sbSummary"></p>
      <div class="sb-stats" id="sbStats"></div>
      <div class="mode-toggle" id="modeToggle" aria-label="Phương tiện chỉ đường" hidden>
        <button type="button" class="on" data-m="walk" aria-pressed="true">Đi bộ</button>
        <button type="button" data-m="drive" aria-pressed="false">Đi xe</button>
      </div>
    </div>
    <div class="sb-stops">
      <div id="sbStops"></div>
      <div id="tripOptions" class="trip-options" hidden></div>
    </div>
    <a class="sb-nav" id="btnGMap" target="_blank" rel="noopener noreferrer" hidden>Mở trên Google Maps</a>
    <div class="sb-foot" id="tripFooter">
      <button type="button" class="sb-btn" id="btnEdit">Sửa lịch</button>
      <button type="button" class="sb-btn primary" id="btnShare">Sao chép link lịch</button>
    </div>
  </aside>
</div>
"""
APP_ANCHOR = "<script>\n(function(){"
assert APP_ANCHOR in s, "app script anchor not found"
s = s.replace(APP_ANCHOR, APP_HTML + "\n" + APP_ANCHOR, 1)
dest.write_text(s, encoding="utf-8")
print("wrote tour.html", len(s), "characters")
