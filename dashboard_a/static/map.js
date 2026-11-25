// Live map: shows each landmark as a pin with its open case count.
// Asks the server for new data every few seconds (this is called "polling").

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

// The map pictures ("tiles") come from OpenStreetMap - this part needs internet.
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

// Text shown when you click a pin.
function popupText(landmark) {
    let text = "<b>" + landmark.number + ". " + escapeHtml(landmark.name) + "</b><br>"
        + "Open cases: " + landmark.open_cases + "<br>"
        + "Area owner: " + escapeHtml(landmark.owner);
    if (landmark.hotspot) text += "<br><b style='color:" + COLOURS.hotspot + "'>HOTSPOT</b>";
    return text;
}

// Stops names with < or & from breaking the popup HTML.
function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

// ---- Draw or update the pins ----------------------------------------------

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
        map.fitBounds(bounds, { padding: [40, 40] });
        firstLoad = false;
    }
}

// ---- Ask the server for new data ------------------------------------------

async function refresh() {
    try {
        const response = await fetch(DATA_URL);
        if (!response.ok) throw new Error("HTTP " + response.status);
        const landmarks = await response.json();
        drawPins(landmarks);

        const totalOpen = landmarks.reduce((sum, l) => sum + l.open_cases, 0);
        statusText.textContent = totalOpen + " open cases · updated " + new Date().toLocaleTimeString();
        statusText.classList.remove("error");
    } catch (error) {
        // Keep showing the old pins, just warn that the update failed.
        statusText.textContent = "Can't reach server - retrying...";
        statusText.classList.add("error");
    }
}

refresh();                                    
setInterval(refresh, REFRESH_SECONDS * 1000); 
