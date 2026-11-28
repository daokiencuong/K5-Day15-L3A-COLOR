"use strict";

const ui = Object.fromEntries([...document.querySelectorAll("[id]")].map((node) => [node.id, node]));
const mapUI = window.foodtourMap;
const money = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
const date = new Intl.DateTimeFormat("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", dateStyle: "short" });
const mealNames = { breakfast: "sáng", lunch: "trưa", snack: "nhẹ", dinner: "tối" };
const outcomes = {
  lich_hop_le: "Đã xếp lịch từ danh mục mẫu.",
  lich_tham_khao: "Mình đã xếp lịch ăn cho bạn.",
  can_lam_ro: "Cần thêm thông tin để xếp lịch.",
  thieu_du_lieu: "Dữ liệu hiện tại chưa đủ để xếp lịch.",
  khong_kha_thi: "Chưa tìm được lịch phù hợp.",
  khong_tim_duoc_lich_tham_khao: "Chưa tìm được lịch phù hợp.",
  tu_choi: "Yêu cầu nằm ngoài phạm vi foodtour.",
};
const deferredPrompt = "foodtour.prompt";
const deferredChat = "foodtour.chat";

let config;
let auth;
let session;
let chat;
let mapStops = [];
let discovery = null;
let nextOffset;
let busy = false;
let signingIn = false;
let authGeneration = 0;
let createAttempt;
let renderedHistoryChatId = null;
let renderedHistoryMessages = [];
let autoLocationRequested = false;
let locationPending = false;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function status(message = "", error = false) {
  ui.tourStatus.textContent = message;
  ui.tourStatus.hidden = !message;
  ui.tourStatus.dataset.error = String(error);
}

function locateUser() {
  if (!navigator.geolocation) {
    status("Trình duyệt chưa hỗ trợ định vị.", true);
    return;
  }
  if (locationPending) return;
  locationPending = true;
  navigator.geolocation.getCurrentPosition(({ coords }) => {
    locationPending = false;
    mapUI.setLocation([coords.latitude, coords.longitude]);
    renderActive();
    updateControls();
  }, () => {
    locationPending = false;
    status("Chưa lấy được vị trí hiện tại. Hãy kiểm tra quyền định vị của trình duyệt.", true);
  }, { timeout: 8000, maximumAge: 60000 });
}

function updateControls() {
  for (const button of [ui.promptGo, ui.btnNew, ui.btnMore, ...ui.savedChats.querySelectorAll("button"),
    ...ui.tourApp.querySelectorAll("[data-send]")]) button.disabled = busy;
  ui.signIn.disabled = !auth || signingIn;
}

async function run(task) {
  if (busy) return;
  const current = authGeneration;
  const isCurrent = () => authGeneration === current;
  busy = true;
  updateControls();
  status();
  try {
    await task(isCurrent);
  } catch (error) {
    if (isCurrent()) status(error.message, true);
  } finally {
    if (isCurrent()) {
      busy = false;
      updateControls();
    }
  }
}

async function request(path, body) {
  const headers = { Authorization: "Bearer " + session.access_token };
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch("/api/chats" + path, {
    method: body ? "POST" : "GET", headers, body: body ? JSON.stringify(body) : undefined,
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Chưa xử lý được yêu cầu.");
  return result;
}

function library(open) {
  ui.libraryPanel.hidden = !open;
  ui.btnLibrary.setAttribute("aria-expanded", String(open));
}

function setMapMode(show) {
  document.body.classList.toggle("map-mode", show);
  ui.tourApp.setAttribute("aria-hidden", String(!show));
  ui.sidebar.classList.toggle("open", show);
  if (!show) window.__resetIdle?.();
}

function prices(range, price) {
  if (Array.isArray(range)) {
    return range[0] === range[1] ? "khoảng " + money.format(range[0]) : range.map((value) => money.format(value)).join("–");
  }
  return price == null ? "" : money.format(price);
}

function link(label, href) {
  const anchor = element("a", label);
  anchor.href = href;
  anchor.target = "_blank";
  anchor.rel = "noopener noreferrer";
  return anchor;
}

function command(label, text, className) {
  const button = element("button", label, className);
  button.type = "button";
  button.dataset.send = "";
  button.addEventListener("click", () => run((current) => sendTurn(text, current)));
  return button;
}

function draftButton(label, text, hint) {
  const button = element("button", label);
  button.type = "button";
  button.dataset.send = "";
  button.addEventListener("click", () => {
    ui.promptInput.value = text;
    ui.promptInput.focus();
    status(hint);
  });
  return button;
}

function replanButton(label, keep = "") {
  return draftButton(label, "Xếp lại phần còn lại" + keep + ". Đang ở ",
    "Nhập vị trí và giờ hiện tại. Nếu đã ăn hoặc bỏ một bữa, hãy ghi rõ bữa đó.");
}

function renderStop(meal, number, editable) {
  const row = element("article", null, "stop-card");
  const body = element("div", null, "stop-body");
  row.append(element("span", number || "✓", "stop-no"), body);
  const mealName = "Bữa " + mealNames[meal.meal_slot];
  body.append(element("div", [mealName, meal.dish].filter(Boolean).join(" · "), "stop-dish"),
    element("div", meal.venue, "stop-venue"));
  if (meal.address) body.append(element("div", meal.address, "stop-why"));
  const facts = [meal.start_time + "–" + meal.end_time, prices(meal.price_range_vnd, meal.price_vnd)];
  if (meal.rating != null) facts.push(meal.rating + " sao" + (meal.review_count == null ? "" : " (" + meal.review_count + " lượt)"));
  const walking = mapUI.getMode() === "walk";
  const duration = meal.walk_estimate_min ?? meal.travel_from_previous_min;
  if (walking && duration > 0) facts.push("Đi bộ lúc " + meal.leg_departure_time + " · " + duration + " phút");
  if (meal.traffic_status === "congested") facts.push("Tắc đường");
  if (meal.rain_status === "rain") facts.push("Có mưa");
  body.append(element("div", facts.filter(Boolean).join(" · "), "stop-meta"));
  if (!number) return row;

  const actions = element("div", null, "stop-actions");
  const href = mapUI.mapsLink([meal.coordinates]);
  if (href) {
    const focus = element("button", "Xem trên bản đồ");
    focus.type = "button";
    focus.addEventListener("click", () => mapUI.focus(number));
    actions.append(focus, link("Chỉ đường", href));
  }
  if (editable) actions.append(
    command("Đổi bữa " + mealNames[meal.meal_slot], "Đổi bữa " + mealNames[meal.meal_slot]),
    draftButton("Đổi giờ", "Đổi bữa " + mealNames[meal.meal_slot] + " sang ",
      "Nhập giờ muốn ghé quán, ví dụ 17:00."),
    replanButton("Xếp lại, giữ quán này", ", giữ bữa " + mealNames[meal.meal_slot]),
  );
  if (actions.children.length) body.append(actions);
  return row;
}

function renderDiscovered(venue, index) {
  const number = index + 1;
  const card = element("article", null, "stop-card");
  const body = element("div", null, "stop-body");
  card.append(element("span", number, "stop-no"), body);
  body.append(element("div", venue.name, "stop-venue"));
  if (venue.address) body.append(element("div", venue.address, "stop-why"));
  const facts = [venue.category, prices(venue.price_range_vnd), venue.rating == null ? "" : venue.rating + " sao"];
  if (venue.hours?.length === 2) facts.push("Mở " + venue.hours.join("–"));
  body.append(element("div", facts.filter(Boolean).join(" · "), "stop-meta"));
  const href = mapUI.mapsLink([venue.coordinates]);
  if (href) {
    const actions = element("div", null, "stop-actions");
    const focus = element("button", "Xem trên bản đồ");
    focus.type = "button";
    focus.addEventListener("click", () => mapUI.focus(number));
    actions.append(focus, link("Chỉ đường", href));
    body.append(actions);
  }
  return card;
}

function parseReply(content) {
  try {
    return JSON.parse(content);
  } catch {
    return null;
  }
}

function describe(content) {
  const reply = parseReply(content);
  if (!reply) return content;
  const legacySummary = /^(?:Giờ mở quán và khoảng giá lấy từ CSV\. Hãy xác nhận giờ bán món và giá suất với quán\.|Lịch tham khảo từ danh mục quán thật\.?|Giờ mở cửa và giá chỉ mang tính tham khảo\.|Đã xếp lịch tham khảo\.)$/u;
  const message = legacySummary.test(reply.message ?? "") ? "" : reply.message
    ?.replace(/^Chưa có CSV cục bộ tại đường dẫn FOODTOUR_CSV\.$/u, "Danh mục quán hiện chưa sẵn sàng. Bạn thử lại sau nhé.")
    .replace(/^CSV (chưa có|có) /u, "Danh mục quán $1 ")
    .replace(/^Chế độ này hỗ trợ lập lịch tham khảo ở Hà Nội\.$/u, "Mình hỗ trợ xếp lịch ăn uống ở Hà Nội.");
  const headline = message || (reply.trip_state === "de_xuat" ? "Đã xếp phương án đề xuất." : outcomes[reply.status]);
  const total = reply.itinerary?.length && prices(reply.total_price_range_vnd);
  const priceNote = total ? `Tiền món dự kiến ${total}.` : "";
  return [headline, priceNote, reply.budget_notice, reply.assumption_notice, ...(reply.next_steps ?? [])].filter(Boolean).join(" ") || content;
}

function renderTurnStatus(record, saved) {
  const last = record?.messages.at(-1);
  const reply = last?.role === "assistant" ? parseReply(last.content) : null;
  const activeArea = record?.active?.search_area?.venue_area;
  const activeNote = activeArea ? " Lịch đang dùng: " + activeArea + "." : "";
  if (record?.cancel_pending) {
    status("Bạn có muốn hủy lịch đang dùng? Lịch sử chat vẫn được lưu.");
  } else if (reply?.status === "da_huy_lich") {
    status(describe(last.content));
  } else if (reply?.status === "da_tim_quan") {
    status(describe(last.content));
  } else if ((reply?.appointment || reply?.delay || reply?.backup) && record.options.length) {
    status(reply.message);
  } else if (reply?.status === "khong_co_tuyen_ngan_hon") {
    status(reply.message);
  } else if (reply?.trip_state === "de_xuat" && record.options.length) {
    const proposedArea = reply.search_area?.venue_area;
    const area = proposedArea ? " cho khu vực " + proposedArea : "";
    status(["Đã lưu đề xuất" + area + ". Bấm Chọn lịch để áp dụng.", reply.assumption_notice].filter(Boolean).join(" "));
  } else if (reply?.status === "lich_hop_le" && record.active?.status === "lich_tham_khao") {
    status("Lượt vừa rồi chạy bằng danh mục mẫu." + activeNote, true);
  } else if (reply?.status && !["lich_hop_le", "lich_tham_khao", "da_hoan_tat"].includes(reply.status)) {
    status(describe(last.content) + activeNote, true);
  } else if (reply?.trip_state === "dang_dung" && (reply.selected_option != null || reply.message?.startsWith("Đã cập nhật"))) {
    status(reply.message);
  } else {
    status([saved ? "Đã lưu vào Lịch của tôi." : "", reply?.assumption_notice].filter(Boolean).join(" "));
  }
}

function renderOptions(record) {
  ui.tripOptions.replaceChildren();
  if (record?.cancel_pending) {
    ui.tripOptions.append(command("Xác nhận hủy lịch", "Xác nhận hủy lịch"),
      command("Không hủy lịch", "Không hủy lịch"));
    ui.tripOptions.hidden = false;
    return;
  }
  if (discovery) {
    if (discovery.can_plan ?? discovery.message?.includes("“Lên lịch”")) {
      ui.tripOptions.append(command("Lên lịch ở khu vực này", "Lên lịch"));
    }
    ui.tripOptions.hidden = !ui.tripOptions.children.length;
    return;
  }
  for (const { number, plan } of record?.options ?? []) {
    const section = element("section");
    const meals = element("ul");
    for (const meal of plan.itinerary) {
      meals.append(element("li", `${meal.start_time} · Bữa ${mealNames[meal.meal_slot]} · ${meal.venue}`));
    }
    const area = plan.search_area?.venue_area;
    const heading = area ? "Phương án " + number + " · " + area : "Phương án " + number;
    section.append(element("h3", heading),
      element("p", prices(plan.total_price_range_vnd, plan.total_price_vnd)));
    if (plan.budget_notice) section.append(element("p", plan.budget_notice));
    section.append(meals, command("Chọn lịch " + number, "Chọn lịch " + number));
    ui.tripOptions.append(section);
  }
  if (record?.suggestion) {
    const { field, from, to } = record.suggestion;
    const labels = {
      budget_vnd: ["Ngân sách", (value) => money.format(value)],
      radius_m: ["Bán kính", (value) => value + " m"],
      max_travel_leg_min: ["Giới hạn mỗi chặng", (value) => value + " phút"],
      end_time: ["Giờ kết thúc", String],
    };
    const [label, format] = labels[field] ?? ["Điều kiện", String];
    ui.tripOptions.append(element("p", `${label} từ ${format(from)} lên ${format(to)}.`),
      command("Áp dụng gợi ý", "Áp dụng gợi ý"));
  }
  if (ui.tripOptions.children.length) {
    const text = record.active ? "Giữ lịch cũ" : "Hủy đề xuất";
    ui.tripOptions.append(command(text, text));
  }
  if (record?.active?.status === "lich_tham_khao" && record.active.itinerary?.length) {
    ui.tripOptions.append(replanButton("Xếp lại phần còn lại"),
      command("Dự phòng mưa, tắc đường", "Phương án dự phòng nếu mưa hoặc tắc đường"));
  }
  if (record?.active) ui.tripOptions.append(command("Hủy lịch đang dùng", "Hủy lịch đang dùng"));
  ui.tripOptions.hidden = !ui.tripOptions.children.length;
}

function renderHistory(messages) {
  const feed = ui.tripHistory;
  const chatId = chat?.id ?? null;
  const samePrefix = renderedHistoryChatId === chatId
    && renderedHistoryMessages.length <= messages.length
    && renderedHistoryMessages.every((previous, index) =>
      previous.role === messages[index]?.role && previous.content === messages[index]?.content);
  const followLatest = !renderedHistoryMessages.length
    || feed.scrollHeight - feed.scrollTop - feed.clientHeight < 28;
  const startAt = samePrefix ? renderedHistoryMessages.length : 0;

  if (!samePrefix) ui.turnHistory.replaceChildren();
  feed.hidden = !messages.length;
  for (const { role, content } of messages.slice(startAt)) {
    const row = element("li", null, role === "user" ? "is-user" : "is-assistant");
    row.append(element("strong", role === "user" ? "B\u1ea1n" : "Foodtour"),
      element("p", role === "user" ? content : describe(content)));
    ui.turnHistory.append(row);
  }

  renderedHistoryChatId = chatId;
  renderedHistoryMessages = messages.map(({ role, content }) => ({ role, content }));
  if (messages.length && (!samePrefix || followLatest)) {
    requestAnimationFrame(() => { feed.scrollTop = feed.scrollHeight; });
  }
}

function renderActive() {
  const plan = discovery ? null : chat?.active;
  const remaining = plan?.itinerary ?? [];
  ui.sbStops.replaceChildren();
  ui.sbStats.replaceChildren();
  for (const meal of plan?.completed_meals ?? []) ui.sbStops.append(renderStop(meal, 0, false));
  remaining.forEach((meal, index) => ui.sbStops.append(renderStop(meal, index + 1, plan.status === "lich_tham_khao")));
  for (const [index, venue] of (discovery?.venue_suggestions ?? []).entries()) ui.sbStops.append(renderDiscovered(venue, index));
  if (plan?.search_area?.venue_area) {
    ui.sbStats.append(element("span", "Khu vực " + plan.search_area.venue_area, "sb-stat"));
  }
  const price = prices(plan?.total_price_range_vnd, plan?.total_price_vnd);
  if (price) ui.sbStats.append(element("span", "Tiền món " + price, "sb-stat"));
  if (mapUI.getMode() === "walk" && plan?.total_walk_estimate_min != null) {
    ui.sbStats.append(element("span", "Đi bộ khoảng " + plan.total_walk_estimate_min + " phút", "sb-stat"));
  } else if (mapUI.getMode() === "drive" && mapStops.length) {
    ui.sbStats.append(element("span", "Thời gian lái xe sẽ được tính trên Google Maps", "sb-stat"));
  }
  ui.sbTitle.textContent = discovery ? "Quán tìm được" : plan ? "Lịch đã lưu" : "Lịch ăn uống";
  let summary = "";
  if (discovery) summary = discovery.search_headline || discovery.message;
  else if (plan?.status === "lich_hop_le") summary = "Lịch từ danh mục mẫu";
  else if (plan?.status === "da_hoan_tat") summary = plan.message;
  else if (plan?.budget_notice) summary = plan.budget_notice;
  else if (!plan) {
    const last = chat?.messages.at(-1);
    if (last?.role === "assistant") summary = describe(last.content);
  }
  ui.sbSummary.textContent = summary;
  ui.sbSummary.hidden = !summary;
  const route = plan && mapUI.mapsLink(mapStops.map((stop) => stop.point));
  ui.btnGMap.hidden = !route;
  if (route) ui.btnGMap.href = route;
  const hasPoints = mapStops.some((stop) => mapUI.hasPoint(stop.point));
  ui.modeToggle.hidden = !plan || !hasPoints;
  ui.tripFooter.hidden = !plan;
}

function showChat(record, { saved = false } = {}) {
  chat = record;
  const last = record?.messages.at(-1);
  const reply = last?.role === "assistant" ? parseReply(last.content) : null;
  discovery = reply?.status === "da_tim_quan" ? reply : null;
  createAttempt = undefined;
  const url = new URL(location.origin);
  if (chat) url.searchParams.set("chat", chat.id);
  history.replaceState(null, "", url);
  ui.promptInput.value = "";
  if (chat?.active?.status === "lich_tham_khao") ui.promptInput.placeholder = "Ví dụ: Đổi bữa trưa hoặc thêm bữa nhẹ";
  else ui.promptInput.placeholder = "Nhập ngày đi, ngân sách và món bạn thích";
  const locations = discovery ? discovery.venue_suggestions : chat?.active?.itinerary;
  mapStops = (locations ?? []).map((meal, index) => ({
    number: index + 1, label: (index + 1) + ". " + (meal.venue || meal.name), point: meal.coordinates,
  }));
  if (!discovery && !autoLocationRequested && mapStops.some((stop) => mapUI.hasPoint(stop.point))) {
    autoLocationRequested = true;
    locateUser();
  }
  setMapMode(Boolean(chat));
  const mapped = mapUI.render(mapStops, { route: !discovery });
  ui.mapEmpty.hidden = mapped || !mapStops.some((stop) => mapUI.hasPoint(stop.point));
  ui.mapEmpty.textContent = "Bản đồ chưa tải được. Bạn vẫn có thể mở Google Maps từ từng quán.";
  renderActive();
  renderOptions(chat);
  renderHistory(chat?.messages ?? []);
  renderTurnStatus(chat, saved);
  markSelected();
  updateControls();
}

function markSelected() {
  for (const button of ui.savedChats.querySelectorAll("button")) {
    button.setAttribute("aria-current", String(button.dataset.id === chat?.id));
  }
}

async function loadChat(id, isCurrent) {
  const { chat: saved } = await request("/" + id);
  if (!isCurrent()) return;
  showChat(saved);
  library(false);
}

async function loadList(isCurrent, offset = 0) {
  const { chats, nextOffset: next } = await request("?offset=" + offset);
  if (!isCurrent()) return;
  nextOffset = next;
  if (!offset) ui.savedChats.replaceChildren();
  const shown = new Set([...ui.savedChats.querySelectorAll("button")].map((button) => button.dataset.id));
  for (const { id, title, updated_at } of chats) {
    if (shown.has(id)) continue;
    const row = element("li");
    const button = element("button", title);
    button.type = "button";
    button.dataset.id = id;
    button.append(element("span", date.format(new Date(updated_at))));
    button.addEventListener("click", () => run((current) => loadChat(id, current)));
    row.append(button);
    ui.savedChats.append(row);
  }
  ui.emptyChats.hidden = Boolean(ui.savedChats.children.length);
  ui.btnMore.hidden = nextOffset === null;
  markSelected();
}

async function sendTurn(text, isCurrent) {
  if (!text) return;
  ui.tourLoading.hidden = false;
  let result;
  try {
    if (chat) {
      result = await request("/" + chat.id + "/turns", { request: text, revision: chat.revision });
    } else {
      if (createAttempt?.request !== text) createAttempt = { request: text, id: crypto.randomUUID() };
      result = await request("", createAttempt);
    }
  } finally {
    if (isCurrent()) ui.tourLoading.hidden = true;
  }
  if (!isCurrent()) return;
  showChat(result.chat, { saved: true });
  await loadList(isCurrent);
}

async function signIn() {
  if (!auth || signingIn) return;
  signingIn = true;
  updateControls();
  status("Đang mở đăng nhập Google…");
  try {
    const response = await fetch(config.url + "/auth/v1/settings", { headers: { apikey: config.publishableKey } });
    if (response.status === 401) throw new Error("Publishable key chưa hợp lệ với dự án Supabase này.");
    if (!response.ok) throw new Error("Chưa kết nối được Supabase Auth.");
    if ((await response.json()).external?.google === false) throw new Error("Google Sign-In chưa bật trên dự án Supabase này.");
    const draft = ui.promptInput.value.trim();
    if (draft) sessionStorage.setItem(deferredPrompt, draft);
    const requested = new URLSearchParams(location.search).get("chat");
    if (requested) sessionStorage.setItem(deferredChat, requested);
    const { error } = await auth.auth.signInWithOAuth({ provider: "google", options: { redirectTo: location.origin + "/" } });
    if (error) throw new Error("Chưa mở được đăng nhập Google. Hãy thử lại.");
  } catch (error) {
    status(error.message, true);
    signingIn = false;
    updateControls();
  }
}

function showSession(next) {
  const changed = session?.user.id !== next?.user.id;
  session = next;
  if (!changed) return;
  const requested = new URLSearchParams(location.search).get("chat") || sessionStorage.getItem(deferredChat);
  authGeneration += 1;
  signingIn = false;
  busy = false;
  ui.tourLoading.hidden = true;
  status();
  ui.signIn.hidden = Boolean(session);
  ui.signOut.hidden = ui.btnLibrary.hidden = !session;
  library(false);
  ui.savedChats.replaceChildren();
  ui.btnMore.hidden = ui.emptyChats.hidden = true;
  showChat(null);
  mapUI.setLocation(null);
  if (!session) return;

  const draft = sessionStorage.getItem(deferredPrompt);
  sessionStorage.removeItem(deferredPrompt);
  sessionStorage.removeItem(deferredChat);
  run(async (isCurrent) => {
    await loadList(isCurrent);
    if (!isCurrent()) return;
    if (requested && /^[0-9a-f-]{36}$/i.test(requested)) await loadChat(requested, isCurrent);
    if (isCurrent() && draft) ui.promptInput.value = draft;
  });
}

ui.signIn.addEventListener("click", signIn);
ui.signOut.addEventListener("click", async () => {
  const { error } = await auth.auth.signOut({ scope: "local" });
  if (error) status("Chưa đăng xuất được. Hãy thử lại.", true);
});
ui.btnLibrary.addEventListener("click", () => library(ui.libraryPanel.hidden));
ui.btnMore.addEventListener("click", () => run((current) => loadList(current, nextOffset)));
ui.btnNew.addEventListener("click", () => {
  showChat(null);
  library(false);
  status();
  ui.promptInput.focus();
});

ui.promptForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = ui.promptInput.value.trim();
  if (!text) return;
  if (!session) {
    signIn();
    return;
  }
  run((current) => sendTurn(text, current));
});
for (const example of ui.chips.querySelectorAll("[data-q]")) {
  example.addEventListener("click", () => {
    ui.promptInput.value = example.dataset.q;
    ui.promptInput.focus();
  });
}

ui.mapBack.addEventListener("click", () => setMapMode(false));
ui.sbHandle.addEventListener("click", () => ui.sidebar.classList.toggle("open"));
ui.btnEdit.addEventListener("click", () => ui.promptInput.focus());
ui.btnShare.addEventListener("click", async () => {
  if (!chat) return;
  try {
    await navigator.clipboard.writeText(location.href);
    status("Đã sao chép link mở lại lịch.");
  } catch {
    status("Bạn có thể sao chép link từ thanh địa chỉ.", true);
  }
});
ui.modeToggle.addEventListener("click", (event) => {
  const selected = event.target.closest("[data-m]");
  if (!selected) return;
  for (const node of ui.modeToggle.querySelectorAll("button")) {
    node.classList.toggle("on", node === selected);
    node.setAttribute("aria-pressed", String(node === selected));
  }
  mapUI.setMode(selected.dataset.m);
  renderActive();
  updateControls();
});
async function initialize() {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error();
    config = await response.json();
    const callback = new URL(location.href);
    auth = window.supabase.createClient(config.url, config.publishableKey, {
      auth: { flowType: "pkce", detectSessionInUrl: true },
    });
    auth.auth.onAuthStateChange((_event, next) => showSession(next));
    const { data, error } = await auth.auth.getSession();
    if (callback.searchParams.has("error") || new URLSearchParams(callback.hash.slice(1)).has("error")
        || error || (callback.searchParams.has("code") && !data.session)) {
      history.replaceState(null, "", "/");
      status("Phiên đăng nhập Google chưa hoàn tất. Hãy thử lại.", true);
    }
    updateControls();
  } catch {
    status("Chưa mở được cấu hình đăng nhập. Hãy chạy web bằng python run.py rồi tải lại.", true);
  }
}

initialize();
