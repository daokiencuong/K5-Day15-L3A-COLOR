"use strict";

(() => {
  const dialog = ui.nearby;
  const decimal = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
  let position = null;
  let pending = null;
  let locating = 0;

  function notice(message, error = false) {
    ui.nearbyStatus.textContent = message;
    ui.nearbyStatus.dataset.error = String(error);
  }

  function clearResults() {
    pending?.abort();
    pending = null;
    ui.nearbySearch.disabled = false;
    ui.nearbyResults.replaceChildren();
    ui.nearbyResults.removeAttribute("aria-busy");
  }

  function card(venue) {
    const details = element("details", null, "nearby-card");
    const heading = element("summary");
    const distance = venue.distance_m < 1000
      ? decimal.format(venue.distance_m) + " m"
      : decimal.format(venue.distance_m / 1000) + " km";
    heading.append(element("span", distance, "nearby-distance"), element("strong", venue.name));
    const info = element("div", null, "nearby-details");
    const rating = venue.rating == null ? "" : decimal.format(venue.rating) + " sao";
    const reviews = venue.review_count == null ? "" : decimal.format(venue.review_count) + " lượt đánh giá";
    const reviewInfo = [rating, reviews].filter(Boolean).join(" · ");
    const price = prices(venue.price_range_vnd) || "Chưa có giá";
    const hours = venue.hours?.join("–") || "Chưa có giờ mở cửa";
    const directions = new URL("https://www.google.com/maps/dir/");
    directions.searchParams.set("api", "1");
    directions.searchParams.set("destination", venue.coordinates.join(","));
    const go = link("Chỉ đường trên Google Maps", directions.toString());
    go.className = "chip nearby-directions";
    if (venue.category) info.append(element("p", venue.category));
    info.append(element("p", venue.address || "Chưa có địa chỉ chi tiết"));
    if (reviewInfo) info.append(element("p", reviewInfo));
    info.append(element("p", [price, hours, venue.days].filter(Boolean).join(" · ")), go);
    details.append(heading, info);
    return details;
  }

  async function search() {
    clearResults();
    const controller = new AbortController();
    pending = controller;
    ui.nearbySearch.disabled = true;
    ui.nearbyResults.setAttribute("aria-busy", "true");
    notice("Đang tìm quán…");
    try {
      const response = await fetch("/api/venues/nearby", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin: position ?? ui.nearbyOrigin.value.trim(),
          keyword: ui.nearbyKeyword.value.trim(),
          radius_m: Number(ui.nearbyRadius.value),
        }),
        signal: controller.signal,
      });
      const result = await response.json();
      if (pending !== controller) return;
      if (!response.ok) throw new Error(result.error || "Chưa tìm được quán. Bạn thử lại nhé.");
      if (!result.total) {
        notice("Chưa thấy quán phù hợp quanh " + result.center + ". Thử đổi từ khóa hoặc tăng bán kính.");
        return;
      }
      const count = result.venues.length === result.total ? result.total : result.venues.length + "/" + result.total;
      notice(count + " quán quanh " + result.center + " · Khoảng cách đường chim bay");
      ui.nearbyResults.append(...result.venues.map(card));
    } catch (error) {
      if (pending === controller) notice(error instanceof TypeError ? "Chưa kết nối được. Bạn thử lại nhé." : error.message, true);
    } finally {
      if (pending === controller) {
        pending = null;
        ui.nearbySearch.disabled = false;
        ui.nearbyResults.removeAttribute("aria-busy");
      }
    }
  }

  ui.openNearby.addEventListener("click", () => {
    dialog.showModal();
    if (ui.nearbyForm.checkValidity()) search();
  });
  ui.closeNearby.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    locating += 1;
    ui.nearbyLocation.disabled = false;
    clearResults();
    notice("");
    window.__resetIdle?.();
  });
  ui.nearbyForm.addEventListener("submit", event => {
    event.preventDefault();
    search();
  });
  ui.nearbyForm.addEventListener("input", event => {
    if (event.target === ui.nearbyOrigin) {
      position = null;
      locating += 1;
      ui.nearbyLocation.disabled = false;
    }
    clearResults();
    notice("");
  });
  ui.nearbyLocation.addEventListener("click", () => {
    if (!navigator.geolocation) {
      notice("Trình duyệt chưa hỗ trợ định vị. Bạn có thể nhập điểm tìm kiếm.", true);
      return;
    }
    const attempt = ++locating;
    ui.nearbyLocation.disabled = true;
    clearResults();
    notice("Đang lấy vị trí…");
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      if (attempt !== locating || !dialog.open) return;
      ui.nearbyLocation.disabled = false;
      position = [coords.latitude, coords.longitude];
      ui.nearbyOrigin.value = "Vị trí hiện tại";
      search();
    }, () => {
      if (attempt !== locating || !dialog.open) return;
      ui.nearbyLocation.disabled = false;
      notice("Chưa lấy được vị trí. Bạn có thể nhập điểm tìm kiếm.", true);
    }, { timeout: 8000 });
  });
})();
