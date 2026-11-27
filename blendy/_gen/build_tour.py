# -*- coding: utf-8 -*-
"""Build tour.html from food.html: adds prompt bar, Leaflet map, itinerary sidebar."""
import shutil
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
    "<title>Hà Nội Ăn Gì? — Lên lộ trình food tour bằng một câu</title>")
s = s.replace(
    "</head>",
    '<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>\n'
    '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"><' + "/script>\n"
    '<link rel="stylesheet" href="https://api.mapbox.com/mapbox-gl-js/v3.17.0/mapbox-gl.css"/>\n'
    '<script src="https://api.mapbox.com/mapbox-gl-js/v3.17.0/mapbox-gl.js"><' + "/script>\n</head>", 1)

# ---------- CSS ----------
EXTRA_CSS = r"""
/* ===== prompt bar ===== */
.prompt-wrap{position:fixed;left:50%;transform:translateX(-50%);bottom:calc(var(--n)*30);z-index:30;width:min(720px,92vw);display:flex;flex-direction:column;align-items:center;gap:10px}
.chips{display:flex;gap:8px;flex-wrap:wrap;justify-content:center;transition:opacity .3s}
.chip{background:rgba(12,12,12,.55);border:1px solid rgba(255,255,255,.22);color:#fff;font-family:inherit;font-size:13px;font-weight:500;padding:7px 14px;border-radius:999px;cursor:pointer;text-shadow:0 1px 6px rgba(90,70,40,.18);transition:background .2s,border-color .2s}
.chip:hover{background:rgba(255,255,255,.14);border-color:rgba(255,255,255,.45)}
.prompt-bar{display:flex;align-items:center;gap:10px;width:100%;background:rgba(12,12,12,.78);border:1px solid rgba(255,255,255,.2);border-radius:999px;padding:8px 8px 8px 18px;backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px);box-shadow:0 10px 34px rgba(0,0,0,.45)}
.prompt-bar:focus-within{border-color:rgba(255,255,255,.45)}
.prompt-icon{font-size:20px;line-height:1}
.prompt-bar input{flex:1;min-width:0;background:none;border:0;outline:0;color:#fff;font-family:inherit;font-size:15px;font-weight:400}
.prompt-bar input::placeholder{color:rgba(255,255,255,.55)}
.prompt-go{flex:0 0 auto;width:40px;height:40px;border-radius:999px;border:0;background:linear-gradient(123deg,#B600A8,#7621B0 55%,#BE4C00);color:#fff;font-size:17px;cursor:pointer;display:grid;place-items:center;transition:transform .2s}
.prompt-go:hover{transform:scale(1.06)}
.prompt-go[disabled]{opacity:.55;cursor:default;transform:none}
body.map-mode .chips{opacity:0;pointer-events:none;height:0;overflow:hidden}
body.map-mode .prompt-wrap{left:24px;transform:none;bottom:24px;width:min(600px,calc(100vw - 480px))}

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
.sb-title{font-family:'Baloo 2',Poppins,sans-serif;font-weight:800;font-size:26px;line-height:1.15;color:#fff;letter-spacing:-.01em}
.sb-summary{margin-top:8px;font-size:13.5px;line-height:1.55;color:rgba(255,255,255,.78);font-weight:300}
.sb-stats{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
.sb-stat{font-size:11.5px;font-weight:500;color:#fff;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.1);padding:5px 10px;border-radius:999px}
.mode-toggle{display:flex;gap:8px;margin-top:12px}
.mode-toggle button{flex:1;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.14);color:rgba(255,255,255,.75);font-family:inherit;font-size:12px;font-weight:500;padding:8px 0;border-radius:999px;cursor:pointer;transition:all .2s}
.mode-toggle button.on{background:rgba(245,197,66,.16);border-color:#F5C542;color:#F5C542}
.sb-locate{display:block;width:100%;margin-top:10px;background:none;border:0;color:rgba(255,255,255,.85);font-family:inherit;font-size:12.5px;font-weight:500;text-align:center;cursor:pointer;padding:2px 0}
.sb-locate:hover{color:#fff;text-decoration:underline}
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
.stop-actions{display:flex;gap:6px;margin-top:8px}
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
.chips{display:none}
.stop-thumb{flex-basis:52px;height:52px}
}
"""
s = s.replace("</style>", EXTRA_CSS + "\n</style>", 1)

# ---------- guard autoplay while in map mode ----------
s = s.replace(
    "if(document.visibilityState==='visible' && performance.now()-lastInteraction>6000 && !busy) next();",
    "if(document.visibilityState==='visible' && !document.body.classList.contains('map-mode') && performance.now()-lastInteraction>6000 && !busy) next();")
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

# ---------- HTML: prompt bar + tour app ----------
APP_HTML = r"""
<div class="prompt-wrap" id="promptWrap">
  <div class="chips" id="chips">
    <button type="button" class="chip" data-q="Phố cổ buổi tối, 4 món dưới 300k">Phố cổ · tối · 300k</button>
    <button type="button" class="chip" data-q="Ăn sáng quanh Hà Đông lúc 7h">Sáng · Hà Đông · 7h</button>
    <button type="button" class="chip" data-q="Tây Hồ chiều, ăn vặt 3 điểm">Tây Hồ · chiều · ăn vặt</button>
    <button type="button" class="chip" data-q="Trưa quanh Hai Bà Trưng, bún chả, 200k">Trưa · bún chả · 200k</button>
  </div>
  <form class="prompt-bar" id="promptForm">
    <span class="prompt-icon">🍜</span>
    <input id="promptInput" type="text" placeholder="Lên lộ trình ăn uống cho tôi — ví dụ: Phố cổ tối nay, 4 món dưới 300k" autocomplete="off">
    <button type="submit" class="prompt-go" id="promptGo" aria-label="Tạo lộ trình">➜</button>
  </form>
</div>

<div class="tour-app" id="tourApp" aria-hidden="true">
  <div id="map"></div>
  <button class="map-back" id="mapBack" title="Quay lại trang chính">✕</button>
  <aside class="sidebar" id="sidebar">
    <div class="sb-handle" id="sbHandle"><span></span></div>
    <div class="sb-head">
      <div class="sb-kicker">Lộ trình gợi ý</div>
      <h2 class="sb-title" id="sbTitle">—</h2>
      <p class="sb-summary" id="sbSummary"></p>
      <div class="sb-stats" id="sbStats"></div>
      <div class="mode-toggle" id="modeToggle">
        <button class="on" data-m="walk">🚶 Đi bộ</button>
        <button data-m="drive">🛵 Xe · giao thông</button>
      </div>
      <button class="sb-locate" id="btnLocate">📍 Dùng vị trí của tôi</button>
    </div>
    <div class="sb-stops" id="sbStops"></div>
    <button class="sb-nav" id="btnGMap">🧭 Mở lộ trình trên Google Maps</button>
    <div class="sb-foot">
      <button class="sb-btn" id="btnRegen">↻ Lên lại lộ trình</button>
      <button class="sb-btn primary" id="btnShare">🔗 Chia sẻ</button>
    </div>
  </aside>
  <div class="toast" id="toast"></div>
</div>
"""
APP_ANCHOR = "<script>\n(function(){"
assert APP_ANCHOR in s, "app script anchor not found"
s = s.replace(APP_ANCHOR, '<script src="mapbox-token.js"></script>\n' + APP_HTML + "\n" + APP_ANCHOR, 1)

# ---------- app JS ----------
APP_JS = r"""
/* ================= food tour app ================= */
const SPOTS = [
 {id:'pho-thin', venue:'Phở Thìn Lò Đúc', dish:'Phở bò tái lăn', emoji:'🍜', slot:'breakfast', area:'hbtrung', coords:[21.0147,105.8524], price:65, rating:4.4, hours:'06:00–21:00', why:'Nước dùng hầm xương trong, thịt bò lăn thơm — xếp hàng sớm vẫn đáng chờ.'},
 {id:'bun-cha-huong-lien', venue:'Bún chả Hương Liên', dish:'Bún chả Hà Nội', emoji:'🍢', slot:'lunch', area:'hbtrung', coords:[21.0120,105.8510], price:60, rating:4.3, hours:'09:30–21:00', why:'Cửa hàng "Obama" — chả nướng than hoa, nước chấm chuẩn vị Hà Nội.'},
 {id:'banh-cuon-ba-hoanh', venue:'Bánh cuốn Bà Hoành', dish:'Bánh cuốn nhân thịt', emoji:'🥟', slot:'breakfast', area:'hbtrung', coords:[21.0140,105.8480], price:45, rating:4.2, hours:'06:00–20:00', why:'Bánh cuốn mỏng, trứng ướp hương mộc nhĩ — ăn nóng tại chỗ.'},
 {id:'cha-ca-thang-long', venue:'Chả cá Thăng Long', dish:'Chả cá Lã Vọng', emoji:'🐟', slot:'lunch', area:'phoco', coords:[21.0353,105.8462], price:120, rating:4.2, hours:'07:00–21:00', why:'Chả cá nghệ rán lẫn thì là — hơn trăm năm nghề ở phố Đường Thành.'},
 {id:'xoi-yen', venue:'Xôi Yến', dish:'Xôi xéo pate', emoji:'🍚', slot:'breakfast', area:'phoco', coords:[21.0340,105.8520], price:40, rating:4.3, hours:'06:00–14:00', why:'Xôi dẻo, hành phi giòn rụm — bữa sáng bình dân nhất Phố cổ.'},
 {id:'cafe-giang', venue:'Café Giang', dish:'Cà phê trứng', emoji:'☕', slot:'snack', area:'phoco', coords:[21.0345,105.8470], price:35, rating:4.5, hours:'08:00–22:00', why:'Kem trứng ngọt béo, sinh ra ở Hà Nội từ năm 1946.'},
 {id:'banh-tom-ho-tay', venue:'Bánh tôm Hồ Tây', dish:'Bánh tôm ép', emoji:'🍤', slot:'snack', area:'tayho', coords:[21.0520,105.8420], price:60, rating:4.1, hours:'09:00–21:00', why:'Bánh tôm giòn rụm ăn kèm rau sống, ngắm Hồ Tây chiều muộn.'},
 {id:'pho-cuon-ngx', venue:'Phở cuốn Ngũ Xã', dish:'Phở cuốn bò', emoji:'🌯', slot:'dinner', area:'tayho', coords:[21.0590,105.8370], price:55, rating:4.2, hours:'08:00–21:30', why:'Trúc Bạch "phố phở cuốn" — cuộn nóng chấm nước mắm pha vừa miệng.'},
 {id:'bun-dau-phu-trong', venue:'Bún đậu Phú Trọng', dish:'Bún đậu mắm tôm', emoji:'🫘', slot:'lunch', area:'dongda', coords:[21.0230,105.8280], price:70, rating:4.2, hours:'10:00–21:00', why:'Bún đậu "trùm" Nguyên Hồng — đậu rán giòn, mắm tôm chuẩn.'},
 {id:'che-ba-trieu', venue:'Chè thập cẩm Bà Triệu', dish:'Chè thập cẩm', emoji:'🍧', slot:'snack', area:'dongda', coords:[21.0200,105.8430], price:30, rating:4.1, hours:'10:00–22:00', why:'Đủ vị chè Bắc — hạt sen, trôi nước, thạch — tráng miệng buổi chiều.'},
 {id:'banh-da-cau-am', venue:'Bánh đa Cầu Am', dish:'Bánh đa cá', emoji:'🥠', slot:'snack', area:'hadong', coords:[20.9780,105.7820], price:30, rating:4.0, hours:'07:00–19:00', why:'Bánh đa cá nóng hổi — đặc sản xứ Hà Đông ít nơi nào có.'},
 {id:'bun-rieu-dong-da', venue:'Bún riêu Ông Vơ', dish:'Bún riêu cua', emoji:'🍲', slot:'dinner', area:'dongda', coords:[21.0260,105.8330], price:55, rating:4.2, hours:'09:00–22:00', why:'Riêu cua gạch đậm đà, ăn kèm bún tươi rau sống cả buổi tối.'},
 {id:'pho-gia-truyen-bat-dan', venue:'Phở gia truyền Bát Đàn', dish:'Phở bò nước trong', emoji:'🍜', slot:'breakfast', area:'phoco', coords:[21.0310,105.8500], price:55, rating:4.3, hours:'06:00–10:30', why:'Hàng xếp từ 6 giờ sáng — nước trong như lọc, bò đảo đều.'},
 {id:'banh-xeo-ba-hoa', venue:'Bánh xèo Bà Hoa', dish:'Bánh xèo tôm thịt', emoji:'🥞', slot:'snack', area:'hbtrung', coords:[21.0085,105.8500], price:45, rating:4.1, hours:'09:30–21:00', why:'Vỏ vàng giòn, tôm tươi ngọt — cuốn cùng rau sống chấm nước tương.'},
 {id:'banh-goi-ly-quoc-su', venue:'Quán Gối', dish:'Bánh gối rán nóng', emoji:'🥟', slot:'snack', area:'phoco', coords:[21.0315,105.8495], price:35, rating:4.2, hours:'08:00–22:00', why:'Bánh gối vỏ giòn nhân thịt miến — món ăn vặt kinh điển Lý Quốc Sư.'},
 {id:'bun-cha-dac-kin', venue:'Bún chả Đắc Kim', dish:'Bún chả Hàng Giây', emoji:'🍢', slot:'lunch', area:'phoco', coords:[21.0352,105.8493], price:70, rating:4.1, hours:'10:30–21:00', why:'Chả to nướng than, bún chấm riêng — tip của dân Hà Nội từ đời này sang đời khác.'},
 {id:'bun-cha-hang-quat', venue:'Bún chả Hàng Quạt', dish:'Bún chả muối ớt', emoji:'🍢', slot:'dinner', area:'phoco', coords:[21.0320,105.8470], price:55, rating:4.0, hours:'17:00–23:00', why:'Bún chả đêm muối ớt — chỉ tối mới có, sit-down giữa phố cổ.'},
 {id:'oc-bun-dau-pho-co', venue:'Bún ốc Hẻm', dish:'Bún ốc cay', emoji:'🐌', slot:'dinner', area:'phoco', coords:[21.0345,105.8510], price:50, rating:4.0, hours:'16:00–23:00', why:'Bún ốc cay nồng — "quán ốc" huyền thoại trong hẻm Phố cổ.'},
];
const AREAS = {
 phoco:{name:'Phố cổ & Hồ Gươm', c:[21.0335,105.8495]},
 tayho:{name:'Tây Hồ & Trúc Bạch', c:[21.0560,105.8390]},
 badinh:{name:'Ba Đình', c:[21.0360,105.8180]},
 dongda:{name:'Đống Đa', c:[21.0245,105.8310]},
 hbtrung:{name:'Hai Bà Trưng', c:[21.0130,105.8515]},
 cuguay:{name:'Cầu Giấy', c:[21.0290,105.7960]},
 hadong:{name:'Hà Đông', c:[20.9735,105.7755]},
};
const AREA_KEYS = {
 'pho co':'phoco','hoan kiem':'phoco','ho guom':'phoco','hang ma':'phoco','dong xuan':'phoco','ma may':'phoco','bat dan':'phoco',
 'tay ho':'tayho','ho tay':'tayho','truc bach':'tayho','ngu xa':'tayho','thanh nien':'tayho',
 'ba dinh':'badinh',
 'dong da':'dongda','nguyen hong':'dongda','phu trong':'dongda','o cho dua':'dongda','ba trieu':'dongda',
 'hai ba trung':'hbtrung','lo duc':'hbtrung','bach khoa':'hbtrung','le van huu':'hbtrung','to hien thanh':'hbtrung',
 'cau giay':'cuguay',
 'ha dong':'hadong','van quan':'hadong','phu la':'hadong','cau am':'hadong',
};
const SLOT_WORDS = {'sang':'sang','trua':'trua','chieu':'chieu','toi':'toi'};
const SLOT_TAGS = {sang:['breakfast'], trua:['lunch','snack'], chieu:['snack','lunch'], toi:['dinner','snack','lunch']};
const SLOT_START = {sang:7*60+30, trua:11*60+30, chieu:15*60+30, toi:18*60};
const SLOT_LABEL = {sang:'buổi sáng', trua:'buổi trưa', chieu:'buổi chiều', toi:'buổi tối'};
const DISH_PREFS = ['pho','bun cha','banh xeo','com tam','bun dau','cha ca','banh cuon','xo','ca phe trung','banh tom','pho cuon','che','oc','lau'];
const STOP_COLORS = ['#F5C542','#F2894B','#E0603F','#9BBE59','#7EC8E3','#D9A7C7'];
/* ===== Mapbox (bật khi có token) =====
   Cách lấy token miễn phí: mapbox.com → Sign up → vào Account → Copy "Default public token" (pk.…)
   rồi dán vào localStorage: localStorage.setItem('mapbox_token','pk.…') và reload.
   Có token: map vector dark + chỉ đường theo phố thật + giờ đi thực + tình trạng giao thông (chặng xe).
   Không token: tự fallback về Leaflet + OSM như cũ (đường thẳng, ước lượng). */
const MAPBOX_TOKEN=(localStorage.getItem('mapbox_token')||window.MAPBOX_TOKEN_LOCAL||'').trim();
let mapBackend=null, mbMap=null, mbPop=null, mbRouteReady=false, mbMarkers=[], geoCtrl=null;
let userCoords=null;
let travelMode='walk', legsBusy=false, legsGeom=[];
const DWELL = 30; // phút dừng mỗi quán
let map=null, layerStops=null, currentItin=null, seed=1, lastPrompt='';

function norm(v){v=(v||'').toLowerCase().replace('đ','d').replace('Đ','D');return ''.concat(...v.normalize('NFD').split('')).replace(/[\u0300-\u036f]/g,'')}

function parsePrompt(text){
 const t=norm(text);
 const p={slot:'toi',count:4,budget:null,hour:null,area:null,pref:null,areaFound:false};
 for(const w in SLOT_WORDS){ if(t.includes(w)) p.slot=SLOT_WORDS[w]; }
 const hm=t.match(/(\d{1,2})\s*(h|gio|gior)/); if(hm){p.hour=parseInt(hm[1]);}
 const budget=t.match(/(\d{2,4})\s*k\b/); if(budget){p.budget=parseInt(budget[1]);}
 const cnt=t.match(/(\d)\s*(diem|mon|quan|cho)/); if(cnt){p.count=Math.max(2,Math.min(6,parseInt(cnt[1])));}
 for(const k in AREA_KEYS){ if(t.includes(k)){p.area=AREA_KEYS[k];p.areaFound=true;break;} }
 for(const d of DISH_PREFS){ if(t.includes(norm(d))){p.pref=d;break;} }
 return p;
}

function dist2(a,b){const R=6371,dLa=(b[0]-a[0])*Math.PI/180,dLo=(b[1]-a[1])*Math.PI/180;const la1=a[0]*Math.PI/180,la2=b[0]*Math.PI/180;const h=Math.sin(dLa/2)**2+Math.cos(la1)*Math.cos(la2)*Math.sin(dLo/2)**2;return 2*R*Math.asin(Math.sqrt(h));}
function walkMin(km){return Math.max(2,Math.round(km*1.3/4.5*60));}
function fmtTime(min){min=((min%1440)+1440)%1440;return String(Math.floor(min/60)).padStart(2,'0')+':'+String(min%60).padStart(2,'0');}

function buildItin(p,shuffleSeed){
 const center=p.area?AREAS[p.area].c:AREAS.phoco.c;
 let pool=SPOTS.filter(s=>SLOT_TAGS[p.slot].includes(s.slot));
 if(pool.length<p.count) pool=SPOTS.slice();
 // dish preference bias
 if(p.pref){const hit=pool.filter(s=>norm(s.dish).includes(norm(p.pref)));if(hit.length)pool=hit.concat(pool.filter(s=>!hit.includes(s)));}
 // budget bias
 if(p.budget){pool=pool.slice().sort((a,b)=>a.price-b.price);}
 // deterministic-ish shuffle
 pool=pool.map(s=>({s,k:dist2(center,s.coords)*(1+0.15*Math.sin((shuffleSeed||1)*s.coords[0]*7))})).sort((a,b)=>a.k-b.k).map(o=>o.s);
 const picks=[];const used=new Set();
 for(const s of pool){ if(used.has(s.id))continue; if(picks.some(x=>x.dish===s.dish))continue;
   if(p.budget && picks.reduce((t,x)=>t+x.price,0)+s.price>p.budget+30) continue;
   picks.push(s);used.add(s.id); if(picks.length>=p.count)break; }
 while(picks.length<p.count){const s=pool.find(x=>!used.has(x.id));if(!s)break;picks.push(s);used.add(s.id);}
 // nearest-neighbour ordering
 const order=[];let cur=center;const rest=picks.slice();
 while(rest.length){rest.sort((a,b)=>dist2(cur,a.coords)-dist2(cur,b.coords));const nx=rest.shift();order.push(nx);cur=nx.coords;}
 const start=p.hour!=null?p.hour*60:SLOT_START[p.slot];
 let t=start,prev=null;const stops=order.map((s,i)=>{
   const walk=prev?walkMin(dist2(prev.coords,s.coords)):0;
   if(i>0)t+=walk;t+= (i===0?0:0);
   const arrive=t;t+=DWELL;prev=s;
   return {no:i+1,spot:s,arrive:fmtTime(arrive),walk:i>0?walk:0};
 });
 const walkKm=order.reduce((acc,s,i)=>i?acc+dist2(order[i-1].coords,s.coords):0,0)*1.3;
 const totalMin=DWELL*order.length+order.slice(1).reduce((a,s,i)=>a+stops[i+1].walk,0);
 const cost=order.reduce((t,s)=>t+s.price,0);
 const areaName=p.area?AREAS[p.area].name:'Phố cổ & Hồ Gươm';
 const slotLabel=SLOT_LABEL[p.slot];
 const names=order.map(s=>s.venue);
 const summary='Bắt đầu tại '+names[0]+', tiếp tục qua '+names.slice(1,-1).join(', ')+(names.length>2?' rồi ':' và ')+names[names.length-1]+'.';
 const overBudget=p.budget&&cost>p.budget;
 return {title:'Food Tour '+areaName, summary, stats:{stops:order.length,walkKm:walkKm.toFixed(1),totalMin,cost,budget:p.budget,overBudget},
  meta:{slotLabel,areaName,start:fmtTime(start)},stops};
}

function toast(msg){const el=document.getElementById('toast');el.textContent=msg;el.classList.add('show');clearTimeout(el._t);el._t=setTimeout(()=>el.classList.remove('show'),2200);}

/* ===== directions (level 1: open Google Maps from user's location) ===== */
let userMarker=null;
function showUserMarker(coords){
 const m=ensureMap(); if(!m)return;
 const icon=L.divIcon({className:'',html:'<div class="user-mk"></div>',iconSize:[18,18],iconAnchor:[9,9]});
 if(userMarker){ userMarker.setLatLng(coords); }
 else { userMarker=L.marker(coords,{icon, zIndexOffset:900}).addTo(layerStops); userMarker.bindPopup('Bạn đang ở đây'); }
}
function navigateTo(no){
 const st=currentItin.stops.find(x=>x.no===no); if(!st)return;
 const c=st.spot.coords; // [lat, lng]
 const dest=encodeURIComponent(c[0]+','+c[1]);
 const finish=origin=>{ window.open('https://www.google.com/maps/dir/?api=1'+(origin?'&origin='+origin:'')+'&destination='+dest+'&travelmode='+(travelMode==='drive'?'driving':'walking'),'_blank'); };
 if(navigator.geolocation){
   toast('Đang lấy vị trí của bạn…');
   navigator.geolocation.getCurrentPosition(
     pos=>{ gotUserLocation(pos.coords.latitude,pos.coords.longitude); const la=pos.coords.latitude,lo=pos.coords.longitude; finish(la.toFixed(6)+','+lo.toFixed(6)); },
     ()=>{ toast('Không lấy được vị trí — Google Maps sẽ hỏi bạn điểm xuất phát'); finish(null); },
     {enableHighAccuracy:true,timeout:8000,maximumAge:60000});
 } else finish(null);
}

function ensureMap(){
 if(mapBackend) return mapBackend;
 if(MAPBOX_TOKEN && typeof mapboxgl!=='undefined'){
   try{
     mapboxgl.accessToken=MAPBOX_TOKEN;
     // Nền ảnh vệ tinh Esri World Imagery (ổn định, không key) + Mapbox lo chỉ đường/giao thông
     const satStyle={version:8,sources:{esri:{type:'raster',tiles:['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],tileSize:256,maxzoom:19,attribution:'Imagery © Esri, Maxar'}},layers:[{id:'bg',type:'background',paint:{'background-color':'#101014'}},{id:'esri-imagery',type:'raster',source:'esri',paint:{'raster-opacity':1}}]};
     mbMap=new mapboxgl.Map({container:'map',style:satStyle,
       center:[105.848,21.028],zoom:12.6,attributionControl:{compact:true}});
     mbMap.addControl(new mapboxgl.NavigationControl({showCompass:false}),'bottom-left');
     geoCtrl=new mapboxgl.GeolocateControl({positionOptions:{enableHighAccuracy:true},trackUserLocation:true,showUserLocation:true});
     geoCtrl.on('geolocate',e=>gotUserLocation(e.coords.latitude,e.coords.longitude));
     geoCtrl.on('error',()=>toast('Không lấy được vị trí — bấm nút định vị (góc trái dưới) để thử lại'));
     mbMap.addControl(geoCtrl,'bottom-left');
     mbMap.on('load',()=>{
       if(!mbMap.getSource('route')) mbMap.addSource('route',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
       if(!mbMap.getLayer('route-case')) mbMap.addLayer({id:'route-case',type:'line',source:'route',
         layout:{'line-cap':'round','line-join':'round'},
         paint:{'line-color':'#141414','line-width':6,'line-opacity':.75}});
       if(!mbMap.getLayer('route-line')) mbMap.addLayer({id:'route-line',type:'line',source:'route',
         layout:{'line-cap':'round','line-join':'round'},
         paint:{'line-color':'#FFD54A','line-width':3.6,'line-dasharray':[1.5,2],'line-opacity':.95}});
       if(!mbMap.getSource('user-route')) mbMap.addSource('user-route',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
       if(!mbMap.getLayer('user-route-case')) mbMap.addLayer({id:'user-route-case',type:'line',source:'user-route',
         layout:{'line-cap':'round','line-join':'round'},
         paint:{'line-color':'#0b3d78','line-width':6.5,'line-opacity':.8}});
       if(!mbMap.getLayer('user-route-line')) mbMap.addLayer({id:'user-route-line',type:'line',source:'user-route',
         layout:{'line-cap':'round','line-join':'round'},
         paint:{'line-color':'#5AA9FF','line-width':4.5,'line-opacity':.95}});
       mbRouteReady=true; drawLegGeom(); drawUserRoute();
     });
     mapBackend={type:'mapbox'};
     return mapBackend;
   }catch(e){ console.warn('Mapbox init failed — fallback Leaflet',e); }
 }
 if(typeof L==='undefined') return null;
 map=L.map('map',{zoomControl:false,attributionControl:true});
 L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap contributors'}).addTo(map);
 layerStops=L.layerGroup().addTo(map);
 mapBackend={type:'leaflet'};
 return mapBackend;
}

function markerHtml(no,color){return '<div class="mk" style="--c:'+color+'">'+no+'</div>';}

function popupHTML(st){
 return '<b>'+st.no+'. '+st.spot.dish+'</b><br><span style="opacity:.75">'+st.spot.venue+' · '+st.spot.price+'k · '+st.spot.hours+'</span><br><button class="gnav" onclick="navigateTo('+st.no+')">🧭 Chỉ đường đến đây</button>';
}

function highlightStop(no,on){
 const st=currentItin.stops.find(x=>x.no===no); if(!st)return;
 if(mapBackend.type==='mapbox'&&st._el) st._el.classList.toggle('hi',on);
 else if(st&&st._marker&&st._marker._icon) st._marker._icon.classList.toggle('hi',on);
}

function focusStop(no){
 const st=currentItin.stops.find(x=>x.no===no); if(!st)return;
 const c=[st.spot.coords[1],st.spot.coords[0]];
 if(mapBackend.type==='mapbox'){
   mbMap.flyTo({center:c,zoom:16,duration:600});
   if(mbPop) mbPop.remove();
   mbPop=new mapboxgl.Popup({offset:34}).setLngLat(c).setHTML(popupHTML(st)).addTo(mbMap);
 } else {
   st._marker.openPopup(); map.setView(st.spot.coords,16,{animate:true});
 }
}

function drawLegGeom(){
 if(mapBackend.type!=='mapbox'||!mbRouteReady||!currentItin)return;
 let feats=legsGeom.map(g=>({type:'Feature',geometry:g}));
 if(!feats.length){ // duong thang tam truoc khi co directions
   const ll=currentItin.stops.map(x=>[x.spot.coords[1],x.spot.coords[0]]);
   for(let i=0;i<ll.length-1;i++) feats.push({type:'Feature',geometry:{type:'LineString',coordinates:[ll[i],ll[i+1]]}});
 }
 mbMap.getSource('route').setData({type:'FeatureCollection',features:feats});
}

function renderMap(itin){
 const be=ensureMap(); if(!be)return;
 if(be.type==='mapbox'){
   mbMarkers.forEach(m=>m.remove()); mbMarkers=[];
   itin.stops.forEach((st,i)=>{
     const color=STOP_COLORS[(st.no-1)%STOP_COLORS.length];
     const el=document.createElement('div');
     el.innerHTML=markerHtml(st.no,color); el.firstElementChild.classList.add('mk');
     const node=el.firstElementChild;
     node.addEventListener('click',()=>focusStop(st.no));
     st._el=node;
     const mk=new mapboxgl.Marker(node,{anchor:'bottom'}).setLngLat([st.spot.coords[1],st.spot.coords[0]]).addTo(mbMap);
     mbMarkers.push(mk);
   });
   const lls=itin.stops.map(s=>[s.spot.coords[1],s.spot.coords[0]]);
   const b=lls.reduce((bb,c)=>bb.extend(c),new mapboxgl.LngLatBounds(lls[0],lls[0]));
   if(userCoords) b.extend([userCoords[1],userCoords[0]]);
   const pr=window.innerWidth<=820?{top:70,bottom:300,left:40,right:40}:{top:70,bottom:90,left:60,right:450};
   setTimeout(()=>{ mbMap.resize(); mbMap.fitBounds(b,{padding:pr,duration:600}); },350);
 } else {
   layerStops.clearLayers();
   const pts=itin.stops.map(s=>s.spot.coords);
   itin.stops.forEach((st,i)=>{
     const color=STOP_COLORS[(st.no-1)%STOP_COLORS.length];
     const mk=L.marker(st.spot.coords,{icon:L.divIcon({className:'',html:markerHtml(st.no,color),iconSize:[34,34],iconAnchor:[17,32]})}).addTo(layerStops);
     mk.bindPopup(popupHTML(st));
     st._marker=mk;
   });
   L.polyline(pts,{color:'#fff',weight:3,opacity:.85,dashArray:'1 9',lineCap:'round'}).addTo(layerStops);
   const b=L.latLngBounds(pts); if(userCoords) b.extend(userCoords);
   const pad=window.innerWidth<=820?[30,30]:[70,60];
   setTimeout(()=>map.invalidateSize(),350);
   setTimeout(()=>map.fitBounds(b,{paddingTopLeft:[pad[0],pad[0]],paddingBottomRight:[window.innerWidth<=820?[20,260][1]:420,pad[1]]}),350);
 }
}

function stopCardHTML(st,i,total,color){
 const s=st.spot;
 let walkRow='';
 if(i>0&&i<total){
   const leg=currentItin.legs&&currentItin.legs[i-1];
   const info=leg?leg.label:('🚶 '+currentItin.stops[i].walk+' phút đi bộ');
   walkRow='<div class="stop-walk">'+info+'<div class="line"></div></div>';
 }
 return walkRow+
  '<div class="stop-card" data-no="'+st.no+'" style="--c:'+color+'">'+
  '<div class="stop-no">'+st.no+'</div>'+
  '<div class="stop-thumb" style="--g1:'+color+'55;--g2:#111">'+s.emoji+'</div>'+
  '<div class="stop-body">'+
    '<div class="stop-dish">'+s.dish+'</div>'+
    '<div class="stop-venue">'+s.venue+'</div>'+
    '<div class="stop-why">'+s.why+'</div>'+
    '<div class="stop-meta"><span>🕑 '+st.arrive+'</span><span>'+s.price+'k</span><span>⭐ '+(s.rating||'—')+'</span><span>'+s.hours+'</span></div>'+
     '<div class="stop-actions"><button data-act="map" data-no="'+st.no+'">📍 Xem trên map</button><button data-act="nav" data-no="'+st.no+'">🧭 Chỉ đường</button><button data-act="swap" data-no="'+st.no+'">↻ Đổi quán</button></div>'+
  '</div></div>';
}

function renderSidebar(itin,progressive){
 const stopsEl=document.getElementById('sbStops');
 document.getElementById('sbTitle').textContent=itin.title;
 document.getElementById('sbSummary').textContent=itin.summary;
 const st=itin.stats;
 document.getElementById('sbStats').innerHTML=
  '<span class="sb-stat">'+st.stops+' điểm</span><span class="sb-stat">'+st.walkKm+' km '+(travelMode==='drive'?'đường':'đi bộ')+'</span><span class="sb-stat">~'+st.totalMin+' phút</span><span class="sb-stat">~'+st.cost+'k/người</span>'+(st.overBudget?'<span class="sb-stat" style="border-color:#E0603F;color:#F2A08A">vượt ngân sách '+st.budget+'k</span>':'');
 if(progressive){
   stopsEl.innerHTML='<div class="skel"></div><div class="skel"></div><div class="skel"></div>';
   setTimeout(()=>{
     stopsEl.innerHTML=itin.stops.map((s,i)=>stopCardHTML(s,i,itin.stops.length,STOP_COLORS[(s.no-1)%STOP_COLORS.length])).join('');
     bindStopActions();
   },750);
 } else {
   stopsEl.innerHTML=itin.stops.map((s,i)=>stopCardHTML(s,i,itin.stops.length,STOP_COLORS[(s.no-1)%STOP_COLORS.length])).join('');
   bindStopActions();
 }
}

function bindStopActions(){
 document.querySelectorAll('.stop-actions button').forEach(b=>{
   b.onclick=()=>{
     const no=parseInt(b.dataset.no);
     if(b.dataset.act==='map'){ const st=currentItin.stops.find(x=>x.no===no); if(st&&st._marker){st._marker.openPopup();map.setView(st.spot.coords,16,{animate:true});} }
     else if(b.dataset.act==='nav'){ navigateTo(no); }
     else swapStop(no);
   };
   const card=b.closest('.stop-card');
   card.addEventListener('mouseenter',()=>{const st=currentItin.stops.find(x=>x.no===+card.dataset.no);if(st&&st._marker&&st._marker._icon)st._marker._icon.classList.add('hi');});
   card.addEventListener('mouseleave',()=>{const st=currentItin.stops.find(x=>x.no===+card.dataset.no);if(st&&st._marker&&st._marker._icon)st._marker._icon.classList.remove('hi');});
 });
}

function swapStop(no){
 const i=currentItin.stops.findIndex(x=>x.no===no);if(i<0)return;
 const used=new Set(currentItin.stops.map(x=>x.spot.id));
 const slot=currentItin.stops[i].spot.slot;
 const cand=SPOTS.filter(s=>!used.has(s.id)&&s.slot===slot);
 const next=cand[Math.floor(Math.random()*cand.length)]||SPOTS.filter(s=>!used.has(s.id))[0];
 if(!next){toast('Hết gợi ý thay thế cho điểm này rồi!');return;}
 currentItin.stops[i].spot=next;
 // recalc times/walks
 const pts=currentItin.stops.map(x=>x.spot.coords);
 currentItin.stops.forEach((st,j)=>{st.walk=j?walkMin(dist2(pts[j-1],pts[j])):0;});
 let base=parseInt(currentItin.meta.start.split(':')[0])*60+parseInt(currentItin.meta.start.split(':')[1]);
 currentItin.stops.forEach((st,j)=>{if(j>0)base+=st.walk;st.arrive=fmtTime(base);base+=DWELL;});
 renderSidebar(currentItin,false);renderMap(currentItin);refreshLegs();toast('Đã đổi điểm '+no+' thành "'+next.dish+'"');
}

function runTour(q,opts){
 opts=opts||{};lastPrompt=q;
 document.getElementById('promptInput').value=q;
 enterMap();
 const p=parsePrompt(q);
 if(!p.areaFound)toast('Chưa rõ khu vực — tạm gợi ý quanh Phố cổ & Hồ Gươm');
 currentItin=buildItin(p,seed);
 renderSidebar(currentItin,true);
 renderMap(currentItin);
 requestLocationOnce();
 refreshLegs();
}

/* ===== Directions từ Mapbox: giờ đi thực theo phố + giao thông (chặng xe) ===== */
function congLabel(ratio){ return ratio<=1.08?'thông thoáng':(ratio<=1.35?'bình thường':'đông'); }

async function fetchLegs(){
 if(!MAPBOX_TOKEN||!currentItin||legsBusy)return false;
 legsBusy=true;
 const prof=travelMode==='drive'?'mapbox/driving-traffic':'mapbox/walking';
 const ll=currentItin.stops.map(s=>[s.spot.coords[1],s.spot.coords[0]]);
 const legs=[];legsGeom=[];
 try{
   for(let i=0;i<ll.length-1;i++){
     const u='https://api.mapbox.com/directions/v5/'+prof+'/'+ll[i][0]+','+ll[i][1]+';'+ll[i+1][0]+','+ll[i+1][1]+'?overview=full&geometries=geojson&access_token='+MAPBOX_TOKEN;
     const r=await fetch(u).then(x=>x.json());
     if(r.code!=='Ok'||!r.routes||!r.routes[0]) throw new Error(r.message||r.code||'directions error');
     const rt=r.routes[0];
     const ratio=rt.duration_typical&&rt.duration?rt.duration/rt.duration_typical:1;
     const min=Math.round(rt.duration/60), km=rt.distance/1000;
     legs.push({min,km:km.toFixed(2),ratio,
       label:travelMode==='drive'
         ?('🛵 '+min+' phút · giao thông '+congLabel(ratio))
         :('🚶 '+min+' phút · '+km.toFixed(2)+' km')});
     legsGeom.push(rt.geometry);
   }
 }catch(e){
   legsBusy=false;
   toast('Không lấy được chỉ đường từ Mapbox — dùng ước lượng tạm');
   return false;
 }
 legsBusy=false;
 currentItin.legs=legs;
 let base=parseInt(currentItin.meta.start.split(':')[0])*60+parseInt(currentItin.meta.start.split(':')[1]);
 currentItin.stops.forEach((st,j)=>{ if(j>0)base+=legs[j-1].min; st.arrive=fmtTime(base); base+=DWELL; });
 currentItin.stats.walkKm=legs.reduce((a,l)=>a+parseFloat(l.km),0).toFixed(1);
 currentItin.stats.totalMin=DWELL*currentItin.stops.length+legs.reduce((a,l)=>a+l.min,0);
 renderSidebar(currentItin,false);
 drawLegGeom();
 return true;
}

function refreshLegs(){
 if(MAPBOX_TOKEN){ fetchLegs(); }
 else if(currentItin){ // fallback ước lượng như cũ
   const pts=currentItin.stops.map(s=>s.spot.coords);
   currentItin.stops.forEach((st,j)=>{ st.walk=j?walkMin(dist2(pts[j-1],pts[j])):0; });
 }
}

function setTravelMode(m){
 if(travelMode===m)return; travelMode=m;
 document.querySelectorAll('#modeToggle button').forEach(b=>b.classList.toggle('on',b.dataset.m===m));
 refreshLegs();
}

/* ===== vị trí người dùng: xin quyền khi tạo tour, vẽ đường xanh từ user -> điểm 1 ===== */
let locationAsked=false;
function requestLocationOnce(force){
 if(force) locationAsked=false;
 if(locationAsked) return; locationAsked=true;
 if(mapBackend&&mapBackend.type==='mapbox'&&geoCtrl){ try{ geoCtrl.trigger(); }catch(e){} }
 else if(navigator.geolocation){
   navigator.geolocation.getCurrentPosition(
     pos=>gotUserLocation(pos.coords.latitude,pos.coords.longitude),
     ()=>toast('Cho phép truy cập vị trí để lộ trình bắt đầu từ nơi bạn đang đứng'),
     {enableHighAccuracy:false,timeout:10000,maximumAge:120000});
 }
}

function gotUserLocation(la,lo){
 userCoords=[la,lo];
 if(mapBackend&&mapBackend.type==='leaflet') showUserMarker(userCoords);
 drawUserRoute();
 toast('Đã xác định vị trí của bạn — đường đi tới điểm 1 đã được vẽ lên map');
}

async function drawUserRoute(){
 if(mapBackend&&mapBackend.type==='mapbox'){
   if(!mbRouteReady||!mbMap.getSource('user-route'))return;
   if(!userCoords||!currentItin){ mbMap.getSource('user-route').setData({type:'FeatureCollection',features:[]}); return; }
   const u=[userCoords[1],userCoords[0]];
   const d=[currentItin.stops[0].spot.coords[1],currentItin.stops[0].spot.coords[0]];
   let geom={type:'LineString',coordinates:[u,d]};
   try{
     const r=await fetch('https://api.mapbox.com/directions/v5/mapbox/walking/'+u[0]+','+u[1]+';'+d[0]+','+d[1]+'?overview=full&geometries=geojson&access_token='+MAPBOX_TOKEN).then(x=>x.json());
     if(r.code==='Ok'&&r.routes&&r.routes[0]) geom=r.routes[0].geometry;
   }catch(e){}
   mbMap.getSource('user-route').setData({type:'FeatureCollection',features:[{type:'Feature',geometry:geom}]});
   const pts=currentItin.stops.map(s=>[s.spot.coords[1],s.spot.coords[0]]).concat([u]);
   const b=pts.reduce((bb,c)=>bb.extend(c),new mapboxgl.LngLatBounds(pts[0],pts[0]));
   const pr=window.innerWidth<=820?{top:70,bottom:300,left:40,right:40}:{top:70,bottom:90,left:60,right:450};
   mbMap.fitBounds(b,{padding:pr,duration:600});
 } else if(mapBackend&&mapBackend.type==='leaflet'&&layerStops&&userCoords&&currentItin){
   const u=[userCoords[0],userCoords[1]]; const d=currentItin.stops[0].spot.coords;
   if(window._userLine) layerStops.removeLayer(window._userLine);
   window._userLine=L.polyline([u,d],{color:'#4A90E2',weight:4,opacity:.95,dashArray:'6 8'}).addTo(layerStops);
 }
}

function enterMap(){
 document.body.classList.add('map-mode');
 document.getElementById('tourApp').setAttribute('aria-hidden','false');
 const be=ensureMap();if(be&&be.type==='leaflet')setTimeout(()=>map.invalidateSize(),420);else if(mbMap)setTimeout(()=>mbMap.resize(),420);
}
function exitMap(){
 document.body.classList.remove('map-mode');
 document.getElementById('tourApp').setAttribute('aria-hidden','true');
 if(window.__resetIdle) window.__resetIdle();
}

document.getElementById('promptForm').addEventListener('submit',e=>{
 e.preventDefault();
 const q=document.getElementById('promptInput').value.trim();
 if(!q){document.getElementById('promptInput').focus();return;}
 const go=document.getElementById('promptGo');go.disabled=true;
 runTour(q);
 setTimeout(()=>{go.disabled=false;},900);
});
document.getElementById('chips').addEventListener('click',e=>{
 const b=e.target.closest('.chip');if(!b)return;runTour(b.dataset.q);
});
document.getElementById('mapBack').addEventListener('click',exitMap);
function openGMapsRoute(){
 if(!currentItin){toast('Chưa có lộ trình — hãy nhập prompt trước');return;}
 const pts=currentItin.stops.map(s=>s.spot.coords);
 let origin,waypoints,dest;
 if(userMarker){
   const ll=userMarker.getLatLng();
   origin=[ll.lat,ll.lng]; waypoints=pts.slice(0,-1); dest=pts[pts.length-1];
 } else {
   origin=pts[0]; waypoints=pts.slice(1,-1); dest=pts[pts.length-1];
 }
 const f=c=>encodeURIComponent(c[0]+','+c[1]);
 // drop consecutive duplicate points (two stops can share a coordinate block)
 const wps=[]; waypoints.forEach(c=>{const s=c[0]+','+c[1]; if(!wps.length || wps[wps.length-1]!==s) wps.push(s);});
 if(wps[wps.length-1]===dest[0]+','+dest[1]) wps.pop();
 let url='https://www.google.com/maps/dir/?api=1&origin='+f(origin)+'&destination='+f(dest)+'&travelmode='+(travelMode==='drive'?'driving':'walking');
 if(wps.length) url+='&waypoints='+encodeURIComponent(wps.join('|'));
 window.open(url,'_blank');
 toast('Đã mở lộ trình '+currentItin.stops.length+' điểm trên Google Maps'+(userMarker?' (xuất phát từ vị trí của bạn)':''));
}
document.getElementById('btnGMap').addEventListener('click',openGMapsRoute);
document.getElementById('btnRegen').addEventListener('click',()=>{seed+=0.77;const p=parsePrompt(lastPrompt||'Phố cổ buổi tối 4 món');currentItin=buildItin(p,seed);renderSidebar(currentItin,false);renderMap(currentItin);toast('Đã lên lại lộ trình');});
document.getElementById('btnShare').addEventListener('click',()=>{
 const url=location.origin+location.pathname+'?q='+encodeURIComponent(lastPrompt||'Phố cổ buổi tối 4 món dưới 300k');
 if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(url).then(()=>toast('Đã copy link chia sẻ')).catch(()=>toast(url));}
 else toast(url);
});
document.getElementById('sbHandle').addEventListener('click',()=>document.getElementById('sidebar').classList.toggle('open'));
document.getElementById('btnLocate').addEventListener('click',()=>{ requestLocationOnce(true); if(mapBackend.type==='mapbox'&&geoCtrl){try{geoCtrl.trigger();}catch(e){}} });
document.getElementById('modeToggle').addEventListener('click',e=>{const b=e.target.closest('button');if(b)setTravelMode(b.dataset.m);});
window.addEventListener('resize',()=>{if(mbMap)mbMap.resize();});
if(!MAPBOX_TOKEN)document.body.classList.add('no-mb');

const qp=new URLSearchParams(location.search).get('q');
if(qp){runTour(qp);}
"""
# (dataset entries above are final — no placeholder fixups needed)
s = s.replace("</body>", "<script>\n" + APP_JS + "\n<" + "/script>\n</body>", 1)

dest.write_text(s, encoding="utf-8")
print("wrote tour.html", len(s), "bytes")

# ---------- point food.html CTA at tour.html ----------
f = src.read_text(encoding="utf-8")
f = f.replace('<a class="shop" id="shop" href="#">ĐẶT TOUR</a>', '<a class="shop" id="shop" href="tour.html">ĐẶT TOUR</a>')
src.write_text(f, encoding="utf-8")
print("food.html CTA updated")
