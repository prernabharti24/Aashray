import type { Climate } from '../../types';
import type { LiveWeatherData } from '../../services/weatherService';
import { SEARCHABLE_CITIES } from '../../utils/locationService';

export interface LocationGeoData {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  elevation_m: number;
  typicalSummerDay: number; // day of year (1-365)
  typicalWinterDay: number;
  typicalMonsoonDay: number;
  prevailingWindDirDeg: number;
}

export const LOCATION_GEO: Record<string, LocationGeoData> = {
  bhopal: {
    id: 'bhopal',
    name: 'Bhopal',
    latitude: 23.25,
    longitude: 77.41,
    elevation_m: 527,
    typicalSummerDay: 140, // May 20
    typicalWinterDay: 15,  // Jan 15
    typicalMonsoonDay: 215, // Early August
    prevailingWindDirDeg: 280 // WNW
  },
  ladakh: {
    id: 'ladakh',
    name: 'Ladakh',
    latitude: 34.15,
    longitude: 77.58,
    elevation_m: 3500,
    typicalSummerDay: 172, // June 21
    typicalWinterDay: 15,  // Jan 15
    typicalMonsoonDay: 200, // July
    prevailingWindDirDeg: 240 // WSW cold valley winds
  },
  dras: {
    id: 'dras',
    name: 'Dras',
    latitude: 34.43,
    longitude: 75.76,
    elevation_m: 3280,
    typicalSummerDay: 172,
    typicalWinterDay: 15,
    typicalMonsoonDay: 200,
    prevailingWindDirDeg: 270 // West gorge winds
  },
  jaisalmer: {
    id: 'jaisalmer',
    name: 'Jaisalmer',
    latitude: 26.91,
    longitude: 70.90,
    elevation_m: 225,
    typicalSummerDay: 140, // May 20
    typicalWinterDay: 15,
    typicalMonsoonDay: 220, // August
    prevailingWindDirDeg: 225 // SW desert winds
  },
  delhi: {
    id: 'delhi',
    name: 'Delhi / NCR',
    latitude: 28.61,
    longitude: 77.20,
    elevation_m: 216,
    typicalSummerDay: 150, // May 30
    typicalWinterDay: 15,
    typicalMonsoonDay: 210, // July end
    prevailingWindDirDeg: 290 // WNW hot loo / winter breeze
  },
  shillong: {
    id: 'shillong',
    name: 'Shillong',
    latitude: 25.57,
    longitude: 91.88,
    elevation_m: 1525,
    typicalSummerDay: 172,
    typicalWinterDay: 355,
    typicalMonsoonDay: 185, // July peak monsoon
    prevailingWindDirDeg: 160 // SSE wet monsoon clouds
  }
};

/**
 * Dynamically resolves geographical coordinates and environmental baseline for any climate.
 */
export function getGeoForClimate(climate: Climate): LocationGeoData {
  if (LOCATION_GEO[climate.id]) {
    return LOCATION_GEO[climate.id];
  }

  const foundCity = SEARCHABLE_CITIES.find(
    (c: { id: string; name: string }) =>
      c.id === climate.id || c.name.toLowerCase() === climate.name.toLowerCase().split(' (')[0]
  );
  if (foundCity) {
    return {
      id: foundCity.id,
      name: foundCity.name,
      latitude: foundCity.latitude,
      longitude: foundCity.longitude,
      elevation_m: foundCity.elevation_m,
      typicalSummerDay: foundCity.latitude > 30 ? 172 : 140,
      typicalWinterDay: 15,
      typicalMonsoonDay: 210,
      prevailingWindDirDeg: 260
    };
  }

  const lat = climate.latitude || 23.25;
  return {
    id: climate.id,
    name: climate.name.split(' (')[0] || 'Selected Location',
    latitude: lat,
    longitude: 77.0,
    elevation_m: climate.altitude_m || 300,
    typicalSummerDay: lat > 30 ? 172 : 140,
    typicalWinterDay: 15,
    typicalMonsoonDay: 210,
    prevailingWindDirDeg: 270
  };
}

export type EnvironmentalMode = 'summer' | 'rainy' | 'winter' | 'wind';

export type WeatherScenario = 
  | 'actual'
  | 'test_clear_winter'
  | 'test_active_snowfall'
  | 'test_heavy_snowfall'
  | 'test_snow_covered_ground'
  | 'test_cold_fog'
  | 'summer_solstice'
  | 'monsoon_downpour'
  | 'winter_blizzard'
  | 'desert_heatwave';

export interface EnvironmentalState {
  hour: number; // 0.0 - 24.0
  mode: EnvironmentalMode;
  scenario: WeatherScenario;
  // Computed instant metrics
  temperature_c: number;
  apparent_temp_c: number;
  solar_irradiance_w_m2: number;
  wind_speed_m_s: number;
  wind_direction_deg: number;
  rainfall_mm_h: number;

  // THREE INDEPENDENT SNOW CONDITIONS:
  // A. Active Snowfall: particles actively falling from sky right now
  is_active_snowfall: boolean;
  snowfall_rate: number; // 0.0 - 1.0 (Controls particle falling density & speed)

  // B. Snow-Covered Environment: snow accumulated on rooftops and terrain
  has_snow_cover: boolean;
  snow_depth_cm: number;

  // C. Dry Winter: cold conditions without snowfall or snow accumulation
  is_dry_winter: boolean;

  cloud_cover: number; // 0.0 - 1.0
  fog_density: number; // 0.0 - 1.0
  is_raining: boolean;
  condition_label: string;
  weather_source: 'live' | 'fallback' | 'simulated';
  sun_altitude_deg: number;
  sun_azimuth_deg: number;
  sun_position_3d: { x: number; y: number; z: number };
  is_daylight: boolean;
  // Controls & visibility toggles
  showSunRays: boolean;
  showShadows: boolean;
  showRain: boolean;
  showWind: boolean;
  showHeatMap: boolean;
  showSnowAccumulation: boolean;
  showHeatLossAreas: boolean;
  showCutawayView: boolean;
  showDrainage: boolean;
  showOpeningAirflow: boolean;
}

/**
 * Calculates solar position based on geographic latitude, day of year, and solar time.
 * Standard Cooper (1969) / Spencer solar declination & hour angle model.
 */
export function calculateSolarPosition(
  latitudeDeg: number,
  dayOfYear: number,
  hourOfDay: number,
  distance: number = 18
): {
  altitudeDeg: number;
  azimuthDeg: number;
  x: number;
  y: number;
  z: number;
  isDaylight: boolean;
} {
  const latRad = (latitudeDeg * Math.PI) / 180;
  
  const declinationRad = 23.45 * (Math.PI / 180) * Math.sin(((360 / 365) * (284 + dayOfYear) * Math.PI) / 180);
  
  const hourAngleDeg = 15 * (hourOfDay - 12);
  const hourAngleRad = (hourAngleDeg * Math.PI) / 180;
  
  const sinAlpha = Math.sin(latRad) * Math.sin(declinationRad) + 
                   Math.cos(latRad) * Math.cos(declinationRad) * Math.cos(hourAngleRad);
  const altitudeRad = Math.asin(Math.max(-1, Math.min(1, sinAlpha)));
  const altitudeDeg = (altitudeRad * 180) / Math.PI;
  
  const isDaylight = altitudeDeg > 0;
  
  let azimuthDeg = 180;
  if (isDaylight) {
    const cosGamma = (Math.sin(altitudeRad) * Math.sin(latRad) - Math.sin(declinationRad)) / 
                     (Math.cos(altitudeRad) * Math.cos(latRad));
    const clampedCos = Math.max(-1, Math.min(1, cosGamma));
    const rawAzimuth = (Math.acos(clampedCos) * 180) / Math.PI;
    
    if (hourAngleDeg < 0) {
      azimuthDeg = rawAzimuth;
    } else {
      azimuthDeg = 360 - rawAzimuth;
    }
  } else {
    azimuthDeg = (180 + hourAngleDeg + 360) % 360;
  }
  
  const clampedAltRad = Math.max(0.02, altitudeRad);
  const azRad = (azimuthDeg * Math.PI) / 180;
  
  const y = distance * Math.sin(clampedAltRad);
  const groundRadius = distance * Math.cos(clampedAltRad);
  const x = groundRadius * Math.sin(azRad);
  const z = -groundRadius * Math.cos(azRad);
  
  return {
    altitudeDeg,
    azimuthDeg,
    x,
    y: isDaylight ? y : -Math.abs(y),
    z,
    isDaylight
  };
}

function interpolateHourly(arr: number[] | undefined, fractionalHour: number): number {
  if (!arr || arr.length === 0) return 20;
  const normalizedHour = ((fractionalHour % 24) + 24) % 24;
  const h0 = Math.floor(normalizedHour);
  const h1 = (h0 + 1) % 24;
  const frac = normalizedHour - h0;
  const v0 = arr[h0] ?? arr[0] ?? 0;
  const v1 = arr[h1] ?? arr[0] ?? 0;
  return v0 + (v1 - v0) * frac;
}

/**
 * Computes environmental state for the 3D scene.
 * Completely separates Active Snowfall, Snow-Covered Environment, and Dry Winter.
 */
export function getEnvironmentalState(
  climate: Climate,
  mode: EnvironmentalMode,
  scenario: WeatherScenario,
  hour: number,
  toggles: {
    showSunRays: boolean;
    showShadows: boolean;
    showRain: boolean;
    showWind: boolean;
    showHeatMap: boolean;
    showSnowAccumulation: boolean;
    showHeatLossAreas: boolean;
    showCutawayView: boolean;
    showDrainage: boolean;
    showOpeningAirflow: boolean;
  },
  liveWeather?: LiveWeatherData | null
): EnvironmentalState {
  const geo = LOCATION_GEO[climate.id] || {
    id: climate.id,
    name: climate.name,
    latitude: climate.latitude,
    longitude: climate.longitude ?? 77.2,
    elevation_m: climate.altitude_m ?? 250,
    typicalSummerDay: 165,
    typicalWinterDay: 15,
    typicalMonsoonDay: 200,
    prevailingWindDirDeg: climate.hourly_wind_direction?.[12] ?? 240,
  };
  
  // Determine Day of Year according to Mode or Scenario
  let dayOfYear = geo.typicalSummerDay;
  if (scenario === 'summer_solstice') dayOfYear = 172;
  else if (scenario === 'winter_blizzard' || scenario.startsWith('test_')) dayOfYear = 15;
  else if (scenario === 'monsoon_downpour') dayOfYear = geo.typicalMonsoonDay;
  else {
    if (mode === 'summer') dayOfYear = geo.typicalSummerDay;
    else if (mode === 'winter') dayOfYear = geo.typicalWinterDay;
    else if (mode === 'rainy') dayOfYear = geo.typicalMonsoonDay;
    else dayOfYear = 100;
  }
  
  const solar = calculateSolarPosition(geo.latitude, dayOfYear, hour, 20);
  
  // Base climate values from dataset
  let tempC = interpolateHourly(climate.hourly_outdoor_temp, hour);
  let solarW = interpolateHourly(climate.hourly_solar_irradiance, hour);
  let windSpeed = interpolateHourly(climate.hourly_wind_speed, hour);
  let windDir = climate.hourly_wind_direction?.length
    ? interpolateHourly(climate.hourly_wind_direction, hour)
    : geo.prevailingWindDirDeg;
  let rainMmH = 0;
  let isActiveSnowfall = false;
  let snowfallRate = 0.0;
  let hasSnowCover = false;
  let snowDepthCm = 0.0;
  let cloudCover = 0.1;
  let fogDensity = 0.0;
  let conditionLabel = 'Clear';
  let weatherSource: 'live' | 'fallback' | 'simulated' = 'fallback';

  // Apply Live Weather API integration when scenario is 'actual'
  if (liveWeather && scenario === 'actual') {
    weatherSource = liveWeather.source;
    conditionLabel = liveWeather.condition_label;
    cloudCover = liveWeather.cloud_cover;
    windSpeed = liveWeather.wind_speed_m_s;
    windDir = liveWeather.wind_direction_deg;

    if (liveWeather.is_foggy) {
      fogDensity = 0.75;
    } else if (liveWeather.relative_humidity > 88 && liveWeather.temperature_c < 16) {
      fogDensity = 0.35;
    }

    const meanClimateTemp = (climate.hourly_outdoor_temp || []).reduce((a: number, b: number) => a + b, 0) / 24;
    const diurnalOffset = tempC - meanClimateTemp;
    tempC = Number((liveWeather.temperature_c + diurnalOffset * 0.4).toFixed(1));

    // A. Active Snowfall from live weather
    if (liveWeather.is_snowing) {
      isActiveSnowfall = true;
      snowfallRate = liveWeather.snowfall_cm > 0 ? Math.min(1.0, 0.4 + liveWeather.snowfall_cm / 5) : 0.65;
    } else {
      isActiveSnowfall = false;
      snowfallRate = 0.0;
    }

    // B. Snow-Covered Environment from live weather
    // Independent of active falling snow! Dras has snow depth (e.g. 7cm) even when not actively snowing.
    if (liveWeather.has_snow_cover || liveWeather.snow_depth_m > 0.01) {
      hasSnowCover = true;
      snowDepthCm = Math.max(2.0, Math.round(liveWeather.snow_depth_m * 100));
    } else {
      hasSnowCover = false;
      snowDepthCm = 0.0;
    }

    if (liveWeather.is_raining) {
      rainMmH = liveWeather.precipitation_mm > 0 ? liveWeather.precipitation_mm : 4.5;
    }
  }

  // --------------------------------------------------------------------------
  // CONTROLLED WEATHER SIMULATION TESTING MECHANISM
  // Completely isolates testing states from live weather
  // --------------------------------------------------------------------------
  if (scenario === 'test_clear_winter') {
    // 1. CLEAR DRY WINTER (e.g. Bhopal, Delhi 15°C, no snowfall, no snow cover)
    weatherSource = 'simulated';
    tempC = 15.0;
    solarW = solar.isDaylight ? 680 : 0;
    windSpeed = 3.2;
    isActiveSnowfall = false;
    snowfallRate = 0.0;
    hasSnowCover = false;
    snowDepthCm = 0.0;
    cloudCover = 0.05;
    fogDensity = 0.0;
    rainMmH = 0.0;
    conditionLabel = 'Simulated: Clear Dry Winter';

  } else if (scenario === 'test_active_snowfall') {
    // 2. ACTIVE SNOWFALL (Moderate snowfall -3.5°C, animated flakes + snow surfaces)
    weatherSource = 'simulated';
    tempC = -3.5;
    solarW = solar.isDaylight ? 180 : 0;
    windSpeed = 4.8;
    isActiveSnowfall = true;
    snowfallRate = 0.65;
    hasSnowCover = true;
    snowDepthCm = 4.0;
    cloudCover = 0.9;
    fogDensity = 0.15;
    rainMmH = 0.0;
    conditionLabel = 'Simulated: Active Snowfall';

  } else if (scenario === 'test_heavy_snowfall') {
    // 3. HEAVY SNOWFALL (Dense blizzard -12°C, fast flakes + thick snow blanket)
    weatherSource = 'simulated';
    tempC = -12.0;
    solarW = solar.isDaylight ? 100 : 0;
    windSpeed = 9.5;
    isActiveSnowfall = true;
    snowfallRate = 1.0;
    hasSnowCover = true;
    snowDepthCm = 12.0;
    cloudCover = 0.98;
    fogDensity = 0.5;
    rainMmH = 0.0;
    conditionLabel = 'Simulated: Heavy Snowfall (Blizzard)';

  } else if (scenario === 'test_snow_covered_ground') {
    // 4. SNOW-COVERED GROUND WITHOUT ACTIVE SNOWFALL (Cold calm day, snow on roof & ground, 0 falling snow)
    weatherSource = 'simulated';
    tempC = -6.5;
    solarW = solar.isDaylight ? 520 : 0;
    windSpeed = 2.0;
    isActiveSnowfall = false; // Strictly NO falling snow particles!
    snowfallRate = 0.0;
    hasSnowCover = true;       // Snow IS on rooftops and ground!
    snowDepthCm = 8.0;
    cloudCover = 0.35;
    fogDensity = 0.0;
    rainMmH = 0.0;
    conditionLabel = 'Simulated: Snow-Covered Ground (No Active Snow)';

  } else if (scenario === 'test_cold_fog') {
    // 5. COLD FOGGY WEATHER (Dense winter morning fog, low visibility, no snow)
    weatherSource = 'simulated';
    tempC = 7.5;
    solarW = solar.isDaylight ? 150 : 0;
    windSpeed = 1.2;
    isActiveSnowfall = false;
    snowfallRate = 0.0;
    hasSnowCover = false;
    snowDepthCm = 0.0;
    cloudCover = 0.85;
    fogDensity = 0.9;
    rainMmH = 0.0;
    conditionLabel = 'Simulated: Cold Fog / Mist';

  } else if (scenario === 'winter_blizzard') {
    weatherSource = 'simulated';
    tempC = -16.0;
    solarW = solar.isDaylight ? 90 : 0;
    windSpeed = 11.0;
    isActiveSnowfall = true;
    snowfallRate = 1.0;
    hasSnowCover = true;
    snowDepthCm = 15.0;
    cloudCover = 0.95;
    fogDensity = 0.55;
    conditionLabel = 'Simulated: Himalayan Blizzard';

  } else if (scenario === 'summer_solstice') {
    weatherSource = 'simulated';
    tempC = Math.max(tempC, 36.0);
    solarW = Math.max(solarW * 1.15, solar.isDaylight ? 250 : 0);
    cloudCover = 0.05;
    fogDensity = 0.0;
    isActiveSnowfall = false;
    snowfallRate = 0.0;
    hasSnowCover = false;
    conditionLabel = 'Simulated: Summer Solstice';

  } else if (scenario === 'desert_heatwave') {
    weatherSource = 'simulated';
    tempC = Math.max(43.0, tempC + 6.0);
    solarW = Math.max(solarW * 1.2, solar.isDaylight ? 280 : 0);
    windSpeed = Math.max(windSpeed, 5.5);
    cloudCover = 0.02;
    fogDensity = 0.0;
    isActiveSnowfall = false;
    snowfallRate = 0.0;
    hasSnowCover = false;
    conditionLabel = 'Simulated: Desert Heatwave';

  } else if (scenario === 'monsoon_downpour') {
    weatherSource = 'simulated';
    tempC = Math.min(tempC, 24.0);
    solarW *= 0.15;
    windSpeed = Math.max(windSpeed, 7.5);
    rainMmH = 38.0;
    cloudCover = 0.95;
    isActiveSnowfall = false;
    snowfallRate = 0.0;
    hasSnowCover = false;
    conditionLabel = 'Simulated: Monsoon Downpour';

  } else {
    // Mode-specific physical responses when scenario === 'actual'
    if (mode === 'winter') {
      // In winter mode, if no live weather or simulation override:
      // High-altitude cold desert (Ladakh/Dras) baseline has existing snow cover in winter
      if (!liveWeather) {
        if (geo.elevation_m > 2500 || geo.latitude > 33.0) {
          hasSnowCover = true;
          snowDepthCm = 6.0;
          isActiveSnowfall = false;
          snowfallRate = 0.0;
        } else {
          hasSnowCover = false;
          snowDepthCm = 0.0;
          isActiveSnowfall = false;
          snowfallRate = 0.0;
        }
      }

      if (hour >= 4 && hour <= 9 && (fogDensity > 0 || cloudCover > 0.4)) {
        fogDensity = Math.max(fogDensity, 0.45);
      }
    } else if (mode === 'rainy') {
      cloudCover = Math.max(cloudCover, 0.85);
      rainMmH = rainMmH > 0 ? rainMmH : (climate.id === 'shillong' ? 28.0 : climate.id === 'delhi' ? 18.0 : 12.0);
      solarW *= 0.22;
      isActiveSnowfall = false;
      snowfallRate = 0.0;
      hasSnowCover = false;
    } else if (mode === 'summer') {
      cloudCover = Math.min(cloudCover, 0.25);
      isActiveSnowfall = false;
      snowfallRate = 0.0;
      hasSnowCover = false;
      rainMmH = 0.0;
    } else if (mode === 'wind') {
      windSpeed = Math.max(windSpeed, 6.5);
      cloudCover = Math.min(cloudCover, 0.4);
    }
  }
  
  if (!solar.isDaylight) {
    solarW = 0;
  } else {
    solarW *= Math.max(0.1, 1 - cloudCover * 0.75);
  }

  // C. Dry Winter Condition: Winter mode with neither active snowfall nor surface snow cover
  const isDryWinter = mode === 'winter' && !isActiveSnowfall && !hasSnowCover;
  
  return {
    hour,
    mode,
    scenario,
    temperature_c: Number(tempC.toFixed(1)),
    apparent_temp_c: Number((tempC - (windSpeed * 0.4)).toFixed(1)),
    solar_irradiance_w_m2: Math.round(solarW),
    wind_speed_m_s: Number(windSpeed.toFixed(1)),
    wind_direction_deg: windDir,
    rainfall_mm_h: Number(rainMmH.toFixed(1)),
    is_active_snowfall: isActiveSnowfall,
    snowfall_rate: snowfallRate,
    has_snow_cover: hasSnowCover,
    snow_depth_cm: snowDepthCm,
    is_dry_winter: isDryWinter,
    cloud_cover: Number(cloudCover.toFixed(2)),
    fog_density: Number(fogDensity.toFixed(2)),
    is_raining: rainMmH > 0,
    condition_label: conditionLabel,
    weather_source: weatherSource,
    sun_altitude_deg: Number(solar.altitudeDeg.toFixed(1)),
    sun_azimuth_deg: Number(solar.azimuthDeg.toFixed(1)),
    sun_position_3d: { x: solar.x, y: solar.y, z: solar.z },
    is_daylight: solar.isDaylight,
    ...toggles
  };
}
