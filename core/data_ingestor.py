from utils import (
    get_match_player_stats,
    get_round_ladder,
    get_round_matches,
    get_season_rounds,
    get_seasons,
    get_team_players,
    get_teams,
    get_venues,
    create_db_with_schema,
    get_db_connection,
    get_match_lineups
)

import time
from tqdm import tqdm

def process_team(team_data, insert_teams, update_teams, cursor):
    afl_id = team_data.get('id', None)
    cd_id = team_data.get('providerId', None)
    name = team_data.get('name', None)
    abbrev = team_data.get('abbreviation', None)
    nickname = team_data.get('nickname', None)
    team_metadata = team_data.get('metadata', None)
    home_venue = team_metadata.get('homeVenue', None)

    exists_query = """
        SELECT id FROM team WHERE afl_id = ?
    """
    cursor.execute(exists_query, (afl_id,))
    exists = cursor.fetchone()
    if not exists:
        insert_teams.append((afl_id, cd_id, name, abbrev, nickname, home_venue))
    else:
        update_teams.append((cd_id, name, abbrev, nickname, home_venue, afl_id))

    return insert_teams, update_teams


def process_all_teams():
    teams_json = get_teams()
    insert_teams = []
    update_teams = []
    conn, cursor = get_db_connection()
    for team_data in tqdm(teams_json, desc="Processing teams", unit="team"):
        insert_teams, update_teams = process_team(team_data, insert_teams, update_teams, cursor)
    team_insert_query = """
        INSERT INTO team (afl_id, cd_id, name, abbrev, nickname, home_venue)
        VALUES (?, ?, ?, ?, ?, ?)
    """
    team_update_query = """
        UPDATE team
        SET cd_id = ?, name = ?, abbrev = ?, nickname = ?, home_venue = ?
        WHERE afl_id = ?
    """
    if len(insert_teams):
        cursor.executemany(team_insert_query, insert_teams)
    if len(update_teams):
        cursor.executemany(team_update_query, update_teams)
    conn.commit()
    conn.close()


def process_venue(venue_data, insert_venues, update_venues, cursor):
    afl_id = venue_data.get('id', None)
    cd_id = venue_data.get('providerId', None)
    name = venue_data.get('name', None)
    abbrev = venue_data.get('abbreviation', None)
    location = venue_data.get('location', None)
    state = venue_data.get('state', None)
    timezone = venue_data.get('timezone', None)

    exists_query = """
        SELECT id FROM venue WHERE afl_id = ?
    """
    cursor.execute(exists_query, (afl_id,))
    exists = cursor.fetchone()
    if not exists:
        insert_venues.append((afl_id, cd_id, name, abbrev, location, state, timezone))
        
    else:
        update_venues.append((cd_id, name, abbrev, location, state, timezone, afl_id))
    
    return insert_venues, update_venues

def process_all_venues():
    venues_json = get_venues()

    insert_venues = []
    update_venues = []
    conn, cursor = get_db_connection()
    for venue_data in tqdm(venues_json, desc="Processing venues", unit="venue"):
        insert_venues, update_venues = process_venue(venue_data, insert_venues, update_venues, cursor)
    
    venue_insert_query = """
        INSERT INTO venue (afl_id, cd_id, name, abbrev, location, state, timezone)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    venue_update_query = """
        UPDATE venue
        SET cd_id = ?, name = ?, abbrev = ?, location = ?, state = ?, timezone = ?
        WHERE afl_id = ?
    """
    
    if len(insert_venues):
        cursor.executemany(venue_insert_query, insert_venues)
    if len(update_venues):
        cursor.executemany(venue_update_query, update_venues)
    conn.commit()
    conn.close()

def process_season(season_data, index, insert_seasons, update_seasons, cursor):
    afl_id = season_data.get('id', None)
    cd_id = season_data.get('providerId', None)
    season_year = 2012 + index

    exists_query = """
        SELECT id FROM season WHERE afl_id = ?
    """
    cursor.execute(exists_query, (afl_id,))
    exists = cursor.fetchone()
    if not exists:
        insert_seasons.append((afl_id, cd_id, season_year))
    else:
        update_seasons.append((cd_id, season_year, afl_id))
    return insert_seasons, update_seasons
    
def process_all_seasons():
    seasons_json = get_seasons()

    insert_seasons = []
    update_seasons = []
    conn, cursor = get_db_connection()
    for i in tqdm(range(len(seasons_json)), desc="Processing seasons", unit="season"):
        insert_seasons, update_seasons = process_season(seasons_json[i], i, insert_seasons, update_seasons, cursor)
    
    season_insert_query = """
        INSERT INTO season (afl_id, cd_id, season_year)
        VALUES (?, ?, ?)
    """
    season_update_query = """
        UPDATE season
        SET cd_id = ?, season_year = ?
        WHERE afl_id = ?
    """
    
    if len(insert_seasons):
        cursor.executemany(season_insert_query, insert_seasons)
    if len(update_seasons):
        cursor.executemany(season_update_query, update_seasons)
    conn.commit()
    conn.close()

def process_player(player_data, season_local_id, team_player_inserts, team_player_updates, cursor):
    player = player_data.get('player')
    team = player_data.get('team')
    given_name = player.get('givenName', None)
    surname = player.get('surname', None)
    cd_id = player.get('playerId', None)
    jumper = player.get('jumper', None)
    position = player.get('playerPosition', None)
    team_cd_id = team.get('teamId', None)
    
    team_query = """
        SELECT id FROM team WHERE cd_id = ?
    """
    cursor.execute(team_query, (team_cd_id,))
    team_id = cursor.fetchone()['id']

    exsiting_player_query = """
        SELECT id FROM player WHERE cd_id = ?
    """
    cursor.execute(exsiting_player_query, (cd_id,))
    player_id = cursor.fetchone()

    if player_id is None:
        player_insert_query = """
            INSERT INTO player (cd_id, given_name, surname)
            VALUES (?, ?, ?)
        """
        cursor.execute(player_insert_query, (cd_id, given_name, surname))
        player_id = cursor.lastrowid
    else:
        player_id = player_id['id']
    
    existing_team_player_query = """
        SELECT jumper FROM team_player
        WHERE team_id = ? AND player_id = ? AND season_id = ?
    """
    cursor.execute(existing_team_player_query, (team_id, player_id, season_local_id))
    existing_team_player = cursor.fetchone()

    if existing_team_player is None:
        team_player_inserts.append((team_id, player_id, season_local_id, jumper, position))
    else:
        team_player_updates.append((jumper, position, team_id, player_id, season_local_id))
    
    return team_player_inserts, team_player_updates
    

def process_all_players():
    team_player_insert_query = """
        INSERT INTO team_player (team_id, player_id, season_id, jumper, position)
        VALUES (?, ?, ?, ?, ?)
    """
    team_player_update_query = """
        UPDATE team_player
        SET jumper = ?, position = ?
        WHERE team_id = ? AND player_id = ? AND season_id = ?
    """
    conn, cursor = get_db_connection()
    seasons_query = """
        SELECT id, cd_id FROM season
    """
    cursor.execute(seasons_query)
    seasons = cursor.fetchall()

    team_player_inserts = []
    team_player_updates = []
    for season_ids in tqdm(seasons, desc="Processing season teams", unit="season"):
        players_json = get_team_players(season_ids['cd_id'])
        for player_data in players_json:
            team_player_inserts, team_player_updates = process_player(player_data, season_ids['id'], team_player_inserts, team_player_updates, cursor)
    
    if len(team_player_inserts):
        cursor.executemany(team_player_insert_query, team_player_inserts)
    if len(team_player_updates):
        cursor.executemany(team_player_update_query, team_player_updates)
    conn.commit()
    conn.close()

def process_season_round(round_data, season_local_id, insert_rounds, update_rounds, cursor):
    afl_id = round_data.get('id', None)
    cd_id = round_data.get('providerId', None)
    round_number = round_data.get('roundNumber', None)
    abbrev = round_data.get('abbreviation', None)
    is_finals = abbrev not in ["OR"] and not abbrev.startswith("Rd")

    exists_query = """
        SELECT id FROM season_round WHERE afl_id = ?
    """
    cursor.execute(exists_query, (afl_id,))
    exists = cursor.fetchone()

    if not exists:
        insert_rounds.append((afl_id, cd_id, season_local_id, round_number, abbrev, is_finals))
    else:
        update_rounds.append((cd_id, season_local_id, round_number, abbrev, is_finals, afl_id))
        
    return insert_rounds, update_rounds

def process_all_season_rounds():
    conn, cursor = get_db_connection()
    seasons_query = """
        SELECT id, afl_id FROM season
    """
    cursor.execute(seasons_query)
    seasons = cursor.fetchall()

    insert_rounds = []
    update_rounds = []
    for season_ids in tqdm(seasons, desc="Processing season rounds", unit="season"):
        rounds_json = get_season_rounds(season_ids['afl_id'])
        if rounds_json is None:
            break
        for round_data in rounds_json:
            insert_rounds, update_rounds = process_season_round(round_data, season_ids['id'], insert_rounds, update_rounds, cursor)
    
    round_insert_query = """
        INSERT INTO season_round (afl_id, cd_id, season_id, round_number, abbrev, is_finals)
        VALUES (?, ?, ?, ?, ?, ?)
    """
    round_update_query = """
        UPDATE season_round
        SET cd_id = ?, season_id = ?, round_number = ?, abbrev = ?, is_finals = ?
        WHERE afl_id = ?
    """
    if len(insert_rounds):
        cursor.executemany(round_insert_query, insert_rounds)
    if len(update_rounds):
        cursor.executemany(round_update_query, update_rounds)
    conn.commit()
    conn.close()

def process_round_ladder(ladder_data, season_round_id, insert_ladders, update_ladders, cursor):
    position = ladder_data.get('position', None)
    played = ladder_data.get('played', 0)
    points_for = ladder_data.get('pointsFor', 0)
    points_against = ladder_data.get('pointsAgainst', 0)
    min_score = ladder_data.get('minScore', 0)
    max_score = ladder_data.get('maxScore', 0)
    avg_win_margin = ladder_data.get('avgWinMargin', 0)
    avg_loss_margin = ladder_data.get('avgLossMargin', 0)
    players_used = ladder_data.get('players_used', 0)
    round_played = ladder_data.get('playedThisRound', 0)
    
    quarters_data = ladder_data.get('quartersWon', None)
    if quarters_data is None:
        win_q1 = 0
        win_q2 = 0
        win_q3 = 0
        win_q4 = 0
    else:
        win_q1 = quarters_data.get('winQ1', 0)
        win_q2 = quarters_data.get('winQ2', 0)
        win_q3 = quarters_data.get('winQ3', 0)
        win_q4 = quarters_data.get('winQ4', 0)

    this_season_agg = ladder_data.get('thisSeasonRecord', None)
    agg_points = this_season_agg.get('aggregatePoints', 0)
    percentage = this_season_agg.get('percentage', 0)

    win_data = this_season_agg.get('winLossRecord', None)
    wins = win_data.get('wins', 0)
    losses = win_data.get('losses', 0)
    draws = win_data.get('draws', 0)

    team_data = ladder_data.get('team', None)
    team_afl_id = team_data.get('id')

    team_query = """
        SELECT id FROM team where afl_id = ?
    """
    cursor.execute(team_query, (team_afl_id,))
    team_id = cursor.fetchone()[0]

    exists_query = """
        SELECT team_id FROM team_ladder_round WHERE season_round_id = ?
            AND team_id = ?
    """
    cursor.execute(exists_query, (season_round_id, team_id))
    exists = cursor.fetchone()

    if exists is None:
        insert_ladders.append((season_round_id, team_id, position, played, points_for, points_against, min_score,
                                        max_score, avg_win_margin, avg_loss_margin, players_used, win_q1, win_q2,
                                        win_q3, win_q4, round_played, agg_points, wins, losses, draws, percentage))
    else:
        update_ladders.append( (position, played, points_for, points_against, min_score, max_score, avg_win_margin,
                                        avg_loss_margin, players_used, win_q1, win_q2, win_q3, win_q4, round_played, agg_points,
                                        wins, losses, draws, percentage, season_round_id, team_id))
    
    return insert_ladders, update_ladders

def process_all_ladder_rounds():
    conn, cursor = get_db_connection()
    season_rounds_query = """
        SELECT sr.id as id, sr.afl_id as afl_id, s.afl_id as season_afl_id
        FROM season_round sr
        JOIN season s ON s.id = sr.season_id
        JOIN match m ON m.season_round_id = sr.id
        WHERE sr.is_finals != 1
        GROUP BY sr.id
        HAVING SUM(m.concluded) > 0
    """
    cursor.execute(season_rounds_query)
    season_rounds = cursor.fetchall()
    insert_ladders = []
    update_ladders = []
    for season_round_ids in tqdm(season_rounds, desc="Processing round ladders", unit="round"):
        ladder_json = get_round_ladder(season_round_ids['season_afl_id'], season_round_ids['afl_id'])
        if ladder_json is None:
            break
        for ladder_data in ladder_json:
            insert_ladders, update_ladders = process_round_ladder(ladder_data, season_round_ids['id'], insert_ladders, update_ladders, cursor)
    
    ladder_insert_query = """
        INSERT INTO team_ladder_round
            (season_round_id, team_id, position, played, points_for, points_against, 
                min_score, max_score, avg_win_margin, avg_loss_margin, players_used,
                win_q1, win_q2, win_q3, win_q4, round_played, agg_points, wins,
                losses, draws, percentage)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    ladder_update_query = """
        UPDATE team_ladder_round
        SET
            position = ?,
            played = ?,
            points_for = ?,
            points_against = ?,
            min_score = ?,
            max_score = ?,
            avg_win_margin = ?,
            avg_loss_margin = ?,
            players_used = ?,
            win_q1 = ?,
            win_q2 = ?,
            win_q3 = ?,
            win_q4 = ?,
            round_played = ?,
            agg_points = ?,
            wins = ?,
            losses = ?,
            draws = ?,
            percentage = ?
        WHERE season_round_id = ? AND team_id = ?
    """

    if len(insert_ladders):
        cursor.executemany(ladder_insert_query, insert_ladders)
    if len(update_ladders):
        cursor.executemany(ladder_update_query, update_ladders)
    
    conn.commit()
    conn.close()

def process_match(match_data, season_round_id, match_team_inserts, match_team_updates, cursor):
    afl_id = match_data.get('id', None)
    cd_id = match_data.get('providerId', None)
    start_time = match_data.get('utcStartTime', None)
    if start_time is not None:
        start_time = start_time[:19].replace('T', ' ')
    status = match_data.get('status', None)
    concluded = status == 'CONCLUDED'

    venue_data = match_data.get('venue', None)
    venue_afl_id = venue_data.get('id')
    
    home_data = match_data.get('home', None)
    home_team_data = home_data.get('team', None)
    home_team_afl_id = home_team_data.get('id', None)

    home_score_data = home_data.get('score', None)
    if home_score_data is None:
        home_goals = 0
        home_behinds = 0
        home_total = 0
    else:
        home_goals = home_score_data.get('goals', 0)
        home_behinds = home_score_data.get('behinds', 0)
        home_total = home_score_data.get('totalScore', 0)

    away_data = match_data.get('away', None)
    away_team_data = away_data.get('team', None)
    away_team_afl_id = away_team_data.get('id', None)

    away_score_data = away_data.get('score', None)
    if away_score_data is None:
        away_goals = 0
        away_behinds = 0
        away_total = 0
    else:
        away_goals = away_score_data.get('goals', 0)
        away_behinds = away_score_data.get('behinds', 0)
        away_total = away_score_data.get('totalScore', 0)

    home_win = home_total > away_total
    away_win = away_total > home_total

    home_percentage = round((home_total/away_total) * 100, 2) if away_total != 0 else 0
    away_percentage = round((away_total/home_total) * 100, 2) if home_total != 0 else 0
    
    draw = home_total == away_total

    venue_query = """
        SELECT id FROM venue WHERE afl_id = ?
    """
    cursor.execute(venue_query, (venue_afl_id,))
    venue_id = cursor.fetchone()[0]

    home_query = """
        SELECT id FROM team WHERE afl_id = ?
    """
    cursor.execute(home_query, (home_team_afl_id,))
    home_id = cursor.fetchone()[0]

    away_query = """
        SELECT id FROM team WHERE afl_id = ?
    """
    cursor.execute(away_query, (away_team_afl_id,))
    away_id = cursor.fetchone()[0]

    exists_query = """
        SELECT id FROM match WHERE afl_id = ?
    """
    cursor.execute(exists_query, (afl_id,))
    match_exists = cursor.fetchone()

    if match_exists is None:
        match_insert_query = """
            INSERT INTO match (afl_id, cd_id, season_round_id, start_time, venue_id, concluded)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        cursor.execute(match_insert_query, (afl_id, cd_id, season_round_id, start_time, venue_id, concluded))
        match_id = cursor.lastrowid
    else:
        match_update_query = """
            UPDATE match
            SET
                cd_id = ?,
                season_round_id = ?,
                start_time = ?,
                venue_id = ?,
                concluded = ?
            WHERE afl_id = ?
        """
        cursor.execute(match_update_query, (cd_id, season_round_id, start_time, venue_id, concluded, afl_id))
        cursor.execute("SELECT id FROM match WHERE afl_id = ?", (afl_id,))
        match_id = cursor.fetchone()[0]
    home_exists_query = """
        SELECT match_id FROM match_team WHERE match_id = ? AND team_id = ?
    """
    cursor.execute(home_exists_query, (match_id, home_id))
    home_exists = cursor.fetchone()

    if home_exists is None:
        match_team_inserts.append((match_id, home_id, away_id, True, home_goals,
                                            home_behinds, home_total, home_percentage, home_win, draw))
    else:
        match_team_updates.append((away_id, True, home_goals, home_behinds, home_total,
                                            home_percentage, home_win, draw, match_id, home_id))

    away_exists_query = """
        SELECT match_id FROM match_team WHERE match_id = ? AND team_id = ?
    """
    cursor.execute(away_exists_query, (match_id, away_id))
    away_exists = cursor.fetchone()

    if away_exists is None:
        match_team_inserts.append((match_id, away_id, home_id, False, away_goals,
                                            away_behinds, away_total, away_percentage, away_win, draw))
    else:
        match_team_updates.append((home_id, False, away_goals, away_behinds, away_total,
                                            away_percentage, away_win, draw, match_id, away_id))
        
    return match_team_inserts, match_team_updates

def process_all_matches():
    conn, cursor = get_db_connection()
    match_team_insert_query = """
        INSERT INTO match_team (match_id, team_id, opponent_id, is_home, goals,
            behinds, total_score, percentage, win, draw)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    match_team_update_query = """
        UPDATE match_team
        SET 
            opponent_id = ?,
            is_home = ?,
            goals = ?,
            behinds = ?,
            total_score = ?,
            percentage = ?,
            win = ?,
            draw = ?
        WHERE match_id = ? AND team_id = ?
    """

    season_rounds_query = """
        SELECT sr.round_number as round_number, s.afl_id as season_afl_id, sr.id as id
        FROM season_round sr
        JOIN season s
            ON s.id = sr.season_id
    """
    cursor.execute(season_rounds_query)
    season_rounds = cursor.fetchall()
    
    match_team_inserts = []
    match_team_updates = []
    for season_round_ids in tqdm(season_rounds, desc="Processing round matches", unit="round"):
        matches_json = get_round_matches(season_round_ids['season_afl_id'], season_round_ids['round_number'])
        if matches_json is None:
            return
        for match_data in matches_json:
            match_team_inserts, match_team_updates = process_match(match_data, season_round_ids['id'], match_team_inserts, match_team_updates, cursor)

    if len(match_team_inserts):
        cursor.executemany(match_team_insert_query, match_team_inserts)
    if len(match_team_updates):
        cursor.executemany(match_team_update_query, match_team_updates)
    
    conn.commit()
    conn.close()

def process_match_player(player_data, match_id, match_player_inserts, match_player_updates, cursor):
    team_cd_id = player_data.get('teamId', None)
    player_stats_data = player_data.get('playerStats', None)
    stats_data = player_stats_data.get('stats', None)

    goals = stats_data.get('goals', 0)
    behinds = stats_data.get('behinds', 0)
    super_goals = stats_data.get('superGoals', 0)
    kicks = stats_data.get('kicks', 0)
    handballs = stats_data.get('handballs', 0)
    disposals = stats_data.get('disposals', 0)
    marks = stats_data.get('marks', 0)
    bounces = stats_data.get('bounces', 0)
    tackles = stats_data.get('tackles', 0)
    contested_possessions = stats_data.get('contestedPossessions', 0)
    uncontested_possessions = stats_data.get('uncontestedPossessions', 0)
    total_possessions = stats_data.get('totalPossessions', 0)
    inside_50s = stats_data.get('inside50s', 0)
    marks_inside_50 = stats_data.get('marksInside50', 0)
    contested_marks = stats_data.get('contestedMarks', 0)
    hitouts = stats_data.get('hitouts', 0)
    one_percenters = stats_data.get('onePercenters', 0)
    disposal_efficiency = stats_data.get('disposalEfficiency', 0)
    clangers = stats_data.get('clangers', 0)
    frees_for = stats_data.get('freesFor', 0)
    frees_against = stats_data.get('freesAgainst', 0)
    dream_team_points = stats_data.get('dreamTeamPoints', 0)

    clearances_data = stats_data.get('clearances', None)
    centre_clearances = clearances_data.get('centreClearances', 0)
    stoppage_clearances = clearances_data.get('stoppageClearances', 0)
    total_clearances = clearances_data.get('totalClearances', 0)

    rebound_50s = stats_data.get('rebound50s', 0)
    goal_assists = stats_data.get('goalAssists', 0)
    goal_accuracy = stats_data.get('goalAccuracy', 0)
    rating_points = stats_data.get('ratingPoints', 0)
    ranking = stats_data.get('ranking', 0)
    turnovers = stats_data.get('turnovers', 0)
    intercepts = stats_data.get('intercepts', 0)
    tackles_inside_50 = stats_data.get('tacklesInside50', 0)
    shots_at_goal = stats_data.get('shotsAtGoal', 0)
    goal_efficiency = stats_data.get('goalEfficiency', 0)
    shot_efficiency = stats_data.get('shotEfficiency', 0)
    interchange_counts = stats_data.get('interchangeCounts', 0)
    score_involvements = stats_data.get('scoreInvolvements', 0)
    metres_gained = stats_data.get('metresGained', 0)

    extended_stats_data = stats_data.get('extendedStats', None)
    if extended_stats_data is None:
        extended_stats_data = {}
    effective_kicks = extended_stats_data.get('effectiveKicks', 0)
    kick_efficiency = extended_stats_data.get('kickEfficiency', 0)
    kick_to_handball_ratio = extended_stats_data.get('kickToHandballRatio', 0)
    effective_disposals = extended_stats_data.get('effectiveDisposals', 0)
    marks_on_lead = extended_stats_data.get('marksOnLead', 0)
    intercept_marks = extended_stats_data.get('interceptMarks', 0)
    contested_possession_rate = extended_stats_data.get('contestedPossessionRate', 0)
    hitouts_to_advantage = extended_stats_data.get('hitoutsToAdvantage', 0)
    hitout_win_percentage = extended_stats_data.get('hitoutWinPercentage', 0)
    hitout_to_advantage_rate = extended_stats_data.get('hitoutToAdvantageRate', 0)
    ground_ball_gets = extended_stats_data.get('groundBallGets', 0)
    f50_ground_ball_gets = extended_stats_data.get('f50GroundBallGets', 0)
    score_launches = extended_stats_data.get('scoreLaunches', 0)
    pressure_acts = extended_stats_data.get('pressureActs', 0)
    def_half_pressure_acts = extended_stats_data.get('defHalfPressureActs', 0)
    spoils = extended_stats_data.get('spoils', 0)
    ruck_contests = extended_stats_data.get('ruckContests', 0)
    contest_def_one_on_ones = extended_stats_data.get('contestDefOneOnOnes', 0)
    contest_def_losses = extended_stats_data.get('contestDefLosses', 0)
    contest_def_loss_percentage = extended_stats_data.get('contestDefLossPercentage', 0)
    contest_off_one_on_ones = extended_stats_data.get('contestOffOneOnOnes', 0)
    contest_off_wins = extended_stats_data.get('contestOffWins', 0)
    contest_off_wins_percentage = extended_stats_data.get('contestOffWinsPercentage', 0)
    centre_bounce_attendances = extended_stats_data.get('centreBounceAttendances', 0)
    kickins = extended_stats_data.get('kickins', 0)
    kickins_playon = extended_stats_data.get('kickinsPlayon', 0)

    player_info_data = player_stats_data.get('player', None)
    player_cd_id = player_info_data.get('playerId', None)

    team_query = """
        SELECT id FROM team WHERE cd_id = ?
    """
    cursor.execute(team_query, (team_cd_id,))
    team_id = cursor.fetchone()[0]

    player_query = """
        SELECT id FROM player WHERE cd_id = ?
    """
    cursor.execute(player_query, (player_cd_id,))
    player_id = cursor.fetchone()[0]

    exists_query = """
        SELECT player_id FROM match_player
        WHERE match_id = ? AND team_id = ? AND player_id = ?
    """
    cursor.execute(exists_query, (match_id, team_id, player_id))
    exists = cursor.fetchone()

    if exists is None:
        match_player_inserts.append(( match_id, player_id, team_id, goals, behinds, super_goals, kicks, handballs, disposals,
            marks, bounces, tackles, contested_possessions, uncontested_possessions, total_possessions,
            inside_50s, marks_inside_50, contested_marks, hitouts, one_percenters, disposal_efficiency,
            clangers, frees_for, frees_against, dream_team_points, centre_clearances, stoppage_clearances,
            total_clearances, rebound_50s, goal_assists, goal_accuracy, rating_points, ranking, turnovers,
            intercepts, tackles_inside_50, shots_at_goal, goal_efficiency, shot_efficiency, interchange_counts,
            score_involvements, metres_gained, effective_kicks, kick_efficiency, kick_to_handball_ratio,
            effective_disposals, marks_on_lead, intercept_marks, contested_possession_rate,
            hitouts_to_advantage, hitout_win_percentage, hitout_to_advantage_rate, ground_ball_gets,
            f50_ground_ball_gets, score_launches, pressure_acts, def_half_pressure_acts, spoils,
            ruck_contests, contest_def_one_on_ones, contest_def_losses, contest_def_loss_percentage,
            contest_off_one_on_ones, contest_off_wins, contest_off_wins_percentage, centre_bounce_attendances,
            kickins, kickins_playon))
        
    else:
        match_player_updates.append((goals, behinds, super_goals, kicks, handballs, disposals,
            marks, bounces, tackles, contested_possessions, uncontested_possessions,
            total_possessions, inside_50s, marks_inside_50, contested_marks, hitouts,
            one_percenters, disposal_efficiency, clangers, frees_for, frees_against,
            dream_team_points, centre_clearances, stoppage_clearances, total_clearances,
            rebound_50s, goal_assists, goal_accuracy, rating_points, ranking, turnovers,
            intercepts, tackles_inside_50, shots_at_goal, goal_efficiency, shot_efficiency,
            interchange_counts, score_involvements, metres_gained, effective_kicks,
            kick_efficiency, kick_to_handball_ratio, effective_disposals, marks_on_lead,
            intercept_marks, contested_possession_rate, hitouts_to_advantage, hitout_win_percentage,
            hitout_to_advantage_rate, ground_ball_gets, f50_ground_ball_gets, score_launches,
            pressure_acts, def_half_pressure_acts, spoils, ruck_contests, contest_def_one_on_ones,
            contest_def_losses, contest_def_loss_percentage, contest_off_one_on_ones,
            contest_off_wins, contest_off_wins_percentage, centre_bounce_attendances, kickins, kickins_playon,
            match_id, player_id, team_id))
    
    return match_player_inserts, match_player_updates

def process_all_match_players():
    conn, cursor = get_db_connection()
    match_player_insert_query = """
        INSERT INTO match_player (
            match_id, player_id, team_id, goals, behinds, super_goals, kicks, handballs, disposals,
            marks, bounces, tackles, contested_possessions, uncontested_possessions, total_possessions,
            inside_50s, marks_inside_50, contested_marks, hitouts, one_percenters, disposal_efficiency,
            clangers, frees_for, frees_against, dream_team_points, centre_clearances, stoppage_clearances,
            total_clearances, rebound_50s, goal_assists, goal_accuracy, rating_points, ranking, turnovers,
            intercepts, tackles_inside_50, shots_at_goal, goal_efficiency, shot_efficiency, interchange_counts,
            score_involvements, metres_gained, effective_kicks, kick_efficiency, kick_to_handball_ratio,
            effective_disposals, marks_on_lead, intercept_marks, contested_possession_rate,
            hitouts_to_advantage, hitout_win_percentage, hitout_to_advantage_rate, ground_ball_gets,
            f50_ground_ball_gets, score_launches, pressure_acts, def_half_pressure_acts, spoils,
            ruck_contests, contest_def_one_on_ones, contest_def_losses, contest_def_loss_percentage,
            contest_off_one_on_ones, contest_off_wins, contest_off_wins_percentage, centre_bounce_attendances,
            kickins, kickins_playon
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?
        );
    """
    match_player_update_query = """
        UPDATE match_player
        SET
            goals = ?, behinds = ?, super_goals = ?, kicks = ?, handballs = ?, disposals = ?,
            marks = ?, bounces = ?, tackles = ?, contested_possessions = ?, uncontested_possessions = ?,
            total_possessions = ?, inside_50s = ?, marks_inside_50 = ?, contested_marks = ?, hitouts = ?,
            one_percenters = ?, disposal_efficiency = ?, clangers = ?, frees_for = ?, frees_against = ?,
            dream_team_points = ?, centre_clearances = ?, stoppage_clearances = ?, total_clearances = ?,
            rebound_50s = ?, goal_assists = ?, goal_accuracy = ?, rating_points = ?, ranking = ?, turnovers = ?,
            intercepts = ?, tackles_inside_50 = ?, shots_at_goal = ?, goal_efficiency = ?, shot_efficiency = ?,
            interchange_counts = ?, score_involvements = ?, metres_gained = ?, effective_kicks = ?,
            kick_efficiency = ?, kick_to_handball_ratio = ?, effective_disposals = ?, marks_on_lead = ?,
            intercept_marks = ?, contested_possession_rate = ?, hitouts_to_advantage = ?, hitout_win_percentage = ?,
            hitout_to_advantage_rate = ?, ground_ball_gets = ?, f50_ground_ball_gets = ?, score_launches = ?,
            pressure_acts = ?, def_half_pressure_acts = ?, spoils = ?, ruck_contests = ?, contest_def_one_on_ones = ?,
            contest_def_losses = ?, contest_def_loss_percentage = ?, contest_off_one_on_ones = ?,
            contest_off_wins = ?, contest_off_wins_percentage = ?, centre_bounce_attendances = ?, kickins = ?, kickins_playon = ?
        WHERE match_id = ? AND player_id = ? AND team_id = ?
    """

    matches_query = """
        SELECT id, cd_id FROM match WHERE concluded = TRUE
    """
    cursor.execute(matches_query)
    matches = cursor.fetchall()

    match_player_inserts = []
    match_player_updates = []
    for match_ids in tqdm(matches, desc="Processing match players", unit="match"):
        try:
            match_players_json = get_match_player_stats(match_ids['cd_id'])
        except Exception as e:
            print(f'Match fetch exception: {e}')
            print('Retrying after 30 seconds')
            time.sleep(30)
            match_players_json = get_match_player_stats(match_ids['cd_id'])

        if match_players_json is None:
            break
        players_json = match_players_json.get('homeTeamPlayerStats', None)
        if players_json is None:
            print(f'No player data for match {match_ids['id']}, continuing')
            continue
        match_away_players_json = match_players_json.get('awayTeamPlayerStats', None)
        if match_away_players_json is not None:
            players_json += match_away_players_json

        for player_data in players_json:
            match_player_inserts, match_player_updates = process_match_player(player_data, match_ids['id'], match_player_inserts, match_player_updates, cursor)

    if len(match_player_inserts):
        cursor.executemany(match_player_insert_query, match_player_inserts)
    if len(match_player_updates):
        cursor.executemany(match_player_update_query, match_player_updates)
    conn.commit()
    conn.close()

def process_home_venues():
    conn, cursor = get_db_connection()
    
    teams_query = """
        SELECT id, home_venue
        FROM team
    """
    cursor.execute(teams_query)
    teams = cursor.fetchall()

    team_venue_updates = []
    for team in tqdm(teams, desc="Processing team venues", unit="team"):
        team_venue = team['home_venue']
        venue_query = """
            SELECT id FROM venue WHERE name COLLATE NOCASE = ?
        """
        cursor.execute(venue_query, (team_venue,))
        venue_id = cursor.fetchone()[0]
        team_venue_updates.append((venue_id, team['id']))
    
    update_query = """
        UPDATE team
        SET home_venue_id = ?
        WHERE id = ?
    """
    cursor.executemany(update_query, team_venue_updates)
    conn.commit()
    conn.close()

def get_team_assets():
    conn, cursor = get_db_connection()
    teams_query = """
        SELECT id
        FROM team
    """
    cursor.execute(teams_query)
    teams = cursor.fetchall()
    latest_matches = []
    for team in tqdm(teams, desc="Processing team assets", unit="team"):
        latest_match_query = """
            SELECT m.cd_id
            FROM match_team mt
            JOIN  match m ON mt.match_id = m.id
            JOIN season_round sr ON sr.id = m.season_round_id
            WHERE concluded = 1
            AND sr.is_finals = 0
            AND team_id = ?
            ORDER BY datetime(m.start_time) DESC
            LIMIT 1
        """
        cursor.execute(latest_match_query, (team['id'],))
        match_cd_id = cursor.fetchone()[0]
        if match_cd_id not in latest_matches:
            latest_matches.append(match_cd_id)


    asset_insert_statement = """
        UPDATE team
        SET badge_asset_url = ?
        WHERE cd_id = ?
    """

    for match_cd_id in latest_matches:
        match_lineups = get_match_lineups(match_cd_id)
        home_team = match_lineups['match']['homeTeam']
        away_team = match_lineups['match']['awayTeam']

        cursor.execute(asset_insert_statement, (home_team['badgeAssetURL'], home_team['teamId'],))
        cursor.execute(asset_insert_statement, (away_team['badgeAssetURL'], away_team['teamId'],))

    conn.commit()
    conn.close()
    
def create_and_populate_db():
    create_db_with_schema()
    process_all_seasons()
    process_all_teams()
    process_all_venues()
    process_home_venues()
    process_all_players()
    process_all_season_rounds()
    process_all_ladder_rounds()
    process_all_matches()
    process_all_match_players()
    get_team_assets()