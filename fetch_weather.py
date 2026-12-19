#!/usr/bin/env python3
"""Fetch Fushazdeh weather data server-side and write weather.js.

The Fushazdeh Telegram Mini App cannot fetch weather APIs directly from
inside Telegram's webview (proven on the owner's phone, 2026-12-18:
every fetch failed in ~1-2 ms while script-tag loads succeeded).
So this script runs on GitHub Actions every 15 minutes, fetches the
data from Open-Meteo, and publishes it as a small JavaScript file that
the app loads with a <script> tag through jsDelivr.

weather.js contract (the app depends on this exact shape):

    window.__FOOSHAZDEH_WEATHER__ = { ...payload... };
    if (window.fooshazdehWeatherData) fooshazdehWeatherData(window.__FOOSHAZDEH_WEATHER__);

Payload:
    fetched_at : ISO 8601 with +03:30 offset (Asia/Tehran)
    forecast   : Open-Meteo forecast response (best match)
    icon       : Open-Meteo forecast response (ICON seamless)
    air        : Open-Meteo air-quality response

Standard library only; no pip installs needed on the runner.
"""

import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

LAT = 37.3244
LON = 50.0528
TEHRAN = timezone(timedelta(hours=3, minutes=30))

CURRENT = (
    "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,"
    "precipitation,rain,showers,snowfall,weather_code,cloud_cover,"
    "pressure_msl,surface_pressure,wind_speed_10m,wind_direction_10m,"
    "wind_gusts_10m"
)
HOURLY = (
    "temperature_2m,relative_humidity_2m,dew_point_2m,apparent_temperature,"
    "precipitation_probability,precipitation,rain,showers,snowfall,"
    "weather_code,cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,"
    "pressure_msl,surface_pressure,wind_speed_10m,wind_direction_10m,"
    "wind_gusts_10m,soil_temperature_0cm,soil_moisture_0_to_1cm,"
    "et0_fao_evapotranspiration,vapour_pressure_deficit,visibility,is_day"
)
DAILY = (
    "weather_code,temperature_2m_max,temperature_2m_min,"
    "apparent_temperature_max,apparent_temperature_min,sunrise,sunset,"
    "uv_index_max,precipitation_sum,rain_sum,showers_sum,snowfall_sum,"
    "precipitation_probability_max,wind_speed_10m_max,wind_gusts_10m_max,"
    "wind_direction_10m_dominant,et0_fao_evapotranspiration"
)

FORECAST_URL = (
    "https://api.open-meteo.com/v1/forecast"
    f"?latitude={LAT}&longitude={LON}"
    f"&current={CURRENT}&hourly={HOURLY}&daily={DAILY}"
    "&timezone=Asia%2FTehran&forecast_days=8&past_days=1"
)
ICON_URL = FORECAST_URL + "&models=icon_seamless"
AIR_URL = (
    "https://air-quality-api.open-meteo.com/v1/air-quality"
    f"?latitude={LAT}&longitude={LON}"
    "&current=us_aqi,european_aqi,pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,"
    "sulphur_dioxide,ozone"
    "&hourly=us_aqi,european_aqi,pm2_5,pm10"
    "&timezone=Asia%2FTehran&forecast_days=3"
)


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "fooshazdeh-weather/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    forecast = fetch_json(FORECAST_URL)
    try:
        icon = fetch_json(ICON_URL)
    except Exception as exc:  # ICON is a bonus; best-match alone still works
        print(f"ICON fetch failed, continuing without it: {exc}", file=sys.stderr)
        icon = None
    try:
        air = fetch_json(AIR_URL)
    except Exception as exc:
        print(f"Air-quality fetch failed, continuing without it: {exc}", file=sys.stderr)
        air = None

    payload = {
        "fetched_at": datetime.now(TEHRAN).isoformat(timespec="seconds"),
        "forecast": forecast,
        "icon": icon,
        "air": air,
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    js = (
        "/* Fushazdeh weather data - refreshed by GitHub Actions every 15 minutes. */\n"
        f"window.__FOOSHAZDEH_WEATHER__={body};\n"
        "if(window.fooshazdehWeatherData)fooshazdehWeatherData(window.__FOOSHAZDEH_WEATHER__);\n"
    )
    with open("weather.js", "w", encoding="utf-8") as fh:
        fh.write(js)
    cur = forecast.get("current", {})
    print(
        f"weather.js written: fetched_at={payload['fetched_at']} "
        f"temp={cur.get('temperature_2m')} code={cur.get('weather_code')} "
        f"bytes={len(js.encode('utf-8'))}"
    )


if __name__ == "__main__":
    main()
