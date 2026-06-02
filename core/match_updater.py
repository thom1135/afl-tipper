from datetime import datetime, timedelta, timezone

from utils import get_db_connection, get_match_data, get_match_player_stats, get_round_ladder, cprint, refresh_api_token
from core import process_match, process_match_player, process_round_ladder, process_elos, get_team_assets


def update_match_data():
    refresh_api_token()
    # Match results that need updating (matches are in the past)
    utc_now = datetime.now(timezone.utc)

    cprint((f"\nChecking for match updates...\n", 'cyan', None, 'bright'))
    # Adjust by 3 hours to ensure matches have concluded (since we're comparing to utc start time)
    utc_3h = utc_now - timedelta(hours=3)
    utc_3h_formatted = utc_3h.strftime('%Y-%m-%d %H:%M:%S')

    # Query excludes match with afl_id 847 from 2015, which was never played (is not concluded)
    matches_update_query = """
        SELECT m.id AS 'id', m.cd_id AS 'cd_id', m.afl_id AS 'afl_id', sr.id AS season_round_id, s.afl_id AS 's_afl_id', sr.afl_id AS 'sr_afl_id'
        FROM match m
        JOIN season_round sr ON m.season_round_id = sr.id
        JOIN season s ON sr.season_id = s.id
        WHERE datetime(replace(substr(start_time, 1, 19), 'T', ' ')) < ?
        AND m.concluded =  FALSE AND m.afl_id != 847
        ORDER BY datetime(substr(start_time, 1, 19));
    """

    conn, cursor = get_db_connection()

    cursor.execute(matches_update_query, (utc_3h_formatted,))
    result = cursor.fetchall()

    if not len(result):
        cprint((f"Matches up to date!\n", 'green', None, 'bright'))
        conn.close()
        return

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

    match_team_inserts = []
    match_team_updates = []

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

    match_player_inserts = []
    match_player_updates = []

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

    ladder_rounds = set()

    
    
    cprint((f"Updating {len(result)} matches...\n", 'cyan', None, 'bright'))
    for row in result:
        row_dict = dict(row)
        match_afl_id = row_dict['afl_id']
        season_round_id = row_dict['season_round_id']

        s_afl_id = row_dict['s_afl_id']
        sr_afl_id = row_dict['sr_afl_id']

        if (season_round_id, s_afl_id, sr_afl_id) not in ladder_rounds:
            ladder_rounds.add((season_round_id, s_afl_id, sr_afl_id))

        match_json = get_match_data(match_afl_id)
        match_team_inserts, match_team_updates = process_match(match_json, season_round_id, match_team_inserts, match_team_updates, cursor)
        print(match_team_inserts, match_team_updates)
        match_players_json = get_match_player_stats(row_dict['cd_id'])
        if match_players_json is None:
                break
        players_json = match_players_json.get('homeTeamPlayerStats', None)
        if players_json is None:
            print(f'No player data for match {row_dict['id']}, continuing')
            continue
        match_away_players_json = match_players_json.get('awayTeamPlayerStats', None)
        if match_away_players_json is not None:
            players_json += match_away_players_json
        for player_data in players_json:
                match_player_inserts, match_player_updates = process_match_player(player_data, row_dict['id'], match_player_inserts, match_player_updates, cursor)

    if len(match_team_inserts):
        cursor.executemany(match_team_insert_query, match_team_inserts)
    if len(match_team_updates):
        cursor.executemany(match_team_update_query, match_team_updates)

    if len(match_player_inserts):
            cursor.executemany(match_player_insert_query, match_player_inserts)
    if len(match_player_updates):
        cursor.executemany(match_player_update_query, match_player_updates)

    if len(ladder_rounds):
        insert_ladders = []
        update_ladders = []

        for season_round_id, s_afl_id, sr_afl_id in ladder_rounds:
            ladder_json = get_round_ladder(s_afl_id, sr_afl_id)
            if ladder_json is None:
                break
            for ladder_data in ladder_json:
                insert_ladders, update_ladders = process_round_ladder(ladder_data, season_round_id, insert_ladders, update_ladders, cursor)
        
        if len(insert_ladders):
            cursor.executemany(ladder_insert_query, insert_ladders)
        if len(update_ladders):
            cursor.executemany(ladder_update_query, update_ladders)

    conn.commit()
    conn.close()

    process_elos()
    get_team_assets()
    cprint((f"Matches up to date!\n", 'green', None, 'normal'))

