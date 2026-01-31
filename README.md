# PWHL Analytics - MoneyPuck Clone

A comprehensive hockey analytics platform for the Professional Women's Hockey League (PWHL).

## Features

- **Live Standings** with playoff probabilities
- **Player Analytics** with xG, GSAx, and advanced metrics
- **Team Analytics** with xGF%, PDO, and shot maps
- **Goalie Stats** with Goals Saved Above Expected (GSAx)
- **Shot Visualizations** with heat maps

## Data Sources

- HockeyTech/LeagueStat API for live stats
- GitHub: IsabelleLefebvre97/PWHL-Data-Reference for historical data
- Custom xG model built from 886 goals + 3,266 shot attempts

## xG Model

Expected Goals calculated using:
- Shot location (x, y coordinates)
- Shot type (Wrist, Slap, Backhand, Tip, Wrap)
- Quality rating (1-10)
- Game situation (PP, SH, EN)

## Tech Stack

- HTML/CSS/JavaScript (vanilla)
- Chart.js for visualizations
- No build step required

## Development

Open `index.html` in a browser or serve with any static server.