import streamlit as st
import streamlit.components.v1 as components
from streamlit_js_eval import streamlit_js_eval
import json
from analytics import show_analytics

from datetime import datetime, timezone
from database import (
    get_connection, select_asteroids, select_asteroid, select_orbit_classes,
    insert_asteroid, update_asteroid, delete_asteroid,
)

st.set_page_config(page_title="NEO Dashboard", layout="wide") # page title

# padding fix
st.html("""
<style>

[data-testid="stMainBlockContainer"] { padding: 1rem 1rem 0 1rem; }
[data-testid="stHeader"] { background: transparent; }

.st-key-height_reader {
    position: absolute !important;
}
</style>
""")

# Visual with spacekit, current date.
SPACEKIT = """
<style>body { margin: 0; }</style>
<div id="main" style="width:100%; height:100vh;"></div>

<script src="https://typpo.github.io/spacekit/build/spacekit.js"></script>

<script>

const SELECTED = __SELECTED__;

const viz = new Spacekit.Simulation(document.getElementById('main'), {
  basePath: 'https://typpo.github.io/spacekit/src',
  startDate: Date.now(),
  startPaused: true,
});

viz.createSkybox(Spacekit.SkyboxPresets.NASA_TYCHO);

const earth = viz.createSphere('earth', {
  textureUrl: 'https://typpo.github.io/spacekit/examples/planet/eso_earth.jpg',
  radius: 0.02,
  ephem: Spacekit.EphemPresets.EARTH,
  hideOrbit: true,
  labelText: 'Earth',
});

if (SELECTED) {

// asteroid data
const ephem = new Spacekit.Ephem(SELECTED.elements, 'deg');

// asteroid obj
const asteroid = viz.createObject('selected-asteroid', {
  ephem: ephem,
  labelText: SELECTED.name,
  theme: {
    color: 0x39FF14,
    orbitColor: 0x39FF14,
  },
});

// dashed orbit line for asteroid
const orbitLine = asteroid.getOrbit().getOrbitShape();
orbitLine.material = new Spacekit.THREE.LineDashedMaterial({
  color: 0x39FF14,
  dashSize: 0.05,
  gapSize: 0.03,
});
orbitLine.computeLineDistances();

// solid tail for asteroid orbit
const orbit = asteroid.getOrbit();
const now = viz.getJd();

const points = [];
for (let d = 30; d >= 0; d--) {
  points.push(new Spacekit.THREE.Vector3(...orbit.getPositionAtTime(now - d)));
}

const tail = new Spacekit.THREE.Line(
  new Spacekit.THREE.BufferGeometry().setFromPoints(points),
  new Spacekit.THREE.LineBasicMaterial({ color: 0x39FF14 }),
);
viz.getScene().add(tail);

}

//viz.getViewer().followObject(earth, [-0.1, -0.1, 0.05]); // offset camera for earth and asteroid orbit

// camera controls, sensitivity
const controls = viz.getViewer().get3jsCameraControls();
controls.rotateSpeed = 0.6;
controls.zoomSpeed = 0.6;


// place the camera close to Earth
const earthPos = earth.getPosition(viz.getJd());
const camera = viz.getViewer().get3jsCamera();
camera.position.set(earthPos[0] - 0.6, earthPos[1] - 0.6, earthPos[2] + 0.28);
controls.target.set(earthPos[0], earthPos[1], earthPos[2]);
controls.update();


</script>
"""

# window height
with st.container(key="height_reader"):
    window_height = streamlit_js_eval(js_expressions="window.parent.innerHeight", key="window_height")
VIEW_HEIGHT = (window_height or 800) - 40


# state for selected asteroid
if "selected" not in st.session_state:
    st.session_state.selected = None

def open_asteroid(name):
    st.session_state.selected = name

def go_back():
    st.session_state.selected = None


def show_details(row):
    """Write one asteroid's details."""
    st.markdown(
        f"- **Hazardous:** {'Yes' if row['hazardous'] else 'No'}\n"
        f"- **Sentry object:** {'Yes' if row['sentry_flag'] else 'No'}\n"
        f"- **Diameter:** {row['diameter_min']:.3f} to {row['diameter_max']:.3f} km\n"
        f"- **Orbit class:** {row['orbit_class_type']}"
    )
    st.markdown(
        f"- **Semi-major axis:** {row['semi_major_axis']:.4f} AU\n"
        f"- **Eccentricity:** {row['eccentricity']:.4f}\n"
        f"- **Inclination:** {row['inclination']:.2f}°\n"
        f"- **Ascending node:** {row['ascending_node_longitude']:.2f}°\n"
        f"- **Perihelion argument:** {row['perihelion_argument']:.2f}°\n"
        f"- **Mean anomaly:** {row['mean_anomaly']:.2f}°\n"
        f"- **Epoch (Julian date):** {row['epoch_osculation']}"
    )
    if row["jpl_url"]:
        st.markdown(f"[Open the JPL page]({row['jpl_url']})")

# delete asteroid, popup
@st.dialog("Delete asteroid")
def confirm_delete(row):
    """Asteroid deletion and confirmation"""
    st.write(f"Are you sure you want to delete **{row['name']}**? Its orbit is deleted with it.")

    with st.container(horizontal=True):
        if st.button("Yes, delete", type="primary"):
            conn = get_connection()
            with conn:
                delete_asteroid(conn, row["neo_id"])
            conn.close()
            st.session_state.selected = None
            st.rerun()
        if st.button("Cancel"):
            st.rerun()


ORBIT_FIELDS = {
    "semi_major_axis": "Semi-major axis (AU)",
    "eccentricity": "Eccentricity",
    "inclination": "Inclination (°)",
    "ascending_node_longitude": "Ascending node (°)",
    "perihelion_argument": "Perihelion argument (°)",
    "mean_anomaly": "Mean anomaly (°)",
    "epoch_osculation": "Epoch (Julian date)",
}

# form for creating/editing asteroid, popup
def asteroid_form(row=None):
    """Create/edit asteroid."""
    editing = row is not None
    if not editing:
        today_jd = datetime.now(timezone.utc).timestamp() / 86400 + 2440587.5
        row = {"neo_id": "", "name": "", "jpl_url": "", "hazardous": 0, "sentry_flag": 0,
               "diameter_min": 0.1, "diameter_max": 0.2, "orbit_class_type": None,
               "semi_major_axis": 1.5, "eccentricity": 0.3, "inclination": 10.0,
               "ascending_node_longitude": 0.0, "perihelion_argument": 0.0,
               "mean_anomaly": 0.0, "epoch_osculation": round(today_jd, 1)}

    conn = get_connection()
    class_info = select_orbit_classes(conn).set_index("orbit_class_type").to_dict("index")
    conn.close()
    class_types = list(class_info)

    with st.form("asteroid_form"):
        neo_id = st.text_input("NEO id", row["neo_id"], disabled=editing)
        name = st.text_input("Name", row["name"])
        jpl_url = st.text_input("JPL url (optional)", row["jpl_url"])
        hazardous = st.checkbox("Potentially hazardous", bool(row["hazardous"]))
        sentry_flag = st.checkbox("Sentry object", bool(row["sentry_flag"]))
        diameter_min = st.number_input("Diameter min (km)", value=float(row["diameter_min"]), min_value=0.0, format="%.4f")
        diameter_max = st.number_input("Diameter max (km)", value=float(row["diameter_max"]), min_value=0.0, format="%.4f")
        start = class_types.index(row["orbit_class_type"]) if editing else 0
        orbit_class_type = st.selectbox("Orbit class", class_types, index=start)
        orbit = {key: st.number_input(label, value=float(row[key]), format="%.4f")
                 for key, label in ORBIT_FIELDS.items()}
        saved = st.form_submit_button("Save", type="primary")

    if saved:
        neo_id, name = neo_id.strip(), name.strip()
        conn = get_connection()
        if not neo_id or not name:
            st.error("The id and the name can't be empty.")
        elif not editing and not select_asteroid(conn, neo_id).empty:
            st.error("That id is already used.")
        elif diameter_max < diameter_min:
            st.error("The maximum diameter can't be smaller than the minimum.")
        elif not 0 <= orbit["eccentricity"] < 1:
            st.error("Eccentricity must be between 0 and 1.")
        else:
            asteroid = {"neo_id": neo_id, "name": name, "jpl_url": jpl_url.strip(),
                        "hazardous": int(hazardous), "sentry_flag": int(sentry_flag),
                        "diameter_min": diameter_min, "diameter_max": diameter_max}
            orbit.update({"neo_id": neo_id, "orbit_class_type": orbit_class_type})
            with conn:
                if editing:
                    update_asteroid(conn, asteroid, orbit)
                else:
                    insert_asteroid(conn, asteroid, orbit,
                                    {"orbit_class_type": orbit_class_type, **class_info[orbit_class_type]})
            conn.close()
            st.session_state.selected = neo_id
            st.rerun()
        conn.close()


@st.dialog("Create asteroid", width="large")
def create_dialog():
    asteroid_form()

@st.dialog("Edit asteroid", width="large")
def edit_dialog(row):
    asteroid_form(row)

# Navigation between explorer and analytics dashboard
page = st.radio(
    "Navigation",
    ["Asteroid Explorer", "Asteroid Analytics"],
    horizontal=True,
    label_visibility="collapsed"
)

if page == "Asteroid Analytics":
    show_analytics()
    st.stop()
    
# ratio of info panel to visual panel
info, visual = st.columns([2, 7])

# info panel
with info:
    st.header("Near-Earth Objects", text_alignment="center")

    with st.container(horizontal=True, gap="large"):
        if st.button("Create asteroid", type="primary"):
            create_dialog()
        hazardous_only = st.toggle("Hazardous only")

    conn = get_connection()
    asteroids = select_asteroids(conn, hazardous=hazardous_only)
    conn.close()
    rows = asteroids.to_dict("records")

    selected_row = None
    for row in rows:
        if row["neo_id"] == st.session_state.selected:
            selected_row = row
    
    with st.container(height=VIEW_HEIGHT - 130, border=True):
        if selected_row is None:
            for row in rows:
                st.button(row["name"], key=row["neo_id"], width="stretch",
                          on_click=open_asteroid, args=(row["neo_id"],))
        else:
            st.button("← Back", on_click=go_back)
            st.subheader(selected_row["name"])
            show_details(selected_row)
            with st.container(horizontal=True):
                if st.button("Edit"):
                    edit_dialog(selected_row)
                if st.button("Delete"):
                    confirm_delete(selected_row)


# spacekit visual
with visual:

    spacekit_data = None
    if selected_row is not None:
        spacekit_data = {
            "name": selected_row["name"],
            "elements": {
                "epoch": float(selected_row["epoch_osculation"]),
                "a": float(selected_row["semi_major_axis"]),
                "e": float(selected_row["eccentricity"]),
                "i": float(selected_row["inclination"]),
                "om": float(selected_row["ascending_node_longitude"]),
                "w": float(selected_row["perihelion_argument"]),
                "ma": float(selected_row["mean_anomaly"]),
            },
        }
    html = SPACEKIT.replace("__SELECTED__", json.dumps(spacekit_data))
    
    st.iframe(html, height=VIEW_HEIGHT)