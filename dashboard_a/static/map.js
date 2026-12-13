

// ---- Settings -------------------------------------------------------------
const DATA_URL = "/dashboard/api/map-data";
const REFRESH_SECONDS = 5;

const COLOURS = {
    hotspot: "#d93025", // red
    open: "#f29900",    // orange
    clear: "#1e8e3e",   // green
};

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

function pinColour(landmark) {
    if (landmark.hotspot) return COLOURS.hotspot;
    if (landmark.open_cases > 0) return COLOURS.open;
    return COLOURS.clear;
}

// we use dashboard b's list instead of building our own
const CASE_LIST_URL = "/dashboard-b/cases";
const CASE_PAGE_URL = "/dashboard-b/cases/";

function caseLinks(landmark) {
    let html = "";
    for (const c of landmark.open_case_list) {
        html += "<div class='case-row'><a href='" + CASE_PAGE_URL + encodeURIComponent(c.id) + "'>"
            + escapeHtml(String(c.id)) + "</a> · " + escapeHtml(c.status) + " · " + timeAgo(c.created_at) + "</div>";
    }
    if (landmark.open_cases > landmark.open_case_list.length) {
        html += "<div class='small'>+ " + (landmark.open_cases - landmark.open_case_list.length) + " more</div>";
    }
    return html;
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
    "JMB/MC": "JMB/MC (strata)",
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

function popupText(landmark) {
    const counts = landmark.status_counts;
    const owner = OWNER_NAMES[landmark.owner] || landmark.owner;

    let highestRisk = "not scored yet";
    if (landmark.highest_risk !== null) {
        highestRisk = landmark.highest_risk + "/100";
        if (landmark.highest_risk_level) highestRisk += " " + escapeHtml(landmark.highest_risk_level);
        if (landmark.highest_risk_tag) highestRisk += " (" + escapeHtml(tagName(landmark.highest_risk_tag)) + ")";
    }

    let title = "<b>" + landmark.number + ". " + escapeHtml(landmark.name) + "</b>";
    if (landmark.hotspot) title += " <span class='hotspot-tag'>🔴 HOTSPOT</span>";
    // hotspot rule (core/rules.py): 3+ cases here in the last 7 days
    const hotspotLine = landmark.hotspot
        ? "<div class='small'>" + landmark.hotspot_cases + " cases in the last 7 days</div>" : "";

    return "<div class='popup'>"
        + "<div class='popup-title'>" + title + "</div>"
        + hotspotLine
        + "<div>Area owner: " + escapeHtml(owner) + "</div>"
        + (landmark.near_drain ? "<div class='small'>Next to a drain (higher health risk)</div>" : "")
        + "<hr>"
        + "<div><b>Open cases: " + landmark.open_cases + "</b></div>"
        + "<div class='small'>New: " + counts.New + " · Assigned: " + counts.Assigned
        + " · Escalated: " + counts.Escalated + " · Returned: " + counts.Returned + "</div>"
        + caseLinks(landmark)
        + "<hr>"
        + "<div>Highest risk: " + highestRisk + "</div>"
        + "<div>Most reported: " + escapeHtml(landmark.most_reported ? tagName(landmark.most_reported) : "not tagged yet") + "</div>"
        + "<div>Last report: " + timeAgo(landmark.last_report) + "</div>"
        + "<hr>"
        + "<div>Fixed in last 30 days: " + landmark.fixed_last_30_days + "</div>"
        + "<a class='popup-link' href='" + CASE_LIST_URL + "'>See cases from every place →</a>"
        + "</div>";
}

// Stops names with < or & from breaking the popup HTML.
function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

// ---- Draw or update the pins ----------------------------------------------

// the little "1 = Block A" key in the corner, so the pin numbers make sense
function fillPlaceList(landmarks) {
    const list = document.getElementById("place-list");
    list.innerHTML = "";
    for (const landmark of landmarks) {
        const row = document.createElement("div");
        row.innerHTML = "<span class='place-num'>" + landmark.number + "</span> " + escapeHtml(landmark.name);
        list.appendChild(row);
    }
}

function drawPins(landmarks) {
    for (const landmark of landmarks) {
        const colour = pinColour(landmark);
        // Hotspots are bigger; more open cases = slightly bigger pin.
        const size = landmark.hotspot ? 20 : 12 + Math.min(landmark.open_cases, 4) * 2;

        let pin = pins[landmark.id];
        if (!pin) {
            // First time we see this landmark: make a new round pin.
            pin = L.circleMarker([landmark.lat, landmark.lng]).addTo(map);
            pin.bindPopup("");
            // Show the landmark number in the middle of the pin, always visible.
            pin.bindTooltip("", { permanent: true, direction: "center", className: "pin-label" });
            pins[landmark.id] = pin;
        }

        // Update the pin with the newest data.
        pin.setStyle({ color: "white", weight: 2, fillColor: colour, fillOpacity: 0.95 });
        pin.setRadius(size);
        pin.setTooltipContent(String(landmark.number));
        pin.setPopupContent(popupText(landmark));
    }

    // On the first load, zoom the map so every pin fits on screen.
    if (firstLoad && landmarks.length > 0) {
        const bounds = L.latLngBounds(landmarks.map(l => [l.lat, l.lng]));
        // extra room on the left so no pin hides under the legend box (bottom-left corner)
        map.fitBounds(bounds, { paddingTopLeft: [260, 40], paddingBottomRight: [40, 40] });
        firstLoad = false;
        fillPlaceList(landmarks);
    }
}

// ---- Ask the server for new data 

async function refresh() {
    try {
        const response = await fetch(DATA_URL);
        if (!response.ok) throw new Error("HTTP " + response.status);
        const landmarks = await response.json();
        drawPins(landmarks);

        const totalOpen = landmarks.reduce((sum, l) => sum + l.open_cases, 0);
        statusText.textContent = totalOpen + " open cases · updated " + new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        statusText.classList.remove("error");
    } catch (error) {
        // Keep showing the old pins, just warn that the update failed.
        statusText.textContent = "Can't reach server - retrying...";
        statusText.classList.add("error");
    }
}

refresh();                                    
setInterval(refresh, REFRESH_SECONDS * 1000); 
