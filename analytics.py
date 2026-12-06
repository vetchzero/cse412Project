
import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3


def show_analytics():
    st.title("Asteroid Analytics")
    st.caption("Statistical overview of the Near-Earth Object database")

    conn = sqlite3.connect("neo.db")

    try:
        # Calculate overall asteroid statistics
        stats = pd.read_sql_query("""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN hazardous = 1
                       THEN 1 ELSE 0 END) AS hazardous,
                   AVG(diameter_max) AS avg_diameter,
                   MAX(diameter_max) AS max_diameter
            FROM Asteroid
        """, conn).iloc[0]

        # Group asteroids by hazard status
        hazard_data = pd.read_sql_query("""
            SELECT CASE
                       WHEN hazardous = 1 THEN 'Hazardous'
                       ELSE 'Non-hazardous'
                   END AS status,
                   COUNT(*) AS total
            FROM Asteroid
            GROUP BY status
        """, conn)

        # Count asteroids in each orbit class
        orbit_data = pd.read_sql_query("""
            SELECT oc.orbit_class_type AS orbit_class,
                   COUNT(o.neo_id) AS total
            FROM Orbit_Class oc
            JOIN Orbit o
                ON oc.orbit_class_type = o.orbit_class_type
            GROUP BY oc.orbit_class_type
            ORDER BY total DESC
        """, conn)

        # Retrieve the five largest asteroids
        largest = pd.read_sql_query("""
            SELECT name AS Asteroid,
                   ROUND(diameter_max, 4) AS "Diameter (km)",
                   CASE
                       WHEN hazardous = 1 THEN 'Yes'
                       ELSE 'No'
                   END AS Hazardous
            FROM Asteroid
            ORDER BY diameter_max DESC
            LIMIT 5
        """, conn)

    finally:
        conn.close()

    if stats["total"] == 0:
        st.info("No asteroid records are available.")
        return

    # Display summary statistics
    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Asteroids", int(stats["total"]))

    col2.metric(
        "Hazardous Asteroids",
        int(stats["hazardous"])
    )

    col3.metric(
        "Average Max Diameter",
        f'{stats["avg_diameter"]:.3f} km'
    )

    col4.metric(
        "Largest Diameter",
        f'{stats["max_diameter"]:.3f} km'
    )

    st.divider()

    # Display charts
    left, right = st.columns(2)

    with left:
        st.subheader("Hazard Distribution")

        fig = px.pie(
            hazard_data,
            names="status",
            values="total",
            hole=0.45,
            color="status",
            color_discrete_map={
                "Hazardous": "#EF4444",
                "Non-hazardous": "#22C55E"
            }
        )

        fig.update_traces(textinfo="percent+label")
        st.plotly_chart(fig, width="stretch")

    with right:
        st.subheader("Orbit Class Distribution")

        fig = px.bar(
            orbit_data,
            x="orbit_class",
            y="total",
            text="total",
            labels={
                "orbit_class": "Orbit Class",
                "total": "Number of Asteroids"
            },
            color_discrete_sequence=["#60A5FA"]
        )

        st.plotly_chart(fig, width="stretch")

    st.divider()

    # Display the largest asteroids
    st.subheader("Top 5 Largest Asteroids")

    st.dataframe(
        largest,
        hide_index=True,
        width="stretch"
    )

    st.caption(
        "Statistics are calculated directly from the current database."
    )
