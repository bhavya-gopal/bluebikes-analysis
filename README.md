# How E-bikes Changed Bluebikes (2023–2025)

An analysis of about 13 million Bluebikes trips in the Boston area, comparing ridership before and after e-bikes launched in December 2023. The analysis covers seasonality, weather, time of day, holidays, trip distance and speed, and station geography.

**Interactive story:** [View on Tableau Public](https://public.tableau.com/app/profile/bhavya.gopal1319/viz/HowE-bikesChangedBluebikes/HowE-bikeschangedBluebikes)

## Key findings

- **Ridership jumped after e-bikes arrived.** Every month of 2024 beat the same month of 2023, and 2025 held at 2024 levels. E-bikes now account for about a quarter of rides.
- **E-bike share rises in bad weather.** It goes from about 24% of rides on warm dry days to about 38% on freezing rainy days. It also peaks every winter.
- **Weekdays follow a commuter pattern.** Rides peak at 8 am and 5 pm. Summer holidays draw more riders than a typical day, and winter holidays are the quietest days of the year.
- **E-bikes go faster and farther.** Their median straight-line speed is about 2 mph higher in every season, and more of their trips run longer than 2 miles.
- **Geography:** the busiest stations, around MIT and Kendall, have the lowest e-bike share (about 15%). Dorchester and Roxbury have the highest (60%+), followed by Chelsea and Everett (about 50%).

## Repository contents

| File | What it is |
|---|---|
| `merge_bluebikes.py` | Merges the monthly trip CSVs into one cleaned file and maps the old (Jan–Mar 2023) column layout onto the current one |
| `bluebikes_analysis.ipynb` | Cleaning, feature engineering, weather and station joins, and the Tableau exports |
| `weather_hourly.csv`, `weather_daily.csv` | Hourly and daily weather from the Open-Meteo archive API (modelled data) |
| `weather_daily_noaa.csv` | Official daily weather from NOAA GHCN-Daily, Boston Logan Airport (USW00014739) |
| `bluebikes_daily_weather.csv` | One row per day: ride counts and stats joined with weather |
| `bluebikes_stations.csv` | One row per station: location, municipality, ride counts |
| `BlueBikesData/Bluebikes_Station_List_-_November_2026.csv` | Official station list, used for municipality and dock counts |

The raw trip files and the two large outputs (`bluebikes_2023_2025.csv`, about 3 GB, and `bluebikes_rides_tableau.csv`, about 5 GB) are too large for GitHub. They are left out of the repo and can be regenerated with the steps below.

## Reproducing

1. **Install dependencies.**
   ```bash
   pip install -r requirements.txt
   ```
2. **Download trip data.** Get the monthly files for 2023–2025 from the [Bluebikes system data page](https://bluebikes.com/system-data) and unzip them into `BlueBikesData/`.
3. **Merge.** This writes `bluebikes_2023_2025.csv`.
   ```bash
   python merge_bluebikes.py
   ```
4. **Run the notebook.** Run `bluebikes_analysis.ipynb` top to bottom. It writes the three Tableau files: `bluebikes_rides_tableau.csv`, `bluebikes_daily_weather.csv` and `bluebikes_stations.csv`.

## Data cleaning decisions

- **Duplicates:** 141 rides appear in both the May and June 2024 files. They are removed by `ride_id`.
- **Negative durations:** rides that end before they start are dropped. These come from the daylight-saving clock change.
- **Outliers:** rides under 1 minute or over 24 hours are removed. Bluebikes started filtering these itself in mid-2024, so applying one rule to every month keeps the trends comparable.
- **Bike types:** `docked_bike` (2023) is relabelled `classic_bike`. E-bikes launched on 2023-12-20, which is the cutoff for the "Before" and "After e-bikes" periods.
- **Stations:** old numeric station IDs are mapped to current IDs by name. Rides with no station are labelled `Off-station` if they have coordinates and `Unknown` if they don't.
- **Trip measures:** distance is the straight-line (haversine) distance from start to end. Speed excludes round trips and anything over 20 mph.
- **Weather:** Open-Meteo provides the hourly data. It was checked against NOAA: temperature correlation is 0.99, but Open-Meteo overstates snowfall, so NOAA is used for daily snow and precipitation.

## Caveats

- **Distance and speed** use the straight line between start and end, so they understate the route actually ridden.
- **Winter 2023** has only January and February, because December 2022 is outside the dataset.
- **Off-station locations** are rounded by Bluebikes to roughly a 1 km grid.
- **E-bike share at a station** partly reflects how many e-bikes are docked there, not only rider demand.

## Data sources

- Trip data: [Bluebikes System Data](https://bluebikes.com/system-data), under the Bluebikes data license
- Weather: [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) and [NOAA GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily)
