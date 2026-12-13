// Live map (Dashboard A, Goyu). Redrawn for the new look by the tech lead:
// numbered pins like painted block numbers, a hazard-tape ring for hotspots,
// and a list of places beside the map.

// ---- Settings -------------------------------------------------------------
const DATA_URL = "/dashboard/api/map-data";
const REFRESH_SECONDS = 5;

// we use dashboard b's pages instead of building our own
const CASE_LIST_URL = "/dashboard-b/cases";
const CASE_PAGE_URL = "/dashboard-b/cases/";

// ---- Make the map ---------------------------------------------------------
// Start roughly over Desa Mentari; we zoom to fit the pins after the first load.
const map = L.map("map").setView([3.0796, 101.6175], 17);

// The attribution line is required by OpenStreetMap's rules.
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
}).addTo(map);

// One pin per landmark, kept here so we can update pins instead of re-making them.
// Example: { 3: <pin for landmark 3> }
const pins = {};
let firstLoad = true;

const statusText = document.getElementById("status");

// ---- Helpers --------------------------------------------------------------

function pinState(landmark) {
    if (landmark.hotspot) return "hotspot";
    if (landmark.open_cases > 0) return "open";
    return "clear";
}

const TAG_NAMES = {
    drain_blockage: "Drain blockage",
    illegal_dumping: "Illegal dumping",
    bulky_waste: "Bulky waste",
    overflowing_bin: "Overflowing bin",
    littering: "Littering",
    not_rubbish: "Not rubbish",
};

function tagName(tag) {
    return TAG_NAMES[tag] || tag;
}

const OWNER_NAMES = {
    "JMB/MC": "the JMB/MC (strata)",
    "MBPJ": "MBPJ (council)",
};

function timeAgo(isoText) {
    if (!isoText) return "no reports yet";
    const minutes = Math.floor((Date.now() - new Date(isoText).getTime()) / 60000);
    if (minutes < 1) return "just now";
    if (minutes < 60) return minutes + " min ago";
    const hours = Math.floor(minutes / 60);
    if (hours < 24) return hours + (hours === 1 ? " hour ago" : " hours ago");
    const days = Math.floor(hours / 24);
    return days + (days === 1 ? " day ago" : " days ago");
}

// Stops names with < or & from breaking the popup HTML.
function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

function pinHtml(landmark) {
    return "<span class='pin " + pinState(landmark) + "'>" + landmark.number + "</span>";
}

function placeFacts(landmark) {
    if (landmark.hotspot) return landmark.hotspot_cases + " cases this week, " + landmark.open_cases + " open";
    if (landmark.open_cases === 1) return "1 open case";
    if (landmark.open_cases > 1) return landmark.open_cases + " open cases";
    return "Nothing open";
}

function popupText(landmark) {
    const owner = OWNER_NAMES[landmark.owner] || landmark.owner;
    let html = "<div class='pop'>"
        + "<div class='pop-head'>" + pinHtml(landmark) + "<b>" + escapeHtml(landmark.name) + "</b></div>";

    // hotspot rule (core/rules.py): 3+ cases here in the last 7 days
    if (landmark.hotspot) {
        html += "<p class='pop-tape'>Hotspot: " + landmark.hotspot_cases + " cases in the last 7 days</p>";
    }
    html += "<p class='pop-meta'>Cleaned by " + escapeHtml(owner) + "."
        + (landmark.near_drain ? " Next to a drain, so rubbish here is a bigger health risk." : "")
        + " Last report " + timeAgo(landmark.last_report) + ".</p>";

    const risk = landmark.highest_risk === null ? "-" : landmark.highest_risk;
    html += "<dl class='pop-figs'>"
        + "<div><dt>Open cases</dt><dd>" + landmark.open_cases + "</dd></div>"
        + "<div><dt>Highest risk</dt><dd>" + risk + "</dd></div>"
        + "<div><dt>Cleared, 30 days</dt><dd>" + landmark.fixed_last_30_days + "</dd></div>"
        + "</dl>";

    if (landmark.open_case_list.length) {
        html += "<ul class='pop-cases'>";
        for (const c of landmark.open_case_list) {
            html += "<li><a href='" + CASE_PAGE_URL + encodeURIComponent(c.id) + "'>" + escapeHtml(String(c.id)) + "</a>"
                + "<span class='tag tag-" + escapeHtml(c.status) + "'>" + escapeHtml(c.status) + "</span>"
                + "<span class='ago'>" + timeAgo(c.created_at) + "</span></li>";
        }
        html += "</ul>";
    }
    if (landmark.most_reported) {
        html += "<p class='pop-meta'>Most reported here: " + escapeHtml(tagName(landmark.most_reported)) + "</p>";
    }
    html += "<p><a class='pop-link' href='" + CASE_LIST_URL + "?place=" + landmark.id + "'>Open this place's cases</a></p></div>";
    return html;
}

// ---- Draw or update the pins ----------------------------------------------

function fillPlaceList(landmarks) {
    const list = document.getElementById("place-list");
    list.innerHTML = "";
    for (const landmark of landmarks) {
        const item = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.innerHTML = pinHtml(landmark)
            + "<span><span class='name'>" + escapeHtml(landmark.name) + "</span>"
            + "<span class='facts'>" + escapeHtml(placeFacts(landmark)) + "</span></span>";
        button.addEventListener("click", () => {
            map.setView([landmark.lat, landmark.lng], Math.max(map.getZoom(), 17));
            pins[landmark.id].openPopup();
        });
        item.appendChild(button);
        list.appendChild(item);
    }
}

function drawPins(landmarks) {
    for (const landmark of landmarks) {
        const size = landmark.hotspot ? 46 : 36;
        const icon = L.divIcon({
            className: "pin-wrap",
            html: pinHtml(landmark),
            iconSize: [size, size],
            iconAnchor: [size / 2, size / 2],
            popupAnchor: [0, -size / 2],
        });

        let pin = pins[landmark.id];
        if (!pin) {
            // First time we see this landmark: make a new pin.
            pin = L.marker([landmark.lat, landmark.lng], {
                icon: icon,
                title: landmark.number + ". " + landmark.name,
                riseOnHover: true,
            }).addTo(map);
            pin.bindPopup("");
            pins[landmark.id] = pin;
        } else if (pin.lastState !== pinState(landmark) + landmark.hotspot) {
            pin.setIcon(icon);
        }
        pin.lastState = pinState(landmark) + landmark.hotspot;
        if (!pin.isPopupOpen()) pin.setPopupContent(popupText(landmark));
    }

    // On the first load, zoom the map so every pin fits on screen.
    if (firstLoad && landmarks.length > 0) {
        const bounds = L.latLngBounds(landmarks.map(l => [l.lat, l.lng]));
        map.fitBounds(bounds, { padding: [60, 60] });
        firstLoad = false;
    }
    fillPlaceList(landmarks);
}

// ---- Ask the server for new data ------------------------------------------

async function refresh() {
    try {
        const response = await fetch(DATA_URL);
        if (!response.ok) throw new Error("HTTP " + response.status);
        const landmarks = await response.json();
        drawPins(landmarks);

        const totalOpen = landmarks.reduce((sum, l) => sum + l.open_cases, 0);
        const hotspots = landmarks.filter((l) => l.hotspot).length;
        statusText.textContent = totalOpen + " open cases at " + landmarks.length + " places"
            + (hotspots ? ", " + hotspots + (hotspots === 1 ? " hotspot" : " hotspots") : "")
            + ". Updated " + new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) + ".";
        statusText.classList.remove("error");
    } catch (error) {
        // Keep showing the old pins, just warn that the update failed.
        statusText.textContent = "Can't reach the app. Trying again every 5 seconds.";
        statusText.classList.add("error");
    }
}

refresh();
setInterval(refresh, REFRESH_SECONDS * 1000);
