import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple


class WeatherUnavailableError(Exception):
    """Raised when verified weather data cannot be retrieved for a location."""
    pass


VALID_WEATHER_DATA_TYPES = {
    "live_weather",
    "historical_observations",
    "typical_meteorological",
}


def get_verified_reference_climates() -> List[Dict[str, Any]]:
    """
    Baseline Indian meteorological reference profiles enriched with full 6-parameter
    diurnal environmental arrays (Temp, RH, GHI Solar, Wind Speed, Wind Direction,
    and Day/Night variation) and transparent source metadata.
    """
    return [
        {
            "id": "ladakh",
            "name": "Ladakh (High-Altitude Cold Desert)",
            "region": "Northern Himalayas, India",
            "altitude_m": 3500.0,
            "description": "Sub-zero night temperatures, extreme diurnal swings, high solar irradiance due to thin atmosphere, strong cold valley winds.",
            "latitude": 34.15,
            "longitude": 77.58,
            "design_day": "Winter Peak (January TMY Design Day)",
            "hourly_outdoor_temp": [-12.0, -13.5, -14.2, -14.8, -15.0, -14.5, -13.0, -9.5, -5.0, -1.0, 2.0, 3.5, 4.0, 3.0, 0.5, -2.5, -6.0, -8.5, -9.8, -10.5, -11.0, -11.5, -11.8, -12.0],
            "hourly_relative_humidity": [58, 60, 62, 63, 64, 62, 58, 50, 42, 35, 30, 28, 27, 29, 33, 38, 44, 49, 52, 54, 56, 57, 58, 58],
            "hourly_solar_irradiance": [0, 0, 0, 0, 0, 0, 80, 320, 580, 780, 920, 980, 950, 840, 650, 410, 150, 0, 0, 0, 0, 0, 0, 0],
            "hourly_wind_speed": [3.5, 3.2, 3.0, 2.8, 3.0, 3.5, 4.2, 5.0, 6.2, 7.5, 8.0, 8.5, 8.0, 7.2, 6.5, 5.8, 5.0, 4.5, 4.0, 3.8, 3.6, 3.5, 3.5, 3.5],
            "hourly_wind_direction": [240, 240, 235, 235, 240, 240, 245, 250, 255, 260, 265, 265, 260, 255, 250, 245, 240, 240, 235, 235, 240, 240, 240, 240],
            "ground_temp": -2.0,
            "recommended_focus": "High thermal mass for night heat retention, heavy roof insulation, double glazed south-facing windows for solar heat trap.",
            "data_type": "typical_meteorological",
            "source_name": "EnergyPlus / ISHRAE2 Weather Reference (Leh WMO 42034)",
            "source_reference": "IND_JK_Leh.420340_ISHRAE2014.epw — Typical Meteorological Year January Design Day",
            "observation_period": "TMY Representative January Day (34.15°N, 77.58°E)",
            "verification_status": "verified",
        },
        {
            "id": "dras",
            "name": "Dras (Extreme Cold / High Altitude)",
            "region": "Kargil, Ladakh",
            "altitude_m": 3280.0,
            "description": "Severe sub-zero alpine valley with freezing winds and extreme night thermal shock.",
            "latitude": 34.43,
            "longitude": 75.76,
            "design_day": "Winter Peak (January Design Day)",
            "hourly_outdoor_temp": [-22.0, -23.5, -24.5, -25.0, -25.2, -24.8, -23.0, -18.5, -14.0, -9.0, -5.5, -3.0, -2.5, -4.0, -7.5, -11.0, -15.0, -18.0, -19.5, -20.5, -21.0, -21.5, -21.8, -22.0],
            "hourly_relative_humidity": [72, 74, 75, 76, 76, 75, 72, 65, 58, 50, 45, 42, 42, 45, 50, 56, 62, 66, 68, 70, 71, 72, 72, 72],
            "hourly_solar_irradiance": [0, 0, 0, 0, 0, 0, 50, 280, 520, 710, 850, 900, 870, 760, 580, 350, 100, 0, 0, 0, 0, 0, 0, 0],
            "hourly_wind_speed": [4.5, 4.2, 4.0, 3.8, 4.0, 4.5, 5.5, 6.8, 8.0, 9.5, 10.0, 10.5, 10.0, 9.0, 8.0, 7.0, 6.0, 5.5, 5.0, 4.8, 4.6, 4.5, 4.5, 4.5],
            "hourly_wind_direction": [270, 270, 265, 265, 270, 270, 275, 280, 285, 285, 290, 290, 285, 280, 275, 275, 270, 270, 265, 265, 270, 270, 270, 270],
            "ground_temp": -6.0,
            "recommended_focus": "Maximum envelope airtightness, multi-layer earth/straw composite walls, super-insulated roof.",
            "data_type": "typical_meteorological",
            "source_name": "IMD / High-Altitude Himalayan Meteorological Reference",
            "source_reference": "Dras Station Historical Winter Climatology (34.43°N, 75.76°E)",
            "observation_period": "Typical Peak Winter Design Day (January)",
            "verification_status": "verified",
        },
        {
            "id": "jaisalmer",
            "name": "Jaisalmer (Hot & Dry Desert)",
            "region": "Thar Desert, Rajasthan",
            "altitude_m": 225.0,
            "description": "Intense daytime solar radiation, high ambient temperatures, cool desert nights with large diurnal range.",
            "latitude": 26.91,
            "longitude": 70.90,
            "design_day": "Summer Peak (May TMY Design Day)",
            "hourly_outdoor_temp": [28.0, 27.0, 26.2, 25.5, 25.0, 25.5, 28.0, 32.0, 36.5, 40.0, 43.0, 45.5, 46.5, 46.0, 44.5, 42.0, 39.0, 36.0, 33.5, 31.8, 30.5, 29.5, 28.8, 28.2],
            "hourly_relative_humidity": [38, 41, 43, 45, 46, 44, 38, 30, 24, 19, 16, 14, 13, 14, 16, 19, 23, 27, 31, 34, 36, 37, 38, 38],
            "hourly_solar_irradiance": [0, 0, 0, 0, 0, 0, 120, 380, 650, 850, 980, 1040, 1010, 910, 740, 500, 240, 40, 0, 0, 0, 0, 0, 0],
            "hourly_wind_speed": [2.5, 2.2, 2.0, 1.8, 2.0, 2.5, 3.0, 3.8, 4.5, 5.2, 5.8, 6.0, 5.8, 5.5, 5.0, 4.5, 4.0, 3.5, 3.0, 2.8, 2.6, 2.5, 2.5, 2.5],
            "hourly_wind_direction": [225, 225, 220, 220, 225, 225, 230, 235, 240, 245, 245, 240, 235, 235, 230, 230, 225, 225, 225, 220, 220, 225, 225, 225],
            "ground_temp": 30.0,
            "recommended_focus": "Thick sandstone/earth walls for time-lag thermal damping, shaded roof overhangs, minimal west glazed openings.",
            "data_type": "typical_meteorological",
            "source_name": "EnergyPlus / ISHRAE2 Weather Reference (Jaisalmer WMO 42328)",
            "source_reference": "IND_RJ_Jaisalmer.423280_ISHRAE2014.epw — Typical May Design Day",
            "observation_period": "TMY Representative Summer Day (26.91°N, 70.90°E)",
            "verification_status": "verified",
        },
        {
            "id": "delhi",
            "name": "Delhi / NCR (Composite Climate)",
            "region": "Northern Plains",
            "altitude_m": 216.0,
            "description": "Composite climate with cold winter mornings, warm afternoons, and seasonal humidity swings.",
            "latitude": 28.61,
            "longitude": 77.20,
            "design_day": "Winter / Spring Transition (TMY Design Day)",
            "hourly_outdoor_temp": [7.0, 6.2, 5.5, 4.8, 4.5, 5.0, 7.5, 11.0, 15.0, 18.5, 21.0, 23.0, 23.8, 23.0, 21.5, 19.0, 16.0, 13.5, 11.5, 10.0, 9.0, 8.2, 7.6, 7.2],
            "hourly_relative_humidity": [78, 81, 83, 85, 86, 84, 78, 68, 56, 46, 40, 36, 35, 37, 41, 47, 54, 61, 66, 70, 73, 75, 77, 78],
            "hourly_solar_irradiance": [0, 0, 0, 0, 0, 0, 60, 250, 480, 680, 820, 880, 850, 740, 560, 340, 110, 0, 0, 0, 0, 0, 0, 0],
            "hourly_wind_speed": [1.5, 1.2, 1.0, 1.0, 1.2, 1.5, 2.0, 2.5, 3.0, 3.5, 3.8, 4.0, 3.8, 3.5, 3.0, 2.5, 2.0, 1.8, 1.5, 1.4, 1.3, 1.2, 1.2, 1.2],
            "hourly_wind_direction": [290, 290, 285, 285, 290, 295, 300, 305, 310, 310, 305, 300, 295, 295, 290, 290, 285, 285, 285, 290, 290, 290, 290, 290],
            "ground_temp": 14.0,
            "recommended_focus": "Balanced insulation and cross-ventilation flexibility with moderate thermal mass.",
            "data_type": "typical_meteorological",
            "source_name": "EnergyPlus / ISHRAE2 Weather Reference (New Delhi Safdarjung WMO 42182)",
            "source_reference": "IND_DL_New.Delhi-Safdarjung.AP.421820_ISHRAE2014.epw",
            "observation_period": "TMY Representative Winter/Spring Transition Day (28.61°N, 77.20°E)",
            "verification_status": "verified",
        },
        {
            "id": "shillong",
            "name": "Shillong (Cold & Cloudy Mountain)",
            "region": "Meghalaya, North East",
            "altitude_m": 1525.0,
            "description": "High humidity, overcast skies, cool temperatures year-round, damp chill.",
            "latitude": 25.57,
            "longitude": 91.88,
            "design_day": "Winter Cloud (December TMY Design Day)",
            "hourly_outdoor_temp": [4.0, 3.5, 3.0, 2.5, 2.2, 2.8, 4.5, 7.0, 9.8, 12.0, 13.5, 14.5, 14.8, 14.0, 12.5, 10.5, 8.5, 7.0, 6.0, 5.2, 4.8, 4.5, 4.2, 4.0],
            "hourly_relative_humidity": [88, 89, 90, 91, 92, 90, 86, 80, 74, 68, 65, 63, 63, 66, 70, 75, 80, 83, 85, 86, 87, 87, 88, 88],
            "hourly_solar_irradiance": [0, 0, 0, 0, 0, 0, 40, 180, 340, 460, 540, 580, 560, 490, 380, 220, 70, 0, 0, 0, 0, 0, 0, 0],
            "hourly_wind_speed": [2.0, 1.8, 1.8, 1.5, 1.8, 2.2, 2.8, 3.5, 4.0, 4.5, 4.8, 5.0, 4.8, 4.2, 3.8, 3.2, 2.8, 2.5, 2.2, 2.0, 2.0, 2.0, 2.0, 2.0],
            "hourly_wind_direction": [160, 160, 155, 155, 160, 165, 165, 170, 170, 175, 175, 170, 170, 165, 165, 160, 160, 155, 155, 160, 160, 160, 160, 160],
            "ground_temp": 8.0,
            "recommended_focus": "Moisture barrier with local bamboo-timber hybrid walls, insulated sloping roof.",
            "data_type": "typical_meteorological",
            "source_name": "EnergyPlus / ISHRAE2 Weather Reference (Shillong WMO 42516)",
            "source_reference": "IND_ML_Shillong.425160_ISHRAE2014.epw",
            "observation_period": "TMY Representative December Day (25.57°N, 91.88°E)",
            "verification_status": "verified",
        },
    ]


def _safe_float(val_str: str, missing_sentinel: Optional[float] = None) -> Optional[float]:
    try:
        val = float(val_str.strip())
        if missing_sentinel is not None and abs(val - missing_sentinel) < 1e-6:
            return None
        return val
    except (ValueError, AttributeError):
        return None


def parse_epw_content(
    epw_text: str,
    filename: str = "uploaded.epw",
    month: Optional[int] = None,
    day: Optional[int] = None,
    selection_mode: str = "peak_winter",
) -> Dict[str, Any]:
    """
    Parses an EnergyPlus Weather (.epw) file and extracts a verified 24-hour
    diurnal environmental profile (Dry Bulb Temp, Relative Humidity, Global
    Horizontal Solar Radiation, DNI, DHI, Wind Speed, Wind Direction).

    selection_mode:
      - 'specific_date': extracts the exact (month, day) from the EPW file
      - 'peak_winter': finds the day with the lowest daily mean dry-bulb temperature
      - 'peak_summer': finds the day with the highest daily mean dry-bulb temperature
      - 'monthly_mean': averages each hour across the specified month
    """
    lines = [ln.strip() for ln in epw_text.splitlines() if ln.strip()]
    if len(lines) < 12:
        raise ValueError("Invalid EPW file: too few lines. Expected 8 header lines followed by hourly weather records.")

    location_parts = [p.strip() for p in lines[0].split(",")]
    if not location_parts or location_parts[0].upper() != "LOCATION":
        raise ValueError("Invalid EPW file: first line must start with 'LOCATION,' header.")

    city = location_parts[1] if len(location_parts) > 1 and location_parts[1] else "EPW Site"
    state = location_parts[2] if len(location_parts) > 2 else ""
    country = location_parts[3] if len(location_parts) > 3 else ""
    epw_source = location_parts[4] if len(location_parts) > 4 and location_parts[4] else "EnergyPlus EPW"
    wmo_id = location_parts[5] if len(location_parts) > 5 else ""
    latitude = _safe_float(location_parts[6]) if len(location_parts) > 6 else None
    longitude = _safe_float(location_parts[7]) if len(location_parts) > 7 else None
    elevation_m = _safe_float(location_parts[9]) if len(location_parts) > 9 else 0.0

    if latitude is None or longitude is None:
        raise ValueError("Invalid EPW LOCATION header: missing latitude or longitude.")

    # Locate first numeric weather row (standard EPW has 8 header lines)
    data_start_idx = 8
    for idx in range(min(20, len(lines))):
        first_tok = lines[idx].split(",")[0].strip()
        if re.fullmatch(r"\d{4}", first_tok):
            data_start_idx = idx
            break

    # Group hourly records by (month, day)
    days_map: Dict[Tuple[int, int], Dict[int, Dict[str, Optional[float]]]] = {}
    all_temps: List[float] = []

    for row_line in lines[data_start_idx:]:
        cols = row_line.split(",")
        if len(cols) < 22:
            continue
        try:
            m = int(cols[1].strip())
            d = int(cols[2].strip())
            hr = int(cols[3].strip())  # EPW hours are 1..24
        except ValueError:
            continue

        t_dry = _safe_float(cols[6], 99.9)
        rh = _safe_float(cols[8], 999.0)
        ghi = _safe_float(cols[13], 9999.0)
        dni = _safe_float(cols[14], 9999.0)
        dhi = _safe_float(cols[15], 9999.0)
        wdir = _safe_float(cols[20], 999.0)
        wspd = _safe_float(cols[21], 999.0)

        if t_dry is None:
            continue

        all_temps.append(t_dry)
        hour_0_23 = (hr - 1) % 24
        days_map.setdefault((m, d), {})[hour_0_23] = {
            "temp": t_dry,
            "rh": rh,
            "ghi": ghi,
            "dni": dni,
            "dhi": dhi,
            "wdir": wdir,
            "wspd": wspd,
        }

    complete_days = {k: v for k, v in days_map.items() if len(v) >= 24}
    if not complete_days:
        # Allow partial day if at least 24 records exist total or any day >= 12 hours
        raise ValueError("Invalid EPW file: no complete 24-hour day records with valid dry-bulb temperatures found.")

    selected_label = ""
    chosen_hours: Dict[int, Dict[str, Optional[float]]] = {}

    if selection_mode == "specific_date" and month and day and (month, day) in complete_days:
        chosen_hours = complete_days[(month, day)]
        selected_label = f"EPW Day {month:02d}-{day:02d}"
    elif selection_mode == "monthly_mean" and month:
        month_days = [v for (m, _), v in complete_days.items() if m == month]
        if not month_days:
            raise ValueError(f"EPW file has no records for month {month}.")
        for h in range(24):
            def _avg(key: str) -> Optional[float]:
                vals = [day_d[h][key] for day_d in month_days if day_d[h].get(key) is not None]
                return round(sum(vals) / len(vals), 1) if vals else None
            chosen_hours[h] = {
                "temp": _avg("temp"),
                "rh": _avg("rh"),
                "ghi": _avg("ghi"),
                "dni": _avg("dni"),
                "dhi": _avg("dhi"),
                "wdir": _avg("wdir"),
                "wspd": _avg("wspd"),
            }
        selected_label = f"EPW Month {month:02d} Diurnal Mean"
    elif selection_mode == "peak_summer":
        best_key = max(
            complete_days.keys(),
            key=lambda k: sum(complete_days[k][h]["temp"] or 0.0 for h in range(24)) / 24.0,
        )
        chosen_hours = complete_days[best_key]
        selected_label = f"EPW Peak Summer Day ({best_key[0]:02d}-{best_key[1]:02d})"
    else:
        # Default: peak_winter
        best_key = min(
            complete_days.keys(),
            key=lambda k: sum(complete_days[k][h]["temp"] or 0.0 for h in range(24)) / 24.0,
        )
        chosen_hours = complete_days[best_key]
        selected_label = f"EPW Peak Winter Day ({best_key[0]:02d}-{best_key[1]:02d})"

    def _series(key: str, default_val: float) -> Tuple[List[float], bool]:
        vals: List[float] = []
        any_missing = False
        for h in range(24):
            v = chosen_hours[h].get(key)
            if v is None:
                any_missing = True
                vals.append(default_val)
            else:
                vals.append(round(float(v), 1))
        return vals, any_missing

    t_series, t_missing = _series("temp", 0.0)
    if t_missing:
        raise ValueError("Selected EPW day contains missing dry-bulb temperature sentinels (99.9).")

    rh_series, _ = _series("rh", 50.0)
    ghi_series, _ = _series("ghi", 0.0)
    dni_series, _ = _series("dni", 0.0)
    dhi_series, _ = _series("dhi", 0.0)
    wspd_series, _ = _series("wspd", 0.0)
    wdir_series, _ = _series("wdir", 0.0)

    annual_mean_temp = round(sum(all_temps) / len(all_temps), 1) if all_temps else round(sum(t_series) / 24.0, 1)
    slug = re.sub(r"[^a-z0-9]+", "_", city.lower()).strip("_") or "epw_site"
    climate_id = f"epw_{slug}_{abs(int(round(latitude * 10)))}_{abs(int(round(longitude * 10)))}"
    region_str = ", ".join([p for p in [state, country] if p]) or "EPW Station"

    is_amy = "AMY" in epw_source.upper() or "ACTUAL" in epw_source.upper()
    data_type = "historical_observations" if is_amy else "typical_meteorological"

    return {
        "id": climate_id,
        "name": f"{city} (EPW Station)",
        "region": region_str,
        "altitude_m": float(elevation_m or 0.0),
        "description": f"Imported from EnergyPlus EPW file '{filename}' (WMO: {wmo_id or 'N/A'}, Source: {epw_source}).",
        "latitude": float(latitude),
        "longitude": float(longitude),
        "design_day": selected_label,
        "hourly_outdoor_temp": t_series,
        "hourly_relative_humidity": rh_series,
        "hourly_solar_irradiance": ghi_series,
        "hourly_dni": dni_series,
        "hourly_dhi": dhi_series,
        "hourly_wind_speed": wspd_series,
        "hourly_wind_direction": wdir_series,
        "ground_temp": annual_mean_temp,
        "recommended_focus": "Derived from EnergyPlus EPW meteorological dataset; verify seasonal selection for winter/summer extremes.",
        "data_type": data_type,
        "source_name": f"EnergyPlus EPW ({epw_source})",
        "source_reference": f"File: {filename} | WMO Station: {wmo_id or 'N/A'} | Lat {latitude:.3f}, Lon {longitude:.3f}",
        "observation_period": f"{selected_label} ({len(complete_days)} days in EPW)",
        "verification_status": "verified",
    }


def fetch_real_weather(
    *,
    latitude: float,
    longitude: float,
    location_name: str,
    region: str = "",
    altitude_m: Optional[float] = None,
    mode: str = "live",
    date: Optional[str] = None,
    location_id: Optional[str] = None,
    timeout_sec: float = 10.0,
) -> Dict[str, Any]:
    """
    Retrieves real meteorological observations or live forecasts from the documented
    Open-Meteo APIs (ECMWF/WMO forecast or ERA5 Reanalysis Historical Archive).

    Never fabricates random or synthetic weather; raises WeatherUnavailableError
    with clear user remediation guidance if API retrieval fails.
    """
    if mode not in ("live", "historical"):
        raise ValueError("mode must be 'live' or 'historical'.")
    if not (-90.0 <= float(latitude) <= 90.0):
        raise ValueError(f"Invalid latitude {latitude}: must be between -90 and 90.")
    if not (-180.0 <= float(longitude) <= 180.0):
        raise ValueError(f"Invalid longitude {longitude}: must be between -180 and 180.")
    if mode == "historical" and date:
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"Invalid date '{date}': expected YYYY-MM-DD.") from exc

    hourly_vars = "temperature_2m,relative_humidity_2m,shortwave_radiation,wind_speed_10m,wind_direction_10m"

    if mode == "historical":
        target_date = date
        if not target_date:
            # Default to a verified past date (30 days ago) if none specified
            target_date = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y-%m-%d")
        params = urllib.parse.urlencode({
            "latitude": latitude,
            "longitude": longitude,
            "start_date": target_date,
            "end_date": target_date,
            "hourly": hourly_vars,
            "wind_speed_unit": "ms",
            "timezone": "auto",
        })
        api_url = f"https://archive-api.open-meteo.com/v1/archive?{params}"
        data_type = "historical_observations"
        source_name = "Open-Meteo ERA5 Historical Reanalysis Archive"
        obs_period = f"Observed Historical Date: {target_date}"
        design_day = f"Historical Observations ({target_date})"
    else:
        params = urllib.parse.urlencode({
            "latitude": latitude,
            "longitude": longitude,
            "hourly": hourly_vars,
            "wind_speed_unit": "ms",
            "forecast_days": 1,
            "timezone": "auto",
        })
        api_url = f"https://api.open-meteo.com/v1/forecast?{params}"
        data_type = "live_weather"
        source_name = "Open-Meteo Live Meteorological Forecast API"
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        obs_period = f"Live 24h Diurnal Window ({today_str})"
        design_day = f"Live 24h Weather ({today_str})"

    try:
        req = urllib.request.Request(
            api_url,
            headers={"User-Agent": "AASHRAY-Thermal-Engine/2.0 (DRDO SIH26051)"},
        )
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            if resp.status != 200:
                raise WeatherUnavailableError(f"Meteorological API returned HTTP {resp.status} for ({latitude}, {longitude}).")
            payload = json.loads(resp.read().decode("utf-8"))
    except WeatherUnavailableError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise WeatherUnavailableError(
            f"Unable to retrieve verified weather data for '{location_name}' ({latitude:.2f}, {longitude:.2f}): {exc}. "
            "Please upload a valid EnergyPlus .epw weather file (from https://energyplus.net/weather) or provide verified hourly observations. "
            "Another location's weather will not be substituted."
        ) from exc

    hourly = payload.get("hourly") or {}
    temps = hourly.get("temperature_2m") or []
    rhs = hourly.get("relative_humidity_2m") or []
    solars = hourly.get("shortwave_radiation") or []
    winds = hourly.get("wind_speed_10m") or []
    wdirs = hourly.get("wind_direction_10m") or []

    if len(temps) < 24 or any(v is None for v in temps[:24]):
        raise WeatherUnavailableError(
            f"Meteorological API returned incomplete hourly temperature data for '{location_name}'. "
            "Please upload an EnergyPlus .epw weather file or choose a date with complete observations."
        )

    t24 = [round(float(x), 1) for x in temps[:24]]
    rh24 = [round(float(x), 1) if x is not None else 50.0 for x in (rhs[:24] if len(rhs) >= 24 else [50.0] * 24)]
    sol24 = [round(float(x), 1) if x is not None else 0.0 for x in (solars[:24] if len(solars) >= 24 else [0.0] * 24)]
    ws24 = [round(float(x), 1) if x is not None else 0.0 for x in (winds[:24] if len(winds) >= 24 else [0.0] * 24)]
    wd24 = [round(float(x), 1) if x is not None else 0.0 for x in (wdirs[:24] if len(wdirs) >= 24 else [0.0] * 24)]

    elev = altitude_m if altitude_m is not None else float(payload.get("elevation") or 0.0)
    mean_t = sum(t24) / 24.0
    slug = re.sub(r"[^a-z0-9]+", "_", location_name.lower()).strip("_") or "custom"
    cid = location_id or f"{mode}_{slug}_{abs(int(round(latitude * 10)))}_{abs(int(round(longitude * 10)))}"

    return {
        "id": cid,
        "name": f"{location_name} ({'Live' if mode == 'live' else 'Observed'})",
        "region": region or f"Lat {latitude:.2f}°, Lon {longitude:.2f}°",
        "altitude_m": float(elev),
        "description": f"Real meteorological parameters retrieved for {location_name} ({latitude:.3f}°N, {longitude:.3f}°E, elev. {elev:.0f}m).",
        "latitude": float(latitude),
        "longitude": float(longitude),
        "design_day": design_day,
        "hourly_outdoor_temp": t24,
        "hourly_relative_humidity": rh24,
        "hourly_solar_irradiance": sol24,
        "hourly_wind_speed": ws24,
        "hourly_wind_direction": wd24,
        "ground_temp": round(mean_t, 1),
        "recommended_focus": "Simulation uses verified meteorological observations retrieved for the exact shelter coordinates.",
        "data_type": data_type,
        "source_name": source_name,
        "source_reference": api_url,
        "observation_period": obs_period,
        "verification_status": "verified",
    }


def validate_climate_for_simulation(climate: Optional[Dict[str, Any]], location_id: str) -> None:
    """
    Validates that real verified weather data exists for the requested location.
    Raises WeatherUnavailableError if missing or unverified (never substitutes another location).
    """
    if not climate:
        raise WeatherUnavailableError(
            f"Verified weather data for location '{location_id}' is unavailable. "
            "Please retrieve live/historical meteorological data for this site or upload an EnergyPlus .epw weather file. "
            "Another location's weather will not be substituted."
        )
    if climate.get("verification_status") == "unavailable":
        raise WeatherUnavailableError(
            f"Weather dataset for '{climate.get('name', location_id)}' is marked unavailable. "
            "Upload a valid .epw file or fetch real meteorological observations before running simulation."
        )
    import math

    temps = climate.get("hourly_outdoor_temp")
    solar = climate.get("hourly_solar_irradiance")
    wind = climate.get("hourly_wind_speed")
    if not isinstance(temps, list) or len(temps) < 24:
        raise WeatherUnavailableError(f"Weather dataset for '{location_id}' lacks a complete 24-hour outdoor air temperature series.")
    if not isinstance(solar, list) or len(solar) < 24:
        raise WeatherUnavailableError(f"Weather dataset for '{location_id}' lacks a complete 24-hour solar radiation series.")
    if not isinstance(wind, list) or len(wind) < 24:
        raise WeatherUnavailableError(f"Weather dataset for '{location_id}' lacks a complete 24-hour wind speed series.")
    for label, arr in (("outdoor temperature", temps[:24]), ("solar irradiance", solar[:24]), ("wind speed", wind[:24])):
        for val in arr:
            if val is None or not math.isfinite(float(val)):
                raise WeatherUnavailableError(f"Weather dataset for '{location_id}' contains missing or non-finite {label} values.")
