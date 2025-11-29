import streamlit as st
import requests
import pandas as pd
from datetime import datetime

# Page configuration
st.set_page_config(
    page_title="F1 Race Analytics + Telemetry",
    page_icon="🏎️",
    layout="wide"
)

# Team colors and logos
TEAM_INFO = {
    "Red Bull Racing": {"color": "#3671C6", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/red%20bull.png"},
    "Mercedes": {"color": "#27F4D2", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/mercedes.png"},
    "Ferrari": {"color": "#E8002D", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/ferrari.png"},
    "McLaren": {"color": "#FF8000", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/mclaren.png"},
    "Aston Martin": {"color": "#229971", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/aston%20martin.png"},
    "Alpine": {"color": "#FF87BC", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/alpine.png"},
    "Williams": {"color": "#64C4FF", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/williams.png"},
    "RB": {"color": "#6692FF", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/alphatauri.png"},
    "Kick Sauber": {"color": "#52E252", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/alfa%20romeo.png"},
    "Haas F1 Team": {"color": "#B6BABD", "logo": "https://media.formula1.com/content/dam/fom-website/2018-redesign-assets/team%20logos/haas.png"}
}

# API Base URL - Using Jolpica (Ergast Archive)
API_BASE = "https://api.jolpi.ca/ergast/f1"


def get_drivers(season):
    """Fetch all drivers for a season"""
    url = f"{API_BASE}/{season}/drivers.json"
    try:
        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            data = response.json()
            drivers = data['MRData']['DriverTable']['Drivers']
            return {f"{d['givenName']} {d['familyName']}": d for d in drivers}
    except Exception as e:
        st.error(f"⚠️ Error loading drivers: {str(e)[:100]}")
    return {}


def get_races(season):
    """Fetch all races for a season"""
    url = f"{API_BASE}/{season}.json"
    try:
        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            data = response.json()
            races = data['MRData']['RaceTable']['Races']
            result = {}
            for r in races:
                race_name = f"{r['raceName']} - {r['Circuit']['Location']['country']}"
                result[race_name] = {
                    'round': r['round'],
                    'circuit': r['Circuit'],
                    'race_info': r
                }
            return result
    except Exception as e:
        st.error(f"⚠️ Error loading races: {str(e)[:100]}")
    return {}


def get_race_results(season, race_round):
    """Fetch race results"""
    url = f"{API_BASE}/{season}/{race_round}/results.json"
    try:
        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            return response.json()
    except Exception as e:
        st.error(f"⚠️ Error loading race results: {str(e)[:100]}")
    return None


def get_driver_standings(season):
    """Fetch driver standings"""
    url = f"{API_BASE}/{season}/driverStandings.json"
    try:
        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            data = response.json()
            if data['MRData']['StandingsTable']['StandingsLists']:
                standings = data['MRData']['StandingsTable']['StandingsLists'][0]['DriverStandings']
                return {s['Driver']['driverId']: {
                    'position': s['position'],
                    'points': s['points'],
                    'wins': s['wins']
                } for s in standings}
    except Exception as e:
        st.error(f"⚠️ Error loading driver standings: {str(e)[:100]}")
    return {}


def get_constructor_standings(season):
    """Fetch constructor standings"""
    url = f"{API_BASE}/{season}/constructorStandings.json"
    try:
        response = requests.get(url, timeout=15)
        if response.status_code == 200:
            data = response.json()
            if data['MRData']['StandingsTable']['StandingsLists']:
                standings = data['MRData']['StandingsTable']['StandingsLists'][0]['ConstructorStandings']
                return {s['Constructor']['constructorId']: {
                    'position': s['position'],
                    'points': s['points'],
                    'name': s['Constructor']['name']
                } for s in standings}
    except Exception as e:
        st.error(f"⚠️ Error loading constructor standings: {str(e)[:100]}")
    return {}


def get_lap_telemetry(season, race_round):
    """
    Fetch lap-by-lap timings for all drivers in a race.
    Uses Ergast laps endpoint via Jolpica and walks through all
    paginated results so we get the *full* race distance.
    """
    all_laps = []
    limit = 100  # Ergast default page size is 30; we use a bit more
    offset = 0

    try:
        while True:
            url = f"{API_BASE}/{season}/{race_round}/laps.json?limit={limit}&offset={offset}"
            response = requests.get(url, timeout=20)
            if response.status_code != 200:
                break

            data = response.json()
            mrdata = data.get("MRData", {})
            races = mrdata.get("RaceTable", {}).get("Races", [])
            if not races:
                break

            laps = races[0].get("Laps", [])
            if not laps:
                break

            all_laps.extend(laps)

            total = int(mrdata.get("total", len(all_laps)))
            offset += limit
            if offset >= total:
                break

        # Deduplicate laps in case of any overlap and sort by lap number
        unique = {}
        for lap in all_laps:
            num = int(lap.get("number", 0))
            unique[num] = lap
        merged_laps = [unique[n] for n in sorted(unique.keys())]
        return merged_laps

    except Exception as e:
        st.error(f"⚠️ Error loading lap telemetry: {str(e)[:120]}")
        return []


def build_driver_lap_df(laps, driver_id):
    """Convert raw lap timing data into a DataFrame for a specific driver."""
    rows = []
    for lap in laps:
        lap_number = int(lap.get("number", 0))
        for t in lap.get("Timings", []):
            if t.get("driverId") == driver_id:
                time_str = t.get("time")
                position = int(t.get("position", 0))
                secs = lap_time_to_seconds(time_str) if time_str else None
                rows.append(
                    {
                        "Lap": lap_number,
                        "Lap Time": time_str,
                        "Lap Time (s)": secs,
                        "Race Position": position,
                    }
                )
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).sort_values("Lap")
    return df


def lap_time_to_seconds(time_str):
    """
    Convert a lap time string like '1:23.456' to seconds as float.
    Returns None for invalid formats.
    """
    try:
        if not time_str:
            return None
        # Format: M:SS.mmm or MM:SS.mmm
        mins, rest = time_str.split(":")
        secs = float(rest)
        return int(mins) * 60 + secs
    except Exception:
        return None


# Driver image URLs - Correct format from OpenF1 API
DRIVER_IMAGES = {
    "max_verstappen": "https://www.formula1.com/content/dam/fom-website/drivers/M/MAXVER01_Max_Verstappen/maxver01.png.transform/1col/image.png",
    "sergio_perez": "https://www.formula1.com/content/dam/fom-website/drivers/S/SERPER01_Sergio_Perez/serper01.png.transform/1col/image.png",
    "lewis_hamilton": "https://www.formula1.com/content/dam/fom-website/drivers/L/LEWHAM01_Lewis_Hamilton/lewham01.png.transform/1col/image.png",
    "george_russell": "https://www.formula1.com/content/dam/fom-website/drivers/G/GEORUS01_George_Russell/georus01.png.transform/1col/image.png",
    "charles_leclerc": "https://www.formula1.com/content/dam/fom-website/drivers/C/CHALEC01_Charles_Leclerc/chalec01.png.transform/1col/image.png",
    "carlos_sainz": "https://www.formula1.com/content/dam/fom-website/drivers/C/CARSAI01_Carlos_Sainz/carsai01.png.transform/1col/image.png",
    "lando_norris": "https://www.formula1.com/content/dam/fom-website/drivers/L/LANNOR01_Lando_Norris/lannor01.png.transform/1col/image.png",
    "oscar_piastri": "https://www.formula1.com/content/dam/fom-website/drivers/O/OSCPIA01_Oscar_Piastri/oscpia01.png.transform/1col/image.png",
    "fernando_alonso": "https://www.formula1.com/content/dam/fom-website/drivers/F/FERALO01_Fernando_Alonso/feralo01.png.transform/1col/image.png",
    "lance_stroll": "https://www.formula1.com/content/dam/fom-website/drivers/L/LANSTR01_Lance_Stroll/lanstr01.png.transform/1col/image.png",
    "esteban_ocon": "https://www.formula1.com/content/dam/fom-website/drivers/E/ESTOCO01_Esteban_Ocon/estoco01.png.transform/1col/image.png",
    "pierre_gasly": "https://www.formula1.com/content/dam/fom-website/drivers/P/PIEGAS01_Pierre_Gasly/piegas01.png.transform/1col/image.png",
    "yuki_tsunoda": "https://www.formula1.com/content/dam/fom-website/drivers/Y/YUKTSU01_Yuki_Tsunoda/yuktsu01.png.transform/1col/image.png",
    "daniel_ricciardo": "https://www.formula1.com/content/dam/fom-website/drivers/D/DANRIC01_Daniel_Ricciardo/danric01.png.transform/1col/image.png",
    "alexander_albon": "https://www.formula1.com/content/dam/fom-website/drivers/A/ALEALB01_Alexander_Albon/alealb01.png.transform/1col/image.png",
    "logan_sargeant": "https://www.formula1.com/content/dam/fom-website/drivers/L/LOGSAR01_Logan_Sargeant/logsar01.png.transform/1col/image.png",
    "kevin_magnussen": "https://www.formula1.com/content/dam/fom-website/drivers/K/KEVMAG01_Kevin_Magnussen/kevmag01.png.transform/1col/image.png",
    "nico_hulkenberg": "https://www.formula1.com/content/dam/fom-website/drivers/N/NICHUL01_Nico_Hulkenberg/nichul01.png.transform/1col/image.png",
    "valtteri_bottas": "https://www.formula1.com/content/dam/fom-website/drivers/V/VALBOT01_Valtteri_Bottas/valbot01.png.transform/1col/image.png",
    "zhou_guanyu": "https://www.formula1.com/content/dam/fom-website/drivers/G/GUAZHO01_Zhou_Guanyu/guazho01.png.transform/1col/image.png",
    "franco_colapinto": "https://www.formula1.com/content/dam/fom-website/drivers/F/FRACOL01_Franco_Colapinto/fracol01.png.transform/1col/image.png",
    "liam_lawson": "https://www.formula1.com/content/dam/fom-website/drivers/L/LIALAW01_Liam_Lawson/lialaw01.png.transform/1col/image.png",
}


def get_driver_image(first_name, last_name, driver_id):
    """Generate driver image URL using multiple methods"""
    # Method 1: Check hardcoded mapping
    driver_key = f"{first_name.lower()}_{last_name.lower()}".replace(' ', '_')
    if driver_key in DRIVER_IMAGES:
        return DRIVER_IMAGES[driver_key]

    # Method 2: Try constructing URL with proper format
    if driver_id:
        driver_code = driver_id.upper()
        full_name = f"{first_name}_{last_name}".replace(' ', '_')
        url = f"https://www.formula1.com/content/dam/fom-website/drivers/{driver_code[0]}/{driver_code[:6].upper()}01_{full_name}/{driver_code[:6].lower()}01.png.transform/1col/image.png"
        return url

    return None


def get_team_key(team_name):
    """Find matching team key"""
    team_lower = team_name.lower()
    for key in TEAM_INFO.keys():
        if key.lower() in team_lower or team_lower in key.lower():
            return key
    return None


# Main app
st.title("🏎️ F1 Race Analytics Dashboard + Telemetry")
st.markdown("---")

# Season selector
season = st.sidebar.selectbox("Select Season", range(2024, 2009, -1), index=0)

# Add refresh button
if st.sidebar.button("🔄 Refresh Data"):
    st.cache_data.clear()
    st.rerun()

# Load data
with st.spinner("🏁 Loading F1 data..."):
    drivers = get_drivers(season)
    races = get_races(season)

if not drivers:
    st.error("❌ Could not load drivers. Check your internet connection.")
    st.info("💡 API URL: " + API_BASE)
    st.stop()

if not races:
    st.error("❌ Could not load races. Check your internet connection.")
    st.info("💡 API URL: " + API_BASE)
    st.stop()

st.success(f"✅ Loaded {len(drivers)} drivers and {len(races)} races for {season} season")

# Driver and race selection
col1, col2 = st.columns(2)

with col1:
    driver_names = sorted(drivers.keys())
    selected_driver_name = st.selectbox("🏁 Select Driver", driver_names)
    selected_driver = drivers[selected_driver_name]

with col2:
    race_names = sorted(races.keys())
    selected_race_name = st.selectbox("🏟️ Select Race", race_names)
    selected_race = races[selected_race_name]

# Fetch race results and telemetry
with st.spinner("⏳ Fetching race results and telemetry..."):
    race_data = get_race_results(season, selected_race['round'])
    driver_standings = get_driver_standings(season)
    constructor_standings = get_constructor_standings(season)
    laps_data = get_lap_telemetry(season, selected_race['round'])

if not race_data:
    st.warning("⚠️ No race results available for this race.")
    st.stop()

race_info = race_data['MRData']['RaceTable']['Races'][0]
results = race_info['Results']

# Find selected driver's result
driver_result = next((r for r in results if r['Driver']['driverId'] == selected_driver['driverId']), None)

if not driver_result:
    st.warning(f"⚠️ {selected_driver_name} did not participate in this race.")
    st.stop()

# Find teammate
constructor_id = driver_result['Constructor']['constructorId']
teammate_result = next(
    (
        r
        for r in results
        if r['Constructor']['constructorId'] == constructor_id
        and r['Driver']['driverId'] != selected_driver['driverId']
    ),
    None,
)

# Display results
st.markdown("---")

# Driver and Team Info Section
col1, col2, col3 = st.columns([1, 2, 1])

with col1:
    st.markdown("### 👤 Driver")

    # Get driver initials for placeholder
    first_initial = selected_driver.get('givenName', 'X')[0].upper()
    last_initial = selected_driver.get('familyName', 'X')[0].upper()

    # Try to display driver image
    driver_img = get_driver_image(
        selected_driver.get('givenName'),
        selected_driver.get('familyName'),
        selected_driver.get('driverId')
    )

    image_loaded = False
    if driver_img:
        try:
            response = requests.head(driver_img, timeout=2)
            if response.status_code == 200:
                st.image(driver_img, width=200, use_container_width=False)
                image_loaded = True
        except Exception:
            pass

    # Show gradient placeholder if image didn't load
    if not image_loaded:
        st.markdown(
            f"""
        <div style="width: 200px; height: 200px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
        display: flex; align-items: center; justify-content: center; border-radius: 10px; margin-bottom: 10px;">
            <span style="color: white; font-size: 72px; font-weight: bold;">{first_initial}{last_initial}</span>
        </div>
        """,
            unsafe_allow_html=True,
        )

    st.markdown(f"**{selected_driver_name}**")
    st.markdown(f"Number: **#{driver_result.get('number', 'N/A')}**")
    if 'code' in selected_driver:
        st.markdown(f"Code: **{selected_driver['code']}**")
    st.markdown(f"Nationality: **{selected_driver.get('nationality', 'N/A')}**")

with col2:
    st.markdown("### 🏁 Team Information")
    team_name = driver_result['Constructor']['name']

    # Display team logo
    team_key = get_team_key(team_name)
    if team_key and TEAM_INFO[team_key]['logo']:
        try:
            st.image(TEAM_INFO[team_key]['logo'], width=250)
        except Exception:
            pass

    st.markdown(f"**{team_name}**")
    st.markdown(f"Nationality: **{driver_result['Constructor'].get('nationality', 'N/A')}**")

    # Team standings
    team_standings = constructor_standings.get(constructor_id, {})
    if team_standings:
        st.markdown(f"Championship Position: **P{team_standings['position']}**")
        st.markdown(f"Total Points: **{team_standings['points']}**")

with col3:
    if teammate_result:
        st.markdown("### 👥 Teammate")
        teammate_name = f"{teammate_result['Driver']['givenName']} {teammate_result['Driver']['familyName']}"

        # Get teammate initials for placeholder
        first_initial = teammate_result['Driver'].get('givenName', 'X')[0].upper()
        last_initial = teammate_result['Driver'].get('familyName', 'X')[0].upper()

        # Try to display teammate image
        teammate_img = get_driver_image(
            teammate_result['Driver'].get('givenName'),
            teammate_result['Driver'].get('familyName'),
            teammate_result['Driver'].get('driverId')
        )

        image_loaded = False
        if teammate_img:
            try:
                response = requests.head(teammate_img, timeout=2)
                if response.status_code == 200:
                    st.image(teammate_img, width=200, use_container_width=False)
                    image_loaded = True
            except Exception:
                pass

        # Show gradient placeholder if image didn't load
        if not image_loaded:
            st.markdown(
                f"""
            <div style="width: 200px; height: 200px; background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); 
            display: flex; align-items: center; justify-content: center; border-radius: 10px; margin-bottom: 10px;">
                <span style="color: white; font-size: 72px; font-weight: bold;">{first_initial}{last_initial}</span>
            </div>
            """,
                unsafe_allow_html=True,
            )

        st.markdown(f"**{teammate_name}**")
        st.markdown(f"Number: **#{teammate_result.get('number', 'N/A')}**")
        if 'code' in teammate_result['Driver']:
            st.markdown(f"Code: **{teammate_result['Driver']['code']}**")

st.markdown("---")

# Race Information
st.markdown("### 🏁 Race Information")
circuit = selected_race['circuit']
race_details = selected_race['race_info']

col1, col2 = st.columns(2)

with col1:
    st.markdown(f"**🏆 Race:** {race_info['raceName']}")
    st.markdown(f"**🏟️ Circuit:** {circuit['circuitName']}")
    st.markdown(f"**📍 Location:** {circuit['Location']['locality']}, {circuit['Location']['country']}")
    st.markdown(f"**📅 Date:** {race_info['date']}")
    if 'time' in race_info:
        st.markdown(f"**🕐 Time:** {race_info['time']} UTC")

with col2:
    st.markdown(f"**🔢 Round:** {selected_race['round']} of {len(races)}")

    if results and 'laps' in results[0]:
        total_laps = results[0]['laps']
        st.markdown(f"**🔄 Total Laps:** {total_laps}")

    if 'url' in circuit:
        st.markdown(f"**🔗 [Circuit Info]({circuit['url']})**")

st.markdown("---")

# Race Results
st.markdown("### 📊 Race Performance")

col1, col2 = st.columns(2)

with col1:
    st.markdown(f"#### 🏎️ {selected_driver_name}")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Grid", f"P{driver_result['grid']}")
    with c2:
        st.metric("Finish", f"P{driver_result['position']}")
    with c3:
        st.metric("Points", driver_result['points'])

    if 'Time' in driver_result:
        st.markdown(f"**⏱️ Race Time:** {driver_result['Time']['time']}")

    if 'FastestLap' in driver_result:
        fastest = driver_result['FastestLap']
        st.markdown(f"**⚡ Fastest Lap:** {fastest['Time']['time']} (Lap {fastest['lap']})")

    st.markdown(f"**📋 Status:** {driver_result.get('status', 'N/A')}")

    driver_champ = driver_standings.get(selected_driver['driverId'], {})
    if driver_champ:
        st.markdown("---")
        st.markdown("**🏆 Season Championship:**")
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Position", f"P{driver_champ['position']}")
        with c2:
            st.metric("Points", driver_champ['points'])
        with c3:
            st.metric("Wins", driver_champ['wins'])

with col2:
    if teammate_result:
        teammate_name = f"{teammate_result['Driver']['givenName']} {teammate_result['Driver']['familyName']}"
        st.markdown(f"#### 🏎️ {teammate_name}")

        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Grid", f"P{teammate_result['grid']}")
        with c2:
            st.metric("Finish", f"P{teammate_result['position']}")
        with c3:
            st.metric("Points", teammate_result['points'])

        if 'Time' in teammate_result:
            st.markdown(f"**⏱️ Race Time:** {teammate_result['Time']['time']}")

        if 'FastestLap' in teammate_result:
            fastest = teammate_result['FastestLap']
            st.markdown(f"**⚡ Fastest Lap:** {fastest['Time']['time']} (Lap {fastest['lap']})")

        st.markdown(f"**📋 Status:** {teammate_result.get('status', 'N/A')}")

        teammate_id = teammate_result['Driver']['driverId']
        teammate_champ = driver_standings.get(teammate_id, {})
        if teammate_champ:
            st.markdown("---")
            st.markdown("**🏆 Season Championship:**")
            c1, c2, c3 = st.columns(3)
            with c1:
                st.metric("Position", f"P{teammate_champ['position']}")
            with c2:
                st.metric("Points", teammate_champ['points'])
            with c3:
                st.metric("Wins", teammate_champ['wins'])
    else:
        st.info("No teammate data available")

st.markdown("---")

# Telemetry / Lap Times Section
st.markdown("### 📈 Telemetry: Lap Times & Race Position")

if not laps_data:
    st.info("No lap telemetry data available for this race from the API.")
else:
    # Build DataFrames for selected driver and teammate (if any)
    driver_laps_df = build_driver_lap_df(laps_data, selected_driver['driverId'])
    teammate_laps_df = (
        build_driver_lap_df(laps_data, teammate_result['Driver']['driverId'])
        if teammate_result
        else pd.DataFrame()
    )

    if driver_laps_df.empty:
        st.info("Lap timing data for the selected driver is not available.")
    else:
        tab1, tab2 = st.tabs(["Driver Lap Times", "Driver vs Teammate"])

        with tab1:
            st.markdown("#### ⏱️ Lap Times Table")
            st.dataframe(
                driver_laps_df[["Lap", "Lap Time", "Race Position"]],
                use_container_width=True,
                hide_index=True,
            )

            st.markdown("#### 📉 Lap Time Evolution")
            chart_df = driver_laps_df.dropna(subset=["Lap Time (s)"])
            if not chart_df.empty:
                st.line_chart(
                    chart_df.set_index("Lap")["Lap Time (s)"],
                    height=300,
                )
            else:
                st.info("No valid lap time values available for plotting.")

        with tab2:
            if teammate_result and not teammate_laps_df.empty:
                st.markdown("#### 📊 Lap Time Comparison (Driver vs Teammate)")

                # Merge on Lap to align laps
                comp_df = pd.merge(
                    driver_laps_df[["Lap", "Lap Time (s)"]],
                    teammate_laps_df[["Lap", "Lap Time (s)"]],
                    on="Lap",
                    how="inner",
                    suffixes=(" Driver", " Teammate"),
                ).dropna()

                if comp_df.empty:
                    st.info("Not enough overlapping lap data to build a comparison.")
                else:
                    st.line_chart(
                        comp_df.set_index("Lap"),
                        height=300,
                    )

                st.markdown("#### 📉 Race Position vs Lap")
                pos_df = pd.merge(
                    driver_laps_df[["Lap", "Race Position"]].rename(
                        columns={"Race Position": "Driver Position"}
                    ),
                    teammate_laps_df[["Lap", "Race Position"]].rename(
                        columns={"Race Position": "Teammate Position"}
                    ),
                    on="Lap",
                    how="outer",
                ).sort_values("Lap")
                st.line_chart(
                    pos_df.set_index("Lap"),
                    height=300,
                )
            else:
                st.info("Teammate telemetry data not available for comparison.")

st.markdown("---")
st.markdown("*Data: Jolpica F1 API (Ergast Archive) | Season: 2010-2024 | Telemetry: Lap timings & race positions*")

