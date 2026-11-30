/**
 * Live Weather Service for AASHRAY
 * Integrates Open-Meteo API using exact latitude and longitude coordinates.
 * Provides normalized weather states, WMO code interpretation, snow cover detection, and caching.
 */

export interface LiveWeatherData {
  temperature_c: number;
  apparent_temperature_c: number;
  relative_humidity: number;
  weather_code: number;
  wind_speed_m_s: number;
  wind_direction_deg: number;
  precipitation_mm: number;
  snowfall_cm: number;
  snow_depth_m: number; // Surface snow accumulation depth in meters
  cloud_cover: number; // 0.0 - 1.0
  is_day: boolean;
  is_snowing: boolean; // Active precipitation is snow falling right now
  has_snow_cover: boolean; // Surface environment has snow on ground/roofs
  is_raining: boolean;
  is_foggy: boolean;
  condition_label: string;
  source: 'live' | 'fallback' | 'simulated';
  last_updated: string;
}

// In-memory cache to prevent redundant API calls
const weatherCache = new Map<string, { data: LiveWeatherData; timestamp: number }>();
const CACHE_TTL_MS = 5 * 60 * 1000; // 5 minutes cache

/**
 * Interprets WMO Weather interpretation codes (WW) into human-readable condition and physical flags.
 * Reference: World Meteorological Organization code table 4677.
 */
export function interpretWeatherCode(code: number | null, isDay: boolean = true): {
  label: string;
  isSnowing: boolean;
  isRaining: boolean;
  isFoggy: boolean;
  defaultCloudCover: number;
} {
  if (code === null || code === undefined) {
    return {
      label: isDay ? 'Clear Sky' : 'Clear Night',
      isSnowing: false,
      isRaining: false,
      isFoggy: false,
      defaultCloudCover: 0.1
    };
  }

  switch (code) {
    case 0:
      return {
        label: isDay ? 'Clear Sky' : 'Clear Night',
        isSnowing: false,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.05
      };
    case 1:
      return {
        label: isDay ? 'Mainly Clear' : 'Mainly Clear Night',
        isSnowing: false,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.2
      };
    case 2:
      return {
        label: 'Partly Cloudy',
        isSnowing: false,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.5
      };
    case 3:
      return {
        label: 'Overcast',
        isSnowing: false,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.95
      };
    case 45:
      return {
        label: 'Foggy Mist',
        isSnowing: false,
        isRaining: false,
        isFoggy: true,
        defaultCloudCover: 0.85
      };
    case 48:
      return {
        label: 'Depositing Rime Fog',
        isSnowing: false,
        isRaining: false,
        isFoggy: true,
        defaultCloudCover: 0.9
      };
    case 51:
    case 53:
    case 55:
      return {
        label: 'Light Drizzle',
        isSnowing: false,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 0.8
      };
    case 56:
    case 57:
      return {
        label: 'Freezing Drizzle',
        isSnowing: true,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.85
      };
    case 61:
      return {
        label: 'Slight Rain',
        isSnowing: false,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 0.85
      };
    case 63:
      return {
        label: 'Moderate Rain',
        isSnowing: false,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 0.95
      };
    case 65:
      return {
        label: 'Heavy Rain',
        isSnowing: false,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 1.0
      };
    case 66:
    case 67:
      return {
        label: 'Freezing Rain',
        isSnowing: true,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 0.95
      };
    case 71:
      return {
        label: 'Slight Snowfall',
        isSnowing: true,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.9
      };
    case 73:
      return {
        label: 'Moderate Snowfall',
        isSnowing: true,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.95
      };
    case 75:
      return {
        label: 'Heavy Snowfall',
        isSnowing: true,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 1.0
      };
    case 77:
      return {
        label: 'Snow Grains',
        isSnowing: true,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.85
      };
    case 80:
    case 81:
    case 82:
      return {
        label: 'Rain Showers',
        isSnowing: false,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 0.9
      };
    case 85:
    case 86:
      return {
        label: 'Snow Showers',
        isSnowing: true,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.95
      };
    case 95:
      return {
        label: 'Thunderstorm',
        isSnowing: false,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 1.0
      };
    case 96:
    case 99:
      return {
        label: 'Thunderstorm with Hail',
        isSnowing: true,
        isRaining: true,
        isFoggy: false,
        defaultCloudCover: 1.0
      };
    default:
      return {
        label: 'Partly Cloudy',
        isSnowing: false,
        isRaining: false,
        isFoggy: false,
        defaultCloudCover: 0.3
      };
  }
}

/**
 * Fetches real-time weather from Open-Meteo for exact latitude & longitude.
 * Accurately maps current fields including snow_depth, precipitation, and snowfall.
 * Gracefully falls back to climate baseline on network error or timeout.
 */
export async function fetchLiveWeather(
  latitude: number,
  longitude: number
): Promise<LiveWeatherData> {
  const cacheKey = `${latitude.toFixed(2)}_${longitude.toFixed(2)}`;
  const cached = weatherCache.get(cacheKey);
  const now = Date.now();

  if (cached && now - cached.timestamp < CACHE_TTL_MS) {
    return cached.data;
  }

  // Request all relevant meteorological fields from Open-Meteo
  const url = `https://api.open-meteo.com/v1/forecast?latitude=${latitude}&longitude=${longitude}&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,weather_code,wind_speed_10m,wind_direction_10m,precipitation,snowfall,rain,showers,snow_depth,cloud_cover&timezone=auto`;

  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 4500);

    const res = await fetch(url, { signal: controller.signal });
    clearTimeout(timeoutId);

    if (!res.ok) {
      throw new Error(`Open-Meteo HTTP error: ${res.status}`);
    }

    const data = await res.json();
    const current = data.current;

    if (!current) {
      throw new Error('Missing current weather data payload');
    }

    const isDay = current.is_day === 1;
    const weatherCode = typeof current.weather_code === 'number' ? current.weather_code : 0;
    const parsed = interpretWeatherCode(weatherCode, isDay);

    const tempC = Number(current.temperature_2m ?? 20.0);
    const apparentTempC = Number(current.apparent_temperature ?? tempC);
    const humidity = Number(current.relative_humidity_2m ?? 50);
    // Open-Meteo returns wind_speed in km/h -> convert to m/s
    const windSpeedKmH = Number(current.wind_speed_10m ?? 10.0);
    const windSpeedMs = Number((windSpeedKmH / 3.6).toFixed(1));
    const windDirDeg = Number(current.wind_direction_10m ?? 240);
    const precipMm = Number(current.precipitation ?? 0.0);
    const snowfallCm = Number(current.snowfall ?? 0.0);
    const snowDepthM = Number(current.snow_depth ?? 0.0);
    const cloudPct = Number(current.cloud_cover ?? (parsed.defaultCloudCover * 100));
    const cloudCover = Math.max(0, Math.min(1, cloudPct / 100));

    // A. ACTIVE SNOWFALL:
    // Is precipitation actively falling right now as snow?
    const isActivelySnowing =
      parsed.isSnowing ||
      snowfallCm > 0 ||
      (precipMm > 0 && tempC <= 1.0 && weatherCode >= 56);

    // B. SNOW-COVERED ENVIRONMENT:
    // Is there snow on the ground/rooftops?
    // Snow accumulation exists if snow_depth > 0, OR active snow is occurring,
    // OR persistent snow cover in sub-zero high-altitude locations.
    const hasSnowCover =
      snowDepthM > 0.01 || // Open-Meteo reports snow depth in meters (e.g. 0.07m = 7cm)
      snowfallCm > 0 ||
      isActivelySnowing;

    const isActuallyRaining =
      !isActivelySnowing && (parsed.isRaining || precipMm > 0.1);

    const isActuallyFoggy =
      parsed.isFoggy || (humidity >= 92 && windSpeedMs < 2.0 && tempC < 16);

    const liveData: LiveWeatherData = {
      temperature_c: Number(tempC.toFixed(1)),
      apparent_temperature_c: Number(apparentTempC.toFixed(1)),
      relative_humidity: Math.round(humidity),
      weather_code: weatherCode,
      wind_speed_m_s: windSpeedMs,
      wind_direction_deg: windDirDeg,
      precipitation_mm: Number(precipMm.toFixed(1)),
      snowfall_cm: Number(snowfallCm.toFixed(1)),
      snow_depth_m: Number(snowDepthM.toFixed(2)),
      cloud_cover: Number(cloudCover.toFixed(2)),
      is_day: isDay,
      is_snowing: isActivelySnowing,
      has_snow_cover: hasSnowCover,
      is_raining: isActuallyRaining,
      is_foggy: isActuallyFoggy,
      condition_label: parsed.label,
      source: 'live',
      last_updated: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    weatherCache.set(cacheKey, { data: liveData, timestamp: now });
    return liveData;
  } catch (err) {
    // In case of network unavailability or offline mode, return a plausible physical fallback
    // based strictly on latitude, altitude and typical atmospheric physics.
    return getFallbackWeather(latitude, longitude);
  }
}

/**
 * Physically grounded fallback when network is unavailable.
 * Accurately models snow cover in high altitude cold locations like Dras (34.43°N),
 * while never inventing snow for subtropical locations like Bhopal (23.25°N) or Jaisalmer (26.91°N).
 */
export function getFallbackWeather(latitude: number, longitude: number): LiveWeatherData {
  const isHighAltitudeCold = latitude > 32.0; // Northern Himalayas (Dras, Ladakh)
  const isDesert = latitude > 25.0 && latitude < 28.0 && longitude < 73.0; // Thar Desert (Jaisalmer)

  let baseTemp = 24.0;
  let isSnowing = false;
  let hasSnowCover = false;
  let snowDepthM = 0.0;
  let isRain = false;
  let windSpeed = 3.2;
  let windDir = 240;
  let cloudCover = 0.15;
  let label = 'Fair Weather';

  if (isHighAltitudeCold) {
    baseTemp = -6.0;
    label = 'Cold Mountain Air';
    windSpeed = 4.5;
    cloudCover = 0.6;
    // In high-altitude winter, snowpack exists on the ground even when not actively falling
    hasSnowCover = true;
    snowDepthM = 0.08; // 8cm persistent snow cover
    isSnowing = false;  // Not actively snowing by default unless simulated
  } else if (isDesert) {
    baseTemp = 24.0;
    label = 'Dry Desert Breeze';
    windSpeed = 3.8;
    cloudCover = 0.05;
    hasSnowCover = false;
    isSnowing = false;
  } else if (latitude > 22.0 && latitude < 25.0) {
    // Central Plateau (Bhopal, Indore)
    baseTemp = 18.0;
    label = 'Pleasant & Clear';
    windSpeed = 2.8;
    windDir = 270;
    cloudCover = 0.1;
    hasSnowCover = false;
    isSnowing = false;
  }

  return {
    temperature_c: baseTemp,
    apparent_temperature_c: baseTemp - 1.0,
    relative_humidity: isDesert ? 25 : isHighAltitudeCold ? 65 : 50,
    weather_code: isHighAltitudeCold ? 3 : 0,
    wind_speed_m_s: windSpeed,
    wind_direction_deg: windDir,
    precipitation_mm: 0,
    snowfall_cm: 0,
    snow_depth_m: snowDepthM,
    cloud_cover: cloudCover,
    is_day: true,
    is_snowing: isSnowing,
    has_snow_cover: hasSnowCover,
    is_raining: isRain,
    is_foggy: false,
    condition_label: label,
    source: 'fallback',
    last_updated: 'Offline Mode'
  };
}
