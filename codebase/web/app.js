"use strict";

const ui = Object.fromEntries(
  [...document.querySelectorAll("[id]")].map((element) => [element.id, element]),
);
const money = new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" });
const date = new Intl.DateTimeFormat("vi-VN", { timeZone: "Asia/Ho_Chi_Minh", dateStyle: "short" });
const meals = { breakfast: "Bữa sáng", lunch: "Bữa trưa", snack: "Bữa nhẹ", dinner: "Bữa tối" };
const traffic = { clear: "đường thông", congested: "tắc đường", unknown: "chưa có dữ liệu giao thông" };
const weather = { dry: "khô ráo", rain: "có mưa", unknown: "chưa có dữ liệu thời tiết" };
const outcomes = {
  lich_hop_le: "Đã xếp lịch theo danh mục mẫu.",
  lich_tham_khao: "Đã xếp lịch tham khảo.",
  can_lam_ro: "Cần thêm thông tin để xếp lịch.",
  thieu_du_lieu: "Dữ liệu hiện tại chưa đủ để xếp lịch.",
  khong_kha_thi: "Chưa tìm được lịch phù hợp.",
  khong_tim_duoc_lich_tham_khao: "Chưa tìm được lịch tham khảo phù hợp.",
  tu_choi: "Yêu cầu nằm ngoài phạm vi foodtour.",
};

let client;
let session;
let authGeneration = 0;
let record;
let busy = false;
let nextOffset;
let createAttempt;
let hasCatalog = false;

function status(message = "", error = false) {
  ui.status.textContent = message;
  ui.status.dataset.error = String(error);
  ui.status.hidden = !message;
}

function updateControls() {
  for (const id of ["new-plan", "refresh", "more", "submit-request", "request"]) {
    ui[id].disabled = busy;
  }
  for (const button of ui["saved-plans"].querySelectorAll("button")) {
    button.disabled = busy;
  }
  for (const button of ui["plan-options"].querySelectorAll("button")) {
    button.disabled = busy;
  }
}

async function run(task) {
  if (busy) return;
  const generation = authGeneration;
  const isCurrent = () => generation === authGeneration;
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

async function api(path, method = "GET", body) {
  const response = await fetch("/api/chats" + path, {
    method,
    headers: {
      Authorization: "Bearer " + session.access_token,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Chưa xử lý được yêu cầu.");
  return result;
}

function textElement(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function priceText(range, price) {
  if (Array.isArray(range)) {
    const [low, high] = range;
    return low === high ? money.format(low) : `${money.format(low)}–${money.format(high)}`;
  }
  return price == null ? "" : money.format(price);
}

function renderPlan(container, plan) {
  container.replaceChildren();
  if (!plan) return;
  const list = document.createElement("ul");
  list.className = "meals";
  const completed = plan.completed_meals ?? [];
  for (const meal of [...completed, ...plan.itinerary]) {
    const row = document.createElement("li");
    const time = `${meal.start_time}–${meal.end_time}`;
    const mealLabel = [meals[meal.meal_slot], time, completed.includes(meal) && "Đã ăn"].filter(Boolean);
    row.append(
      textElement("span", mealLabel.join(" · "), "muted"),
      textElement("strong", [meal.dish, meal.venue].filter(Boolean).join(" · ")),
    );
    if (meal.address) row.append(textElement("span", meal.address, "muted"));
    const stars = meal.rating == null ? "Chưa có điểm đánh giá" : `${meal.rating} sao`;
    const reviews = meal.review_count == null ? "" : ` (${meal.review_count} lượt)`;
    const price = priceText(meal.price_range_vnd, meal.price_vnd);
    row.append(textElement("span", [price, stars + reviews].filter(Boolean).join(" · "), "muted"));
    const duration = meal.walk_estimate_min ?? meal.travel_from_previous_min;
    if (duration > 0) {
      const transport = plan.travel_mode === "motorbike" ? "Xe máy" : "Đi bộ";
      const estimate = meal.walk_estimate_min != null ? " khoảng" : "";
      const leg = `${transport} lúc ${meal.leg_departure_time} ·${estimate} ${duration} phút`;
      const conditions = [leg, traffic[meal.traffic_status], weather[meal.rain_status]].filter(Boolean);
      row.append(textElement("span", conditions.join(" · "), "muted"));
    }
    list.append(row);
  }
  const total = priceText(plan.total_price_range_vnd, plan.total_price_vnd);
  if (total) container.append(textElement("p", "Tiền món " + total, "summary"));
  if (plan.status === "lich_hop_le") container.append(textElement("p", "Lịch từ danh mục mẫu.", "muted"));
  container.append(list);
}

function commandButton(command, secondary = false) {
  const button = textElement("button", command, secondary ? "secondary" : "");
  button.type = "button";
  button.addEventListener("click", () => run((current) => sendTurn(command, current)));
  return button;
}

function suggestionText({ field, from, to }) {
  const labels = {
    budget_vnd: ["Ngân sách", (value) => money.format(value)],
    radius_m: ["Bán kính", (value) => value + " m"],
    max_travel_leg_min: ["Giới hạn mỗi chặng", (value) => value + " phút"],
    end_time: ["Giờ kết thúc", String],
  };
  const [label, format] = labels[field] ?? ["Điều kiện", String];
  return `${label} từ ${format(from)} lên ${format(to)}.`;
}

function renderOptions(chat) {
  ui["plan-options"].replaceChildren();
  for (const { number, plan } of chat?.options ?? []) {
    const section = document.createElement("section");
    section.className = "card preview";
    const summary = document.createElement("div");
    renderPlan(summary, plan);
    section.append(textElement("h2", "Phương án đề xuất"), summary, commandButton("Chọn lịch " + number));
    ui["plan-options"].append(section);
  }
  if (chat?.suggestion) {
    const section = document.createElement("section");
    section.className = "card preview";
    section.append(textElement("h2", "Gợi ý nới điều kiện"), textElement("p", suggestionText(chat.suggestion)),
      commandButton("Áp dụng gợi ý"));
    ui["plan-options"].append(section);
  }
  if (chat?.options?.length || chat?.suggestion) {
    ui["plan-options"].append(commandButton(chat.active ? "Giữ lịch cũ" : "Hủy đề xuất", true));
  }
}

function replyText(content) {
  try {
    const reply = JSON.parse(content);
    const heading = reply.message ?? (reply.trip_state === "de_xuat" ? "Đã xếp phương án đề xuất." : outcomes[reply.status]);
    return [heading, ...(reply.next_steps ?? [])].filter(Boolean).join(" ") || content;
  } catch {
    return content;
  }
}

function renderHistory(messages) {
  ui.history.replaceChildren();
  ui["history-card"].hidden = !messages.length;
  for (const { role, content } of messages) {
    const row = document.createElement("li");
    const user = role === "user";
    row.append(textElement("strong", user ? "Bạn" : "Foodtour"), textElement("p", user ? content : replyText(content)));
    ui.history.append(row);
  }
}

function showRecord(next) {
  record = next;
  createAttempt = undefined;
  ui["editor-title"].textContent = record ? "Tiếp tục lịch foodtour" : "Lên lịch foodtour";
  ui.request.value = "";
  const example = hasCatalog
    ? "Quán thật: Ngày 28/11/2026, xếp ba bữa ở Hà Nội, ngân sách 350.000 đồng."
    : "Lập lịch ăn ở Hà Nội ngày 28/11/2026, ngân sách 200k và đi bộ.";
  ui.request.placeholder = record?.active?.status === "lich_tham_khao" ? "Ví dụ: Đổi bữa trưa hoặc Thêm bữa nhẹ." : example;
  ui.results.hidden = !record?.active && !record?.options?.length && !record?.suggestion;
  ui["saved-card"].hidden = !record?.active;
  renderPlan(ui["saved-plan"], record?.active);
  renderOptions(record);
  renderHistory(record?.messages ?? []);
  markSelected();
  updateControls();
}

function markSelected() {
  for (const button of ui["saved-plans"].querySelectorAll("button")) {
    button.setAttribute("aria-current", String(button.dataset.id === record?.id));
  }
}

async function loadList(isCurrent, offset = 0) {
  const { chats, nextOffset: next } = await api("?offset=" + offset);
  if (!isCurrent()) return;
  nextOffset = next;
  if (!offset) ui["saved-plans"].replaceChildren();
  const rendered = new Set([...ui["saved-plans"].querySelectorAll("button")].map((button) => button.dataset.id));
  for (const { id, title, updated_at } of chats) {
    if (rendered.has(id)) continue;
    const button = textElement("button", title);
    button.type = "button";
    button.dataset.id = id;
    button.append(textElement("span", "Cập nhật " + date.format(new Date(updated_at))));
    button.addEventListener("click", () => run(async (current) => {
      const { chat } = await api("/" + id);
      if (current()) showRecord(chat);
    }));
    const item = document.createElement("li");
    item.append(button);
    ui["saved-plans"].append(item);
  }
  ui.empty.hidden = Boolean(ui["saved-plans"].children.length);
  ui.more.hidden = nextOffset === null;
  markSelected();
}

function showSession(next) {
  const changed = session?.user.id !== next?.user.id;
  session = next;
  if (!changed) return;
  authGeneration += 1;
  busy = false;
  status();
  ui.account.hidden = !session;
  ui["sign-in-panel"].hidden = Boolean(session);
  ui.workspace.hidden = !session;
  ui.email.textContent = session?.user.email ?? "";
  ui["saved-plans"].replaceChildren();
  ui.empty.hidden = ui.more.hidden = true;
  showRecord(null);
  if (session) run(loadList);
}

ui["sign-in"].addEventListener("click", async () => {
  ui["sign-in"].disabled = true;
  status();
  try {
    const { error } = await client.auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: location.origin + "/" },
    });
    if (error) throw error;
  } catch {
    status("Chưa mở được đăng nhập Google. Hãy thử lại.", true);
    ui["sign-in"].disabled = false;
  }
});

ui["sign-out"].addEventListener("click", async () => {
  ui["sign-out"].disabled = true;
  try {
    const { error } = await client.auth.signOut({ scope: "local" });
    if (error) throw error;
  } catch {
    status("Chưa đăng xuất được. Hãy thử lại.", true);
  } finally {
    ui["sign-out"].disabled = false;
  }
});

ui["new-plan"].addEventListener("click", () => {
  status();
  showRecord(null);
  ui.request.focus();
});
ui.refresh.addEventListener("click", () => run(loadList));
ui.more.addEventListener("click", () => run((current) => loadList(current, nextOffset)));
async function sendTurn(request, current) {
  if (!request) return;
  status("Đang xử lý yêu cầu…");
  let saved;
  if (record) {
    saved = await api("/" + record.id + "/turns", "POST", { request, revision: record.revision });
  } else {
    if (createAttempt?.request !== request) createAttempt = { request, id: crypto.randomUUID() };
    saved = await api("", "POST", createAttempt);
  }
  if (!current()) return;
  showRecord(saved.chat);
  status("Đã lưu cuộc trò chuyện.");
  await loadList(current);
}

ui.editor.addEventListener("submit", (event) => {
  event.preventDefault();
  run((current) => sendTurn(ui.request.value.trim(), current));
});

async function start() {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error();
    const config = await response.json();
    hasCatalog = config.hasCatalog;
    const callback = new URL(location.href);
    const callbackFailed = callback.searchParams.has("error") ||
      new URLSearchParams(callback.hash.slice(1)).has("error");
    client = window.supabase.createClient(config.url, config.publishableKey, {
      auth: { flowType: "pkce", detectSessionInUrl: true },
    });
    client.auth.onAuthStateChange((_event, next) => showSession(next));
    const { data, error } = await client.auth.getSession();
    if (callbackFailed || error || (callback.searchParams.has("code") && !data.session)) {
      history.replaceState(null, "", "/");
      status("Phiên đăng nhập Google chưa hoàn tất. Hãy thử lại.", true);
    }
    ui["sign-in"].disabled = false;
  } catch {
    status("Chưa khởi tạo được đăng nhập Google. Hãy kiểm tra kết nối rồi tải lại trang.", true);
  }
}

start();
