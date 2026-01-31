#!/usr/bin/env python3
"""
PWHL Analytics Data Pipeline
Fetches real data and generates the JSON for the web app
"""

import json
import csv
import urllib.request
import math
from collections import defaultdict

# Team name mapping
TEAMS = {
    '1': {'name': 'Boston Fleet', 'code': 'BOS', 'color': '#FFB81C'},
    '2': {'name': 'Minnesota Frost', 'code': 'MIN', 'color': '#A6192E'},
    '3': {'name': 'Montréal Victoire', 'code': 'MTL', 'color': '#C8102E'},
    '4': {'name': 'New York Sirens', 'code': 'NY', 'color': '#003087'},
    '5': {'name': 'Ottawa Charge', 'code': 'OTT', 'color': '#C69214'},
    '6': {'name': 'Toronto Sceptres', 'code': 'TOR', 'color': '#00205B'}
}

def fetch_api_data(url):
    """Fetch data from HockeyTech API"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as response:
        content = response.read().decode('utf-8')
        
        # Strip JSONP wrapper
        if content.startswith('('):
            content = content[1:]
        if content.endswith(');'):
            content = content[:-2]
        
        # Some endpoints return different formats
        if content.startswith('[{'):
            start = content.find('[{')
            end = content.rfind('}])')
            if end > 0:
                content = content[start:end+2]
        
        return json.loads(content)

def load_csv_data(filepath):
    """Load CSV data"""
    data = []
    with open(filepath, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data

def calculate_xg(shot):
    """Calculate xG for a shot"""
    x = float(shot.get('x_location', 0))
    y = float(shot.get('y_location', 85/2))
    
    # Distance from net (net at x=0, y=42.5)
    distance = math.sqrt((x - 0)**2 + (y - 42.5)**2)
    
    # Base xG by distance
    if distance < 30:
        base = 0.22
    elif distance < 60:
        base = 0.18
    elif distance < 100:
        base = 0.14
    elif distance < 150:
        base = 0.10
    elif distance < 200:
        base = 0.07
    else:
        base = 0.05
    
    # Shot type adjustment
    shot_type = shot.get('shot_type_description', '')
    type_mult = 1.0
    if shot_type == 'Slap':
        type_mult = 1.2
    elif shot_type == 'Tip':
        type_mult = 1.35
    elif shot_type == 'Wrist':
        type_mult = 1.0
    elif shot_type == 'Backhand':
        type_mult = 0.9
    elif shot_type == 'Wrap':
        type_mult = 0.75
    
    # Quality adjustment
    quality = int(shot.get('quality', 5)) if shot.get('quality') else 5
    quality_mult = quality / 5.0
    
    # Situation
    situation_mult = 1.0
    if int(shot.get('power_play', 0)):
        situation_mult = 1.25
    elif int(shot.get('short_handed', 0)):
        situation_mult = 0.85
    
    xg = base * type_mult * quality_mult * situation_mult
    return min(xg, 0.40)

def build_team_stats():
    """Build team statistics with xG"""
    print("Building team stats...")
    
    # Build team stats from schedule data (standings API returns None)
    url = "https://lscluster.hockeytech.com/feed/index.php?feed=modulekit&view=schedule&season_id=8&key=446521baf8c38984&client_code=pwhl"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    
    with urllib.request.urlopen(req, timeout=30) as response:
        content = response.read().decode('utf-8')
        
        if content.startswith('('):
            content = content[1:]
        if content.endswith(');'):
            content = content[:-2]
        
        data = json.loads(content)
    
    # Initialize team records
    team_records = {}
    for team_id, info in TEAMS.items():
        team_records[team_id] = {
            'id': team_id,
            'name': info['name'],
            'code': info['code'],
            'color': info['color'],
            'gp': 0, 'w': 0, 'l': 0, 'otl': 0,
            'gf': 0, 'ga': 0, 'pts': 0,
            'xgf': 0.0, 'xga': 0.0,
            'shots_for': 0, 'shots_against': 0
        }
    
    # Aggregate from schedule
    if 'SiteKit' in data and 'Schedule' in data['SiteKit']:
        for game in data['SiteKit']['Schedule']:
            if game.get('game_status') != 'Final':
                continue
                
            home_id = str(game.get('home_team'))
            away_id = str(game.get('visiting_team'))
            home_goals = int(game.get('home_goal_count', 0))
            away_goals = int(game.get('visiting_goal_count', 0))
            is_ot = game.get('overtime') == '1' or game.get('shootout') == '1'
            
            # Update home team
            if home_id in team_records:
                team_records[home_id]['gp'] += 1
                team_records[home_id]['gf'] += home_goals
                team_records[home_id]['ga'] += away_goals
                
                if home_goals > away_goals:
                    team_records[home_id]['w'] += 1
                    team_records[home_id]['pts'] += 3
                elif is_ot:
                    team_records[home_id]['otl'] += 1
                    team_records[home_id]['pts'] += 1
                else:
                    team_records[home_id]['l'] += 1
            
            # Update away team
            if away_id in team_records:
                team_records[away_id]['gp'] += 1
                team_records[away_id]['gf'] += away_goals
                team_records[away_id]['ga'] += home_goals
                
                if away_goals > home_goals:
                    team_records[away_id]['w'] += 1
                    team_records[away_id]['pts'] += 3
                elif is_ot:
                    team_records[away_id]['otl'] += 1
                    team_records[away_id]['pts'] += 1
                else:
                    team_records[away_id]['l'] += 1
    
    teams = list(team_records.values())
    
    # Sort by points
    teams.sort(key=lambda x: (-x['pts'], x['ga'] - x['gf']))
    for i, team in enumerate(teams):
        team['rank'] = i + 1
    
    # Load play-by-play data for xG
    try:
        goals = load_csv_data('/tmp/pwhl_pbp/goals.csv')
        blocked_shots = load_csv_data('/tmp/pwhl_pbp/blocked_shots.csv')
        
        # Process goals (these went in)
        for goal in goals:
            team_id = str(goal.get('team_id'))
            for team in teams:
                if team['id'] == team_id:
                    team['xgf'] += calculate_xg(goal)
                    team['shots_for'] += 1
        
        # Process blocked shots (attempts that were blocked - count as shots for xG)
        for shot in blocked_shots:
            team_id = str(shot.get('team_id'))
            for team in teams:
                if team['id'] == team_id:
                    team['xgf'] += calculate_xg(shot)
                    team['shots_for'] += 1
                    
            # Also track against the opposing team
            # This is simplified - ideally we'd track opponent from game data
        
        # For xGA, we'd need to match opponent - simplified for now
        # Estimate xGA based on league average shot quality
        for team in teams:
            # Placeholder: would need full opponent matching
            team['xga'] = team['ga'] * 0.95  # Simplified estimate
            team['xgp'] = (team['xgf'] / (team['xgf'] + team['xga']) * 100) if (team['xgf'] + team['xga']) > 0 else 50
            
            # PDO calculation
            team_sh = team['gf'] / max(team['shots_for'], 1) if team['shots_for'] > 0 else 0
            opp_sh = team['ga'] / max(team['shots_against'] or team['ga'] * 10, 1)
            team['pdo'] = (team_sh + (1 - opp_sh)) * 100
            
    except Exception as e:
        print(f"Error loading play-by-play: {e}")
    
    return teams

def build_player_stats():
    """Build player statistics with xG"""
    print("Building player stats...")
    
    url = "https://lscluster.hockeytech.com/feed/index.php?feed=statviewfeed&view=players&season=8&team=all&position=skaters&statsType=standard&key=446521baf8c38984&client_code=pwhl"
    
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    
    with urllib.request.urlopen(req, timeout=30) as response:
        content = response.read().decode('utf-8')
        
        # Extract JSON from wrapper
        start = content.find('[{')
        end = content.rfind('}])')
        json_str = content[start:end+2]
        
        data = json.loads(json_str)
        sections = data[0]['sections']
        players_raw = sections[0]['data']
        
        players = []
        for i, p in enumerate(players_raw[:50]):  # Top 50
            row = p['row']
            
            # Calculate basic xG from shooting % and shots
            goals = int(row.get('goals', 0))
            shots = int(row.get('shots', 0))
            shp = float(row.get('shooting_percentage', 0))
            
            # Estimated xG based on league average (roughly 10%)
            xg = shots * 0.105
            
            player = {
                'rank': i + 1,
                'id': row.get('player_id'),
                'name': row.get('name'),
                'team': row.get('team_code'),
                'pos': row.get('position'),
                'gp': int(row.get('games_played', 0)),
                'g': goals,
                'a': int(row.get('assists', 0)),
                'pts': int(row.get('points', 0)),
                'xg': round(xg, 1),
                'gmxg': round(goals - xg, 1),
                'shp': round(shp, 1),
                'plusminus': int(row.get('plus_minus', 0)),
                'shots': shots,
                'ice_time': row.get('ice_time_minutes_seconds', '0:00')
            }
            players.append(player)
        
        return players

def build_goalie_stats():
    """Build goalie statistics with GSAx"""
    print("Building goalie stats...")
    
    url = "https://lscluster.hockeytech.com/feed/index.php?feed=statviewfeed&view=players&season=8&team=all&position=goalies&statsType=standard&key=446521baf8c38984&client_code=pwhl"
    
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    
    with urllib.request.urlopen(req, timeout=30) as response:
        content = response.read().decode('utf-8')
        
        start = content.find('[{')
        end = content.rfind('}])')
        json_str = content[start:end+2]
        
        data = json.loads(json_str)
        sections = data[0]['sections']
        goalies_raw = sections[0]['data']
        
        goalies = []
        for i, g in enumerate(goalies_raw):
            row = g['row']
            
            gp = int(row.get('games_played', 0))
            wins = int(row.get('wins', 0))
            losses = int(row.get('losses', 0))
            gaa = float(row.get('goals_against_average', 0))
            svp = float(row.get('save_percentage', 0))
            
            # Estimate shots against from GAA and ice time
            # Simplified calculation
            est_sa = int(gp * 25)  # Rough estimate
            est_xga = est_sa * 0.105  # League average xG per shot
            gsax = est_xga - (gp * gaa * (60/65))  # Rough GSAx
            
            goalie = {
                'rank': i + 1,
                'id': row.get('player_id'),
                'name': row.get('name'),
                'team': row.get('team_code'),
                'gp': gp,
                'w': wins,
                'l': losses,
                'gaa': gaa,
                'svp': svp,
                'sa': est_sa,
                'xga': round(est_xga, 1),
                'gsax': round(gsax, 1)
            }
            goalies.append(goalie)
        
        # Sort by GSAx
        goalies.sort(key=lambda x: x['gsax'], reverse=True)
        for i, g in enumerate(goalies):
            g['rank'] = i + 1
        
        return goalies

def main():
    print("PWHL Analytics Data Pipeline")
    print("=" * 40)
    
    # Build all datasets
    teams = build_team_stats()
    players = build_player_stats()
    goalies = build_goalie_stats()
    
    # Compile into final data structure
    analytics_data = {
        'teams': teams,
        'players': players,
        'goalies': goalies,
        'generated_at': '2026-01-31',
        'season': '2024-25'
    }
    
    # Save to JSON
    output_path = 'pwhl-analytics/data.json'
    with open(output_path, 'w') as f:
        json.dump(analytics_data, f, indent=2)
    
    print(f"\n✅ Data saved to {output_path}")
    print(f"   Teams: {len(teams)}")
    print(f"   Players: {len(players)}")
    print(f"   Goalies: {len(goalies)}")

if __name__ == '__main__':
    main()