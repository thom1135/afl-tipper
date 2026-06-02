import requests
from utils import get_db_connection

def store_token(token):
    conn, cursor = get_db_connection()
    query = """
        UPDATE settings SET value = ? WHERE key = 'mis_api_token';
    """
    cursor.execute(query, (token,))
    conn.commit()
    conn.close()

def refresh_api_token():
    url = "https://api.afl.com.au/cfs/afl/WMCTok"
    session = requests.Session()
    response = session.post(url)
    status_code = response.status_code
    if status_code == 200:
        json_data = response.json()
        token = json_data['token']
        store_token(token)
        session.close()
        return token
    else:
        print(f'Error refreshing token, status: {status_code}')

def get_api_token():
    conn, cursor = get_db_connection()
    query = """
        SELECT value as token from settings where key = 'mis_api_token'
    """
    cursor.execute(query)
    token = cursor.fetchone()['token']
    if token == '':
        token = refresh_api_token()
    conn.close()
    return token

def get_api_data(url, authenticated = False):
    session = requests.Session()
    headers = {}
    if authenticated:
        token = get_api_token()
        headers = {
            'x-media-mis-token': token,
        }
    response = session.get(url, headers=headers)
    status_code = response.status_code
    if authenticated and status_code in [401, 403]:
        token = refresh_api_token()
        headers = {
            'x-media-mis-token': token,
        }
        response = session.get(url, headers=headers)
        status_code = response.status_code
    if status_code == 200:
        json_data = response.json()
        session.close()
        return json_data, status_code
    else:
        session.close()
        return None, status_code
    
def get_teams():
    url = "https://aflapi.afl.com.au/afl/v2/teams?competitions=1&pageSize=18"
    data, code = get_api_data(url)
    if data is not None:
        return data['teams']
    else:
        print(f'Request failed, url: {url}, status: {code}')
        return None
    
def get_team_players(season_id):
    url = f"https://api.afl.com.au/cfs/afl/statsCentre/players?competitionId={season_id}"
    data, code = get_api_data(url, True)
    if data is not None:
        return data['lists']
    else:
        print(f'Request failed, url: {url}, status: {code}')
        return None

def get_venues():
    page = 0
    venues = []
    while True:
        url = f"https://aflapi.afl.com.au/afl/v2/venues?competition=1&page={page}&pageSize=100"
        data, code = get_api_data(url)
        if data is not None:
            venues += data['venues']
            numPages = data['meta']['pagination']['numPages']
            page += 1
            if page == numPages:
                return venues
        else:
            print(f'Request failed, url: {url}, status: {code}')
            return None

def get_seasons():
    url = "https://aflapi.afl.com.au/afl/v2/competitions/1/compseasons?pageSize=50&sort=asc"
    data, code = get_api_data(url)
    if data is not None:
        return data['compSeasons']
    else:
        print(f'Request failed, url: {url}, status: {code}')
        return None

def get_season_rounds(season_afl_id):
    url = f"https://aflapi.afl.com.au/afl/v2/compseasons/{season_afl_id}"
    data, code = get_api_data(url)
    if data is not None:
        return data['compSeasons'][0]['rounds']
    else:
        print(f'Request failed, url: {url}, status: {code}')
        return None
    
def get_round_matches(season_afl_id, round_number):
    url = f"https://aflapi.afl.com.au/afl/v2/matches?pageSize=300&competitionId=1&compSeasonId={season_afl_id}&roundNumber={round_number}"
    data, code = get_api_data(url)
    if data is not None:
        return data['matches']
    else:
        print(f'Request failed, url: {url}, status: {code}')
        return None

def get_round_ladder(season_afl_id, round_afl_id):
    url = f"https://aflapi.afl.com.au/afl/v2/compseasons/{season_afl_id}/ladders?roundId={round_afl_id}"
    data, code = get_api_data(url)
    if data is not None:
        return data['ladders'][0]['entries']
    else:
        print(f'Request failed, url: {url}, status: {code}, likely a future round')
        return None
    
def get_match_player_stats(match_cd_id):
    url = f"https://api.afl.com.au/cfs/afl/playerStats/match/{match_cd_id}"
    data, code = get_api_data(url, True)
    if data is not None:
        return data
    else:
        print(f'Request failed, url: {url}, status: {code}')
        return None
    

def get_match_data(match_afl_id):
    url = f"https://aflapi.afl.com.au/afl/v2/matches/{match_afl_id}"
    data, code = get_api_data(url)
    if data is not None:
        return data['matches'][0]
    else:
        print(f'Request failed, url: {url}, status: {code}')
        return None

def get_match_lineups(match_cd_id):
    url = f"https://api.afl.com.au/cfs/afl/matchRoster/full/{match_cd_id}"
    data, code = get_api_data(url, True)
    # if data is not None:
    return data
    # else:
    #     print(f'Request failed, url: {url}, status: {code}')
    #     return None