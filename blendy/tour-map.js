"use strict";

window.foodtourMap = (() => {
  const center = [21.028, 105.848];
  const colors = ["#F5C542", "#F2894B", "#E0603F", "#9BBE59"];
  const localToken = (localStorage.getItem("mapbox_token") || window.MAPBOX_TOKEN_LOCAL || "").trim();
  const token = localToken.startsWith("pk.") ? localToken : "";
  let map;
  let mapbox = false;
  let styleReady = false;
  let layer;
  let leafletRoute;
  let pins = new Map();
  let routeRequest;
  let userPoint;
  let stops = [];
  let drawTripRoute = true;
  let mode = "walk";

  const lngLat = ([lat, lng]) => [lng, lat];
  const hasPoint = (point) => Array.isArray(point) && point.length === 2 &&
    point.every(Number.isFinite) && Math.abs(point[0]) <= 90 && Math.abs(point[1]) <= 180;

  function start() {
    if (map) return true;
    if (token && window.mapboxgl) {
      try {
        mapboxgl.accessToken = token;
        map = new mapboxgl.Map({
          container: "map", center: lngLat(center), zoom: 13,
          style: {
            version: 8,
            sources: {
              imagery: {
                type: "raster", tileSize: 256, maxzoom: 19, attribution: "Imagery © Esri, Maxar",
                tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
              },
            },
            layers: [{ id: "imagery", type: "raster", source: "imagery" }],
          },
        });
        mapbox = true;
        map.addControl(new mapboxgl.NavigationControl({ showCompass: false }), "bottom-left");
        map.on("load", () => {
          styleReady = true;
          drawRoute();
        });
        return true;
      } catch {
        map?.remove();
        map = undefined;
        mapbox = false;
      }
    }
    if (!window.L) return false;
    map = L.map("map", { zoomControl: false }).setView(center, 13);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      // Identify this site to OSM without sending the saved chat URL.
      referrerPolicy: "strict-origin",
      attribution: '© <a href="https://www.openstreetmap.org/copyright" rel="noreferrer">OpenStreetMap</a> contributors',
    }).addTo(map);
    layer = L.layerGroup().addTo(map);
    return true;
  }

  function mapboxRoute(geometry) {
    const data = { type: "FeatureCollection", features: geometry ? [{ type: "Feature", geometry }] : [] };
    if (map.getSource("route")) {
      map.getSource("route").setData(data);
      return;
    }
    map.addSource("route", { type: "geojson", data });
    map.addLayer({
      id: "route", type: "line", source: "route",
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": "#FFDA66", "line-width": 4 },
    });
  }

  async function drawRoute() {
    routeRequest?.abort();
    if (!mapbox || !styleReady) return;
    const points = drawTripRoute && stops.every((stop) => hasPoint(stop.point))
      ? [...(userPoint && stops.length ? [userPoint] : []), ...stops.map((stop) => stop.point)].map(lngLat) : [];
    mapboxRoute(points.length > 1 ? { type: "LineString", coordinates: points } : null);
    if (points.length < 2) return;
    const request = new AbortController();
    routeRequest = request;
    const profile = mode === "drive" ? "driving-traffic" : "walking";
    const query = new URLSearchParams({ overview: "full", geometries: "geojson", access_token: token });
    try {
      const response = await fetch(`https://api.mapbox.com/directions/v5/mapbox/${profile}/${points.join(";")}?${query}`,
        { signal: request.signal });
      const route = (await response.json()).routes?.[0]?.geometry;
      if (!request.signal.aborted && response.ok && route?.type === "LineString") mapboxRoute(route);
    } catch {
      // The map keeps its reference line if Directions is unavailable.
    }
  }

  function drawPin(stop) {
    const popup = document.createElement("span");
    popup.textContent = stop.label;
    const icon = document.createElement("div");
    icon.className = stop.number ? "mk" : "user-mk";
    if (stop.number) {
      icon.textContent = stop.number;
      icon.style.setProperty("--c", colors[(stop.number - 1) % colors.length]);
    }
    const pin = mapbox
      ? new mapboxgl.Marker(icon).setLngLat(lngLat(stop.point))
        .setPopup(new mapboxgl.Popup({ offset: 20 }).setDOMContent(popup)).addTo(map)
      : L.marker(stop.point, { icon: L.divIcon({ className: "", html: icon, iconSize: [34, 34], iconAnchor: [17, 17] }) })
        .bindPopup(popup).addTo(layer);
    pins.set(stop.number, pin);
  }

  function render(nextStops, { route = true } = {}) {
    stops = nextStops;
    drawTripRoute = route;
    const mapped = stops.filter((stop) => hasPoint(stop.point));
    if (!map && !mapped.length) return false;
    if (!start()) return false;
    if (mapbox) {
      for (const pin of pins.values()) pin.remove();
    } else {
      layer.clearLayers();
    }
    pins = new Map();
    for (const stop of mapped) drawPin(stop);
    if (route && userPoint && mapped.length) drawPin({ number: 0, label: "Vị trí của bạn", point: userPoint });
    const points = mapped.map((stop) => stop.point);
    if (route && userPoint && mapped.length) points.unshift(userPoint);
    if (mapbox) {
      map.resize();
      if (points.length) {
        const bounds = new mapboxgl.LngLatBounds();
        for (const point of points) bounds.extend(lngLat(point));
        map.fitBounds(bounds, { padding: 65, maxZoom: 16, duration: 0 });
      }
      drawRoute();
    } else {
      map.invalidateSize();
      leafletRoute = undefined;
      if (route && points.length > 1 && mapped.length === stops.length) {
        leafletRoute = L.polyline(points, {
          color: mode === "drive" ? "#67B7FF" : "#FFDA66",
          dashArray: mode === "drive" ? null : "6 7",
          weight: 4,
        }).addTo(layer);
      }
      if (points.length) map.fitBounds(points, { padding: [50, 50], maxZoom: 16 });
    }
    return mapped.length > 0;
  }

  function focus(number) {
    const stop = stops.find((item) => item.number === number);
    const pin = pins.get(number);
    if (!pin || !stop) return;
    if (mapbox) {
      map.flyTo({ center: lngLat(stop.point), zoom: 16 });
      if (!pin.getPopup().isOpen()) pin.togglePopup();
    } else {
      map.setView(stop.point, 16);
      pin.openPopup();
    }
  }

  function mapsLink(points) {
    if (!points.length || !points.every(hasPoint)) return "";
    const url = new URL("https://www.google.com/maps/dir/");
    url.searchParams.set("api", "1");
    url.searchParams.set("travelmode", mode === "drive" ? "driving" : "walking");
    url.searchParams.set("destination", points.at(-1).join(","));
    if (userPoint) url.searchParams.set("origin", userPoint.join(","));
    const waypoints = points.slice(0, -1);
    if (waypoints.length) url.searchParams.set("waypoints", waypoints.map((point) => point.join(",")).join("|"));
    return url.toString();
  }

  function setMode(next) {
    if (mode === next) return;
    mode = next;
    if (mapbox) drawRoute();
    else if (leafletRoute) {
      leafletRoute.setStyle({ color: mode === "drive" ? "#67B7FF" : "#FFDA66", dashArray: mode === "drive" ? null : "6 7" });
    }
  }

  function setLocation(point) {
    userPoint = point;
    render(stops, { route: drawTripRoute });
  }

  return { render, focus, mapsLink, setMode, setLocation, hasPoint, getMode: () => mode };
})();
