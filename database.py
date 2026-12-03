import sqlite3
import pandas as pd

# database schema, old data is dropped
SCHEMA = """

DROP TABLE IF EXISTS Orbit;
DROP TABLE IF EXISTS Asteroid;
DROP TABLE IF EXISTS Orbit_Class;

CREATE TABLE Orbit_Class (
    orbit_class_type VARCHAR PRIMARY KEY NOT NULL,
    orbit_class_description VARCHAR NOT NULL,
    orbit_class_range VARCHAR NOT NULL
);

CREATE TABLE Asteroid (
    neo_id VARCHAR PRIMARY KEY NOT NULL,
    name VARCHAR NOT NULL,
    hazardous BOOLEAN NOT NULL,
    sentry_flag BOOLEAN NOT NULL DEFAULT 0,
    jpl_url VARCHAR NOT NULL,
    diameter_min NUMERIC NOT NULL,
    diameter_max NUMERIC NOT NULL
);

CREATE TABLE Orbit (
    neo_id VARCHAR PRIMARY KEY NOT NULL,
    orbit_class_type VARCHAR NOT NULL,
    semi_major_axis NUMERIC NOT NULL,
    eccentricity NUMERIC NOT NULL,
    inclination NUMERIC NOT NULL,
    ascending_node_longitude NUMERIC NOT NULL,
    perihelion_argument NUMERIC NOT NULL,
    mean_anomaly NUMERIC NOT NULL,
    epoch_osculation NUMERIC NOT NULL,
    FOREIGN KEY (neo_id) REFERENCES Asteroid(neo_id) ON DELETE CASCADE,
    FOREIGN KEY (orbit_class_type) REFERENCES Orbit_Class(orbit_class_type)
);
"""

DB_FILE = "neo.db"

#database connection
def get_connection():
    """Get a connection to the database."""
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def database_init():
    """Initialize the database."""
    conn = get_connection()
    conn.executescript(SCHEMA)
    conn.close()

# CRUD functions
def insert_asteroid(conn, asteroid, orbit, orbit_class):
    """Insert one asteroid and its orbit and orbit class into the database."""

    conn.execute(
        """INSERT OR IGNORE INTO Orbit_Class
               (orbit_class_type, orbit_class_description, orbit_class_range)
           VALUES (:orbit_class_type, :orbit_class_description, :orbit_class_range)""",
        orbit_class,
    )
    conn.execute(
        """INSERT INTO Asteroid
               (neo_id, name, hazardous, sentry_flag, jpl_url,
                diameter_min, diameter_max)
           VALUES (:neo_id, :name, :hazardous, :sentry_flag, :jpl_url,
                   :diameter_min, :diameter_max)""",
        asteroid,
    )
    conn.execute(
        """INSERT INTO Orbit
               (neo_id, orbit_class_type, semi_major_axis, eccentricity,
                inclination, ascending_node_longitude, perihelion_argument,
                mean_anomaly, epoch_osculation)
           VALUES (:neo_id, :orbit_class_type, :semi_major_axis, :eccentricity,
                   :inclination, :ascending_node_longitude, :perihelion_argument,
                   :mean_anomaly, :epoch_osculation)""",
        orbit,
    )


def select_asteroids(conn, hazardous=False):
    """Return all asteroids, or only hazardous ones"""

    if hazardous:
        query = "SELECT * FROM Asteroid JOIN Orbit USING (neo_id) WHERE hazardous = 1 ORDER BY name"
    else:
        query = "SELECT * FROM Asteroid JOIN Orbit USING (neo_id) ORDER BY name"

    return pd.read_sql_query(query, conn)


def select_asteroid(conn, neo_id):
    """Return one asteroid by neo_id"""

    return pd.read_sql_query(
        "SELECT * FROM Asteroid JOIN Orbit USING (neo_id) WHERE neo_id = ?",
        conn,
        params=(neo_id,),
    )

def update_asteroid(conn, asteroid, orbit):
    """Update an asteroid's fields and its orbit's fields."""

    conn.execute(
        """UPDATE Asteroid
              SET name = :name, hazardous = :hazardous, sentry_flag = :sentry_flag,
                  jpl_url = :jpl_url, diameter_min = :diameter_min,
                  diameter_max = :diameter_max
            WHERE neo_id = :neo_id""",
        asteroid,
    )
    conn.execute(
        """UPDATE Orbit
              SET orbit_class_type = :orbit_class_type,
                  semi_major_axis = :semi_major_axis,
                  eccentricity = :eccentricity,
                  inclination = :inclination,
                  ascending_node_longitude = :ascending_node_longitude,
                  perihelion_argument = :perihelion_argument,
                  mean_anomaly = :mean_anomaly,
                  epoch_osculation = :epoch_osculation
            WHERE neo_id = :neo_id""",
        orbit,
    )

def select_orbit_classes(conn):
    """Return all orbit classes."""
    return pd.read_sql_query(
        "SELECT * FROM Orbit_Class ORDER BY orbit_class_type",
        conn,
    )

def delete_asteroid(conn, neo_id):
    """Delete asteroid from the database."""

    conn.execute("DELETE FROM Asteroid WHERE neo_id = ?", (neo_id,))
    

