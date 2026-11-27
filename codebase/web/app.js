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
  can_lam_ro: "Cần thêm thông tin để xếp lịch.",
  thieu_du_lieu: "Dữ liệu hiện tại chưa đủ để xếp lịch.",
  khong_kha_thi: "Chưa tìm được lịch phù hợp.",
  tu_choi: "Yêu cầu nằm ngoài phạm vi foodtour.",
};

let client;
let session;
let authGeneration = 0;
let record;
let busy = false;
let nextOffset;
let createAttempt;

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
  ui.commit.disabled = busy || ui.request.value.trim() !== record?.pending?.request_text;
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
  const response = await fetch("/api/itineraries" + path, {
    method,
    headers: {
      Authorization: "Bearer " + session.access_token,
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const result = await response.json();
  if (response.status === 422) {
    const { status: outcome, next_steps: steps } = result.plan;
    throw new Error([outcomes[outcome], ...steps].join(" "));
  }
  if (!response.ok) throw new Error(result.error || "Chưa xử lý được yêu cầu.");
  return result;
}

function textElement(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}

function renderPlan(container, plan) {
  container.replaceChildren();
  if (!plan) return;
  const list = document.createElement("ul");
  list.className = "meals";
  for (const meal of plan.itinerary) {
    const row = document.createElement("li");
    row.append(
      textElement("span", `${meals[meal.meal_slot]} · ${meal.start_time}–${meal.end_time}`, "muted"),
      textElement("strong", `${meal.dish} · ${meal.venue}`),
    );
    const stars = meal.rating == null ? "Chưa có điểm đánh giá" : `${meal.rating} sao`;
    const reviews = meal.review_count == null ? "" : ` (${meal.review_count} lượt)`;
    row.append(textElement("span", `${money.format(meal.price_vnd)} · ${stars}${reviews}`, "muted"));
    if (meal.travel_from_previous_min > 0) {
      const transport = plan.travel_mode === "motorbike" ? "Xe máy" : "Đi bộ";
      const leg = `${transport} lúc ${meal.leg_departure_time} · ${meal.travel_from_previous_min} phút`;
      const conditions = [leg, traffic[meal.traffic_status], weather[meal.rain_status]].filter(Boolean);
      row.append(textElement("span", conditions.join(" · "), "muted"));
    }
    list.append(row);
  }
  container.append(textElement("p", "Tiền món " + money.format(plan.total_price_vnd), "summary"), list);
}

function showRecord(next) {
  record = next;
  createAttempt = undefined;
  ui["editor-title"].textContent = record ? "Sửa yêu cầu" : "Lên lịch foodtour";
  ui.request.value = record?.pending?.request_text ?? record?.request_text ?? "";
  ui["submit-request"].textContent = record ? "Xem trước bản sửa" : "Tạo và lưu lịch";
  ui.results.hidden = !record;
  ui["saved-card"].hidden = !record;
  ui["preview-card"].hidden = !record?.pending;
  renderPlan(ui["saved-plan"], record?.plan);
  renderPlan(ui["preview-plan"], record?.pending?.plan);
  markSelected();
  updateControls();
}

function markSelected() {
  for (const button of ui["saved-plans"].querySelectorAll("button")) {
    button.setAttribute("aria-current", String(button.dataset.id === record?.id));
  }
}

async function loadList(isCurrent, offset = 0) {
  const { itineraries, nextOffset: next } = await api("?offset=" + offset);
  if (!isCurrent()) return;
  nextOffset = next;
  if (!offset) ui["saved-plans"].replaceChildren();
  const rendered = new Set([...ui["saved-plans"].querySelectorAll("button")].map((button) => button.dataset.id));
  for (const { id, request_text, updated_at } of itineraries) {
    if (rendered.has(id)) continue;
    const label = request_text.length > 84 ? request_text.slice(0, 84) + "…" : request_text;
    const button = textElement("button", label);
    button.type = "button";
    button.dataset.id = id;
    button.append(textElement("span", "Cập nhật " + date.format(new Date(updated_at))));
    button.addEventListener("click", () => run(async (current) => {
      const { itinerary } = await api("/" + id);
      if (current()) showRecord(itinerary);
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
ui.request.addEventListener("input", updateControls);

ui.editor.addEventListener("submit", (event) => {
  event.preventDefault();
  run(async (current) => {
    const request = ui.request.value.trim();
    if (record) {
      status("Đang xếp lại lịch…");
      const { itinerary } = await api("/" + record.id + "/preview", "POST", { request, version: record.version });
      if (!current()) return;
      showRecord(itinerary);
      status("Bản xem trước đã sẵn sàng. Hãy xem lại trước khi lưu.");
      return;
    }
    if (createAttempt?.request !== request) createAttempt = { request, id: crypto.randomUUID() };
    status("Đang xếp và lưu lịch…");
    const { itinerary } = await api("", "POST", createAttempt);
    if (!current()) return;
    showRecord(itinerary);
    status("Đã lưu lịch vào Lịch của tôi.");
    await loadList(current);
  });
});

ui.commit.addEventListener("click", () => run(async (current) => {
  status("Đang lưu bản sửa…");
  const { itinerary } = await api("/" + record.id, "PATCH", { version: record.version });
  if (!current()) return;
  showRecord(itinerary);
  status("Đã lưu bản sửa.");
  await loadList(current);
}));

async function start() {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error();
    const config = await response.json();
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
