import requests
import time

from config import OPENCAGE_API_KEY
from utils import get_db_connection
from geopy.distance import geodesic
from tqdm import tqdm

GEOCODE_URL = 'https://api.opencagedata.com/geocode/v1/json'

def get_coordinates(venue_string):
    params = {
        'q': venue_string,
        'key': OPENCAGE_API_KEY,
        'limit': 1
    }
    response = requests.get(GEOCODE_URL, params=params)
    status = response.status_code
    if status == 429:
        print('Too quick...')
        time.sleep(1)
        response = requests.get(GEOCODE_URL, params=params)

    data = response.json()

    if data['results']:
        coords = data['results'][0]['geometry']
        return coords['lat'], coords['lng']
    else:
        return None, None

def process_venue_coordinates():
    conn, cursor = get_db_connection()
    query = """
        SELECT id, name, location, state, timezone FROM venue WHERE name IS NOT NULL AND abbrev != 'TBC' AND location IS NOT NULL
    """
    cursor.execute(query)
    venues = cursor.fetchall()
    for venue in tqdm(venues, desc="Processing venue coordinates", unit="venue"):
        country, _ = venue['timezone'].split("/")
        state = venue['state']
        if state is None:
            venue_string = f"{venue['name']}, {venue['location']}"
        else:
            venue_string = f"{venue['name']}, {venue['location']}, {state}, {country}"
        lat, lng = get_coordinates(venue_string)
        if lat is not None and lng is not None:
            insert_query = """
                UPDATE venue
                SET latitude = ?, longitude = ?
                WHERE id = ?
            """
            cursor.execute(insert_query, (lat, lng, venue['id']))
    conn.commit()

def process_team_venue_distance(team_id, team_venue_coords, distance_inserts, distance_updates):
    _, cursor = get_db_connection()
    venue_query = """
        SELECT id, latitude, longitude
        FROM venue
    """
    cursor.execute(venue_query)
    venues = cursor.fetchall()

    for venue in venues:
        venue_id = venue['id']
        venue_coords = (venue['latitude'], venue['longitude'])
        distance_km = geodesic(team_venue_coords, venue_coords).kilometers

        existing_distance = """
            SELECT distance
            FROM team_venue_distance
            WHERE team_id = ? AND venue_id = ?
        """
        cursor.execute(existing_distance, (team_id, venue_id))
        existing_distance = cursor.fetchone()

        if existing_distance is None:
            distance_inserts.append((team_id, venue_id, round(distance_km, 2)))
        else:
            distance_updates.append((round(distance_km, 2), team_id, venue_id))
    return distance_inserts, distance_updates

def process_all_team_distances():
    conn, cursor = get_db_connection()
    team_query = """
        SELECT t.id AS id, v.latitude AS lat, v.longitude AS lon
        FROM team t
        JOIN venue v ON t.home_venue_id = v.id
    """
    cursor.execute(team_query)
    teams = cursor.fetchall()

    distance_inserts = []
    distance_updates = []
    for team in tqdm(teams, desc="Processing team venue distances", unit="team"):
        team_id = team['id']
        team_venue_coords = (team['lat'], team['lon'])
        distance_inserts, distance_updates = process_team_venue_distance(team_id, team_venue_coords, distance_inserts, distance_updates)
    
    team_distance_insert_query = """
        INSERT INTO team_venue_distance (team_id, venue_id, distance)
        VALUES (?, ?, ?)
    """

    team_distance_update_query = """
        UPDATE team_venue_distance
        SET distance = ?
        WHERE team_id = ? AND venue_id = ?
    """

    if len(distance_inserts):
        cursor.executemany(team_distance_insert_query, distance_inserts)
    if len(distance_updates):
        cursor.executemany(team_distance_update_query, distance_updates)
    
    conn.commit()
    conn.close()
