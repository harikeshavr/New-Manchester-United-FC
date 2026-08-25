# FPL League Dashboard

A mobile-friendly Streamlit dashboard built from `fpl_master.xlsx`.

## Included
- Overall cumulative leaderboard at all times
- Gameweek selector
- Selected-GW top-three podium
- Selected-GW rank alongside overall rank
- Gameweek points and cumulative points
- Average / highest / lowest / median
- Manager/team search
- Individual manager profile
- Overall rank movement vs previous gameweek
- Season progression chart
- Internal normalized data model: `Player | Team | GW | Points`

## Weekly update
1. Open `fpl_master.xlsx`.
2. Fill the next GW column (for example `GW2`) for every manager.
3. Save the file with the same name.
4. Replace the copy in the hosted app repository and commit/push. Streamlit Community Cloud will redeploy automatically.

No dashboard formulas or code need to be changed when a new gameweek is added.

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy for a WhatsApp-friendly public link
The easiest route is Streamlit Community Cloud:
1. Put `app.py`, `requirements.txt`, and `fpl_master.xlsx` in a GitHub repository.
2. Connect that repository to Streamlit Community Cloud.
3. Deploy `app.py`.
4. Share the resulting public URL in WhatsApp.

## Data model
Although the Excel file stays in its current wide format (`GW1`, `GW2`, ...), the app automatically transforms populated scores into:

| Player | Team | GW | Points |
|---|---|---:|---:|
| Hari Keshav Ramachandran | Om Shaw-nti Om | 1 | 69 |
| Delvin David | Ctrl + Alt + De Ligt | 1 | 66 |

This makes cumulative scores, ranks, movement, and progression work automatically.
