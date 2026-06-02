from datetime import datetime, timedelta, timezone

from tqdm import tqdm
from utils import get_db_connection, get_match_lineups, cprint
from core import generate_upcoming_match_features
import pandas as pd
import joblib
from colorama import init, Fore, Back, Style


def get_next_round():
    utc_now = datetime.now(timezone.utc)
    utc_3h = utc_now - timedelta(hours=3)
    utc_3h_formatted = utc_3h.strftime('%Y-%m-%d %H:%M:%S')

    next_round_query = """
        SELECT 
            m.id AS id, 
            m.cd_id AS cd_id,
            mt1.team_id AS home_team_id, 
            mt2.team_id AS away_team_id,
            m.concluded AS concluded,
            mt1.total_score AS home_score,
            mt2.total_score AS away_score,
            m.venue_id AS venue_id,
            sr.round_number AS round_number,
            s.season_year AS year
        FROM match m
        JOIN season_round sr ON m.season_round_id = sr.id
        JOIN season s ON sr.season_id = s.id
        JOIN match_team mt1 ON mt1.match_id = m.id AND mt1.is_home = TRUE
        JOIN match_team mt2 ON mt2.match_id = m.id AND mt2.is_home = FALSE
        WHERE sr.id = (
            SELECT sr_inner.id
            FROM match m_inner
            JOIN season_round sr_inner ON m_inner.season_round_id = sr_inner.id
            WHERE datetime(start_time) >= ?
            GROUP BY sr_inner.id
            ORDER BY MIN(datetime(start_time))
            LIMIT 1
        );
    """

    _, cursor = get_db_connection()

    cursor.execute(next_round_query, (utc_3h_formatted,))

    result = cursor.fetchall()

    return result

def get_player_ids(team_id, players_data):
    _, cursor = get_db_connection()
    if not players_data:
        prev_player_ids_query = """
            SELECT mp.player_id AS id
            FROM match_player mp
            JOIN match m ON mp.match_id = m.id
            WHERE mp.team_id = ?
                AND m.id = (
                    SELECT m2.id
                    FROM match m2
                    JOIN match_team mt ON m2.id = mt.match_id
                    WHERE mt.team_id = ?
                        AND m2.start_time < DATETIME('now')
                    ORDER BY m2.start_time DESC
                    LIMIT 1
                )
        """
        cursor.execute(prev_player_ids_query, (team_id, team_id))
    else:
        player_cd_ids = [p['player']['playerId'] for p in players_data]
        placeholders = ','.join(['?'] * len(player_cd_ids))
        player_ids_query = f"""
            SELECT p.id
            FROM player p
            WHERE p.cd_id IN ({placeholders})
        """

        cursor.execute(player_ids_query, player_cd_ids)


    return [row['id'] for row in cursor.fetchall()]

def generate_model_input():
    matches = get_next_round()
    if (not len(matches)):
        cprint((f"No matches found! \n", 'red', None, 'bright'))
        return False

    round_number = matches[0]['round_number']
    year = matches[0]['year']

    cprint((f"\n===========================", 'green', None, 'bright'))
    cprint((f"\n Tipping for Round {round_number}, {year}", 'green', None, 'bright'))
    cprint((f"\n===========================", 'green', None, 'bright'))
    print()
    for match in matches:
        home_team = get_team_name(match['home_team_id'])
        away_team = get_team_name(match['away_team_id'])
        venue = get_venue_name(match['venue_id'])
        if match['concluded'] == True:
            prediction = 1 if match['home_score'] > match['away_score'] else 0
            tip = {'home': home_team, 'away': away_team, 'venue': venue, 'prediction': prediction}
            print_tip_title(home_team, away_team, venue, match['concluded'])
            print_formatted_tip(tip, True)
            continue

        match_lineups = get_match_lineups(match['cd_id'])
        # if match_lineups is None:
        #     cprint((" Match lineups for this round are not ready :( Try again later!", 'red', None, 'bright'))
        #     print()
        #     return False
        if match_lineups is None:
            match_status = "SCHEDULED"
            home_player_ids = []
            away_player_ids = []
        else:
            match_status = match_lineups['match']['status']
            home_players = match_lineups['matchRoster']['homeTeam']['positions']
            away_players = match_lineups['matchRoster']['awayTeam']['positions']
            home_player_ids = get_player_ids(match['home_team_id'], home_players)
            away_player_ids = get_player_ids(match['away_team_id'], away_players)
        match_features = generate_upcoming_match_features(match['id'], match['home_team_id'], match['away_team_id'], home_player_ids, away_player_ids)
        df = pd.DataFrame.from_dict([dict(match_features)])
        tip = predict_matches('randomForrest', df)[0]
        print_tip_title(home_team, away_team, venue, match['concluded'], match_status == "LIVE")
        print_formatted_tip(tip)

    # df = pd.DataFrame(df_rows)
    print()

    return True


def get_team_name(team):
    _, cursor = get_db_connection()
    query = """
        SELECT nickname as name
        FROM team
        WHERE id = ?
    """
    cursor.execute(query, (team,))
    return cursor.fetchone()['name']

def get_venue_name(venue):
    _, cursor = get_db_connection()
    query = """
        SELECT name
        FROM venue
        WHERE id = ?
    """
    cursor.execute(query, (venue,))
    return cursor.fetchone()['name']

def predict_matches(model, input_data):
    model = joblib.load(f"models/{model}.pkl")
    predictions = model.predict(input_data)
    tips = []
    for index, row in input_data.iterrows():
        home_team = get_team_name(row['home_team'])
        away_team = get_team_name(row['away_team'])
        venue = get_venue_name(row['venue'])
        prediction = predictions[index]
        tips.append({'home': home_team, 'away': away_team, 'venue': venue, 'prediction': prediction})
    return tips

def print_tip_title(home_team, away_team, venue, concluded, live = False):
    cprint((f" {home_team} vs {away_team} ", 'white', 'blue', 'bright'),(f" {venue} ", 'blue', 'white', 'normal'),((" COMPLETE ", "white", "green", "bright") if concluded else (" IN PROGRESS ", "white", "yellow", "bright") if live else ("", None, None, None)))

def print_formatted_tip(tip, concluded = False):
    prediction = tip['prediction']
    winning_team = tip['home'] if prediction > 0.5 else tip['away']

    confidence = prediction if prediction >= 0.5 else 1 - prediction
    conf_col = 'red' if confidence < 0.65 else 'yellow' if confidence < 0.8 else 'green'
    tip_col = 'magenta'
    cprint((" ", 'white', None, 'normal'),(f" {winning_team} ", 'white', tip_col, 'normal'),(f" {confidence*100:.2f}% ",conf_col, 'black', 'normal' ))
    print()

def tip_next_round():
    success = generate_model_input()
    # tips = predict_matches('randomForrest', input_df)
    # for tip in tips:
    #     print_formatted_tip(tip)
    if success: 
        cprint((f"===================\n", 'green', None, 'bright'))
        cprint((f" Tipping complete!", 'green', None, 'bright'))
        cprint((f"\n===================\n", 'green', None, 'bright'))