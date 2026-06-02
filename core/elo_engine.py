import math

from utils import get_db_connection
from tqdm import tqdm

# Parameters
B = 0.004002
K = 67.559
CARRY = 0.70628

def calculate_elo_prediction(elo1, elo2):
    return 1 / (1 + 10 ** (-1 * (elo1 - elo2) / 400))

def calculate_actual_result(score1, score2):
    return 1 / (1 + math.exp(-1*(B * (score1 - score2))))

def calculate_elo_change(result, prediction):
    return K * (result - prediction)

def update_elos(elo1, score1, elo2, score2):
    elo1_new = elo1 + calculate_elo_change(
        calculate_actual_result(score1, score2),
        calculate_elo_prediction(elo1, elo2)
    )
    elo2_new = elo2 + calculate_elo_change(
        calculate_actual_result(score2, score1),
        calculate_elo_prediction(elo2, elo1)
    )
    return elo1_new, elo2_new

def update_elo_for_next_season(elo):
    return elo * CARRY + 1500 * (1 - CARRY)

def initialise_team_elos():
    _, cursor = get_db_connection()
    teams_query = """
        SELECT id FROM team
    """
    cursor.execute(teams_query)
    initial_elos = {row['id']: 1500 for row in cursor.fetchall()}
    return initial_elos

def update_round_elos(season_round_id, elos):
    update_vars = []
    for team_id in elos:
        update_vars.append((round(elos[team_id], 2), season_round_id, team_id))
    
    conn, cursor = get_db_connection()
    update_query = """
        UPDATE team_ladder_round
        SET elo = ?
        WHERE season_round_id = ?
            AND team_id = ?
    """
    cursor.executemany(update_query, update_vars)
    conn.commit()

def process_elos():
    elos = initialise_team_elos()
    conn, cursor = get_db_connection()
    seasons_query = """
        SELECT id FROM season ORDER BY season_year ASC
    """
    cursor.execute(seasons_query)
    seasons = cursor.fetchall()

    for season in tqdm(seasons, desc="Running elo engine", unit="season"):
        rounds_query = """
            SELECT id FROM season_round WHERE season_id = ? AND is_finals != 1 ORDER BY round_number ASC
        """
        cursor.execute(rounds_query, (season['id'],))
        season_rounds = cursor.fetchall()
        
        for season_round in season_rounds:
            matches_query = """
                SELECT mt1.team_id AS home_id, mt1.total_score as home_score,
                    mt2.team_id as away_id, mt2.total_score as away_score
                FROM match m
                JOIN match_team mt1 ON mt1.match_id = m.id AND mt1.is_home = 1
                JOIN match_team mt2 ON mt2.match_id = m.id AND mt2.is_home = 0
                WHERE m.season_round_id = ? AND m.concluded = TRUE
            """
            cursor.execute(matches_query, (season_round['id'],))
            matches = cursor.fetchall()
            for match in matches:
                home_id = match['home_id']
                away_id = match['away_id']
                elo1 = elos[home_id]
                elo2 = elos[away_id]
                score1 = match['home_score']
                score2 = match['away_score']
                elos[home_id], elos[away_id] = update_elos(elo1, score1, elo2, score2)
            update_round_elos(season_round['id'], elos)
        elos = {team: update_elo_for_next_season(elo) for team, elo in elos.items()}
    conn.close()