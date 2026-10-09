import requests
from datetime import date, timedelta
from database import get_connection, database_init, insert_asteroid

end_date = date.today()
start_date = end_date - timedelta(days=7)

# API URL for NEO feed from NASA
URL = f"https://api.nasa.gov/neo/rest/v1/feed?start_date={start_date}&end_date={end_date}&detailed=true&api_key=DEMO_KEY"


try:
    response = requests.get(URL)
    response.raise_for_status()
    data = response.json()


except Exception as e:
    print(f"Error fetching data from NASA API: {e}")
    exit(1)


# database init and insert data
database_init()
conn = get_connection()

for neos in data["near_earth_objects"].values():
    
    for neo in neos:

        estimated_data_km = neo["estimated_diameter"]["kilometers"]
        orbital_data = neo["orbital_data"]

        asteroid = {
            "neo_id": neo["id"],
            "name": neo["name"],
            "hazardous": int(neo["is_potentially_hazardous_asteroid"]),
            "sentry_flag": int(neo["is_sentry_object"]),
            "jpl_url": neo["nasa_jpl_url"],
            "diameter_min": estimated_data_km["estimated_diameter_min"],
            "diameter_max": estimated_data_km["estimated_diameter_max"]
        }   

        orbit_class = {
            "orbit_class_type": orbital_data["orbit_class"]["orbit_class_type"],
            "orbit_class_description": orbital_data["orbit_class"]["orbit_class_description"],
            "orbit_class_range": orbital_data["orbit_class"]["orbit_class_range"]
            }

        orbit = {
            "neo_id": neo["id"],
            "orbit_class_type": orbital_data["orbit_class"]["orbit_class_type"],
            "semi_major_axis": float(orbital_data["semi_major_axis"]),
            "eccentricity": float(orbital_data["eccentricity"]),
            "inclination": float(orbital_data["inclination"]),
            "ascending_node_longitude": float(orbital_data["ascending_node_longitude"]),
            "perihelion_argument": float(orbital_data["perihelion_argument"]),
            "mean_anomaly": float(orbital_data["mean_anomaly"]),
            "epoch_osculation": float(orbital_data["epoch_osculation"])
        }

        with conn:
            insert_asteroid(conn, asteroid, orbit, orbit_class) # insering vals

conn.close()
