import type { Climate } from '../types';
import { fetchRealWeatherApi } from '../services/api';

export interface CityLocation {
  id: string;
  name: string;
  region: string;
  country: string;
  latitude: number;
  longitude: number;
  elevation_m: number;
  climate_category: 'Cold and Arid' | 'Extreme Cold' | 'Hot and Arid' | 'Humid and Rainy' | 'Composite Climate' | 'Moderate / Temperate';
  description: string;
}

export const SEARCHABLE_CITIES: CityLocation[] = [
  // Primary Reference Cities
  {
    id: 'ladakh',
    name: 'Ladakh',
    region: 'Northern Himalayas, Ladakh',
    country: 'India',
    latitude: 34.15,
    longitude: 77.58,
    elevation_m: 3500,
    climate_category: 'Cold and Arid',
    description: 'High altitude cold desert with sub-zero nights, extreme diurnal temperature range and intense solar baking.'
  },
  {
    id: 'dras',
    name: 'Dras',
    region: 'Kargil, Ladakh',
    country: 'India',
    latitude: 34.43,
    longitude: 75.76,
    elevation_m: 3280,
    climate_category: 'Extreme Cold',
    description: 'Second coldest inhabited valley with severe freezing winter shock and high cold winds.'
  },
  {
    id: 'jaisalmer',
    name: 'Jaisalmer',
    region: 'Thar Desert, Rajasthan',
    country: 'India',
    latitude: 26.91,
    longitude: 70.90,
    elevation_m: 225,
    climate_category: 'Hot and Arid',
    description: 'Intense daytime desert baking, high ambient heat waves and cool desert nights with large diurnal range.'
  },
  {
    id: 'shillong',
    name: 'Shillong',
    region: 'Meghalaya, North East',
    country: 'India',
    latitude: 25.57,
    longitude: 91.88,
    elevation_m: 1525,
    climate_category: 'Humid and Rainy',
    description: 'High cloud cover, dense monsoon rainfall, high humidity and damp mountain chill year-round.'
  },
  {
    id: 'delhi',
    name: 'Delhi / NCR',
    region: 'Northern Plains',
    country: 'India',
    latitude: 28.61,
    longitude: 77.20,
    elevation_m: 216,
    climate_category: 'Composite Climate',
    description: 'Hot summers, cold winter snaps, and seasonal monsoon humidity with high diurnal variation.'
  },
  // Indian Cities Requested (Bhopal, Indore, Pune, etc.)
  {
    id: 'bhopal',
    name: 'Bhopal',
    region: 'Madhya Pradesh',
    country: 'India',
    latitude: 23.25,
    longitude: 77.41,
    elevation_m: 527,
    climate_category: 'Composite Climate',
    description: 'Central plateau climate with warm summers, moderate winters, and July-August monsoon precipitation.'
  },
  {
    id: 'indore',
    name: 'Indore',
    region: 'Malwa, Madhya Pradesh',
    country: 'India',
    latitude: 22.71,
    longitude: 75.85,
    elevation_m: 553,
    climate_category: 'Composite Climate',
    description: 'Pleasant Malwa plateau elevation with hot dry pre-monsoon summers and cool evenings (Shab-e-Malwa).'
  },
  {
    id: 'pune',
    name: 'Pune',
    region: 'Maharashtra',
    country: 'India',
    latitude: 18.52,
    longitude: 73.85,
    elevation_m: 560,
    climate_category: 'Moderate / Temperate',
    description: 'Deccan plateau leeward climate with pleasant year-round temperatures and moderate seasonal monsoon.'
  },
  {
    id: 'mumbai',
    name: 'Mumbai',
    region: 'Konkan Coast, Maharashtra',
    country: 'India',
    latitude: 19.07,
    longitude: 72.87,
    elevation_m: 14,
    climate_category: 'Humid and Rainy',
    description: 'Warm humid coastal climate with maritime moderation, high relative humidity and heavy coastal monsoon.'
  },
  {
    id: 'bengaluru',
    name: 'Bengaluru',
    region: 'Karnataka',
    country: 'India',
    latitude: 12.97,
    longitude: 77.59,
    elevation_m: 920,
    climate_category: 'Moderate / Temperate',
    description: 'High plateau elevation offering mild subtropical weather, moderate diurnal swings and cool breezes.'
  },
  {
    id: 'jaipur',
    name: 'Jaipur',
    region: 'Rajasthan',
    country: 'India',
    latitude: 26.91,
    longitude: 75.78,
    elevation_m: 431,
    climate_category: 'Hot and Arid',
    description: 'Semi-arid desert edge climate with scorching summer peaks, low humidity and clear starry cold winter nights.'
  },
  {
    id: 'shimla',
    name: 'Shimla',
    region: 'Himachal Pradesh',
    country: 'India',
    latitude: 31.10,
    longitude: 77.17,
    elevation_m: 2276,
    climate_category: 'Cold and Arid',
    description: 'Sub-alpine Himalayan climate with winter snowfall, chilly mountain air and heavy monsoon cloudbursts.'
  },
  {
    id: 'srinagar',
    name: 'Srinagar',
    region: 'Kashmir Valley',
    country: 'India',
    latitude: 34.08,
    longitude: 74.79,
    elevation_m: 1585,
    climate_category: 'Cold and Arid',
    description: 'Inter-montane valley climate with severe sub-zero winters, autumn chills, and moderate summer warmth.'
  },
  {
    id: 'hyderabad',
    name: 'Hyderabad',
    region: 'Telangana',
    country: 'India',
    latitude: 17.38,
    longitude: 78.48,
    elevation_m: 542,
    climate_category: 'Composite Climate',
    description: 'Semi-arid tropical plateau with hot dry summers and mild winters.'
  },
  {
    id: 'ahmedabad',
    name: 'Ahmedabad',
    region: 'Gujarat',
    country: 'India',
    latitude: 23.02,
    longitude: 72.57,
    elevation_m: 53,
    climate_category: 'Hot and Arid',
    description: 'Hot semi-arid climate with intense dry summer months and sudden monsoon downpours.'
  },
  {
    id: 'kolkata',
    name: 'Kolkata',
    region: 'West Bengal',
    country: 'India',
    latitude: 22.57,
    longitude: 88.36,
    elevation_m: 9,
    climate_category: 'Humid and Rainy',
    description: 'Tropical wet-and-dry climate with high ambient humidity and prolonged monsoon storms.'
  },
  {
    id: 'chennai',
    name: 'Chennai',
    region: 'Tamil Nadu',
    country: 'India',
    latitude: 13.08,
    longitude: 80.27,
    elevation_m: 6,
    climate_category: 'Humid and Rainy',
    description: 'Tropical maritime climate with heavy Northeast retreating monsoon rains and high coastal humidity.'
  },
  {
    id: 'denver',
    name: 'Denver',
    region: 'Colorado',
    country: 'USA',
    latitude: 39.73,
    longitude: -104.99,
    elevation_m: 1609,
    climate_category: 'Cold and Arid',
    description: 'Mile High continental semi-arid climate with intense sunshine, winter snow storms and low humidity.'
  },
  {
    id: 'zurich',
    name: 'Zurich',
    region: 'Central Switzerland',
    country: 'Switzerland',
    latitude: 47.37,
    longitude: 8.54,
    elevation_m: 408,
    climate_category: 'Cold and Arid',
    description: 'Temperate oceanic-continental transition with cold winters, frequent cloud cover and Alpine mountain breezes.'
  },
  {
    id: 'cairo',
    name: 'Cairo',
    region: 'Nile Valley',
    country: 'Egypt',
    latitude: 30.04,
    longitude: 31.23,
    elevation_m: 23,
    climate_category: 'Hot and Arid',
    description: 'Extreme hot desert climate with virtually zero annual precipitation and intense solar irradiation.'
  },
  {
    id: 'tokyo',
    name: 'Tokyo',
    region: 'Kanto Plain',
    country: 'Japan',
    latitude: 35.67,
    longitude: 139.65,
    elevation_m: 40,
    climate_category: 'Humid and Rainy',
    description: 'Humid subtropical climate with hot wet summers, typhoons and cool dry winters.'
  }
];

/**
 * Searches locations matching query string.
 * First queries local curated index, then attempts online geocoding if online.
 */
export async function searchLocations(query: string): Promise<CityLocation[]> {
  const clean = query.trim().toLowerCase();
  if (!clean) return [];

  // 1. Search local curated cities
  const localMatches = SEARCHABLE_CITIES.filter(c => 
    c.name.toLowerCase().includes(clean) ||
    c.region.toLowerCase().includes(clean) ||
    c.country.toLowerCase().includes(clean) ||
    c.climate_category.toLowerCase().includes(clean)
  );

  // If we already have strong local matches, return them immediately
  if (localMatches.length >= 2 || clean.length < 3) {
    return localMatches;
  }

  // 2. Online Geocoding attempt with short timeout (fallback to empty)
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 2000);
    const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(clean)}&limit=5`, {
      signal: controller.signal,
      headers: { 'Accept-Language': 'en' }
    });
    clearTimeout(timeoutId);

    if (res.ok) {
      const data = await res.json();
      if (Array.isArray(data) && data.length > 0) {
        const onlineResults: CityLocation[] = data.map((item: { display_name: string; lat: string; lon: string }, idx: number) => {
          const lat = parseFloat(item.lat);
          const lon = parseFloat(item.lon);
          const parts = item.display_name.split(',').map((s: string) => s.trim());
          const name = parts[0] || 'Unknown Location';
          const country = parts[parts.length - 1] || '';
          const region = parts.slice(1, -1).slice(0, 2).join(', ');

          // Infer climate category from latitude and elevation
          let cat: CityLocation['climate_category'] = 'Composite Climate';
          if (Math.abs(lat) > 40 || lat > 32) cat = 'Cold and Arid';
          else if (Math.abs(lat) < 28 && Math.abs(lat) > 20) cat = 'Hot and Arid';

          const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '') || 'loc';
          return {
            id: `online_${slug}_${Math.round(lat * 100)}_${Math.round(lon * 100)}_${idx}`,
            name,
            region: region || country,
            country,
            latitude: Number(lat.toFixed(2)),
            longitude: Number(lon.toFixed(2)),
            elevation_m: 250,
            climate_category: cat,
            description: `Geographical coordinates (${lat.toFixed(2)}°N, ${lon.toFixed(2)}°E). Custom microclimate loaded.`
          };
        });

        // Merge without duplicates
        const combined = [...localMatches];
        onlineResults.forEach(o => {
          if (!combined.some(c => c.name.toLowerCase() === o.name.toLowerCase())) {
            combined.push(o);
          }
        });
        return combined;
      }
    }
  } catch {
    // Network unavailable or aborted, return local matches
  }

  return localMatches;
}

/**
 * Finds closest known location via Haversine distance.
 */
export function getNearestLocation(lat: number, lon: number): CityLocation {
  let closest = SEARCHABLE_CITIES[0];
  let minDistance = Infinity;

  for (const city of SEARCHABLE_CITIES) {
    const dLat = (city.latitude - lat) * (Math.PI / 180);
    const dLon = (city.longitude - lon) * (Math.PI / 180);
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat * (Math.PI / 180)) * Math.cos(city.latitude * (Math.PI / 180)) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
    const dist = 6371 * c; // km

    if (dist < minDistance) {
      minDistance = dist;
      closest = city;
    }
  }

  return closest;
}

/**
 * Reverse geocodes latitude/longitude into a location name, with offline nearest-city fallback.
 */
export async function reverseGeocodeCoordinates(lat: number, lon: number): Promise<CityLocation> {
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 2500);
    const res = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lon}`, {
      signal: controller.signal,
      headers: { 'Accept-Language': 'en' }
    });
    clearTimeout(timeoutId);

    if (res.ok) {
      const data = await res.json();
      if (data && data.address) {
        const city = data.address.city || data.address.town || data.address.village || data.address.suburb || data.address.county || 'Detected Area';
        const state = data.address.state || data.address.region || '';
        const country = data.address.country || '';

        const nearest = getNearestLocation(lat, lon);

        return {
          id: `gps_${Date.now()}`,
          name: city,
          region: state ? `${state}, ${country}` : country,
          country,
          latitude: Number(lat.toFixed(2)),
          longitude: Number(lon.toFixed(2)),
          elevation_m: nearest.elevation_m,
          climate_category: nearest.climate_category,
          description: `Automatically detected via device GPS (${lat.toFixed(2)}°N, ${lon.toFixed(2)}°E).`
        };
      }
    }
  } catch {
    // Offline or timeout
  }

  // Fallback without substituting another city's weather
  return {
    id: `gps_${Math.abs(Math.round(lat * 100))}_${Math.abs(Math.round(lon * 100))}`,
    name: `Site (${lat.toFixed(2)}°N, ${lon.toFixed(2)}°E)`,
    region: `Coordinates ${lat.toFixed(3)}°, ${lon.toFixed(3)}°`,
    country: '',
    latitude: Number(lat.toFixed(3)),
    longitude: Number(lon.toFixed(3)),
    elevation_m: 0,
    climate_category: 'Composite Climate',
    description: `Exact GPS coordinates (${lat.toFixed(3)}°N, ${lon.toFixed(3)}°E). Real meteorological retrieval required.`
  };
}

/**
 * Retrieves verified real meteorological data (live forecast or historical ERA5 observations)
 * for any location worldwide. Never generates synthetic/random weather or substitutes another location.
 */
export async function fetchVerifiedClimateForLocation(
  city: CityLocation,
  mode: 'live' | 'historical' = 'live',
  date?: string
): Promise<Climate> {
  try {
    return await fetchRealWeatherApi({
      location_id: city.id,
      location_name: city.name,
      region: city.region ? `${city.region}${city.country ? ', ' + city.country : ''}` : city.country,
      latitude: city.latitude,
      longitude: city.longitude,
      altitude_m: city.elevation_m,
      mode,
      date,
      save_to_db: true
    });
  } catch (backendErr: any) {
    // Only attempt direct Open-Meteo fallback if backend itself was unreachable (network/offline)
    const msg = backendErr?.message || '';
    const isBackendUnreachable = msg.includes('Failed to fetch') || msg.includes('NetworkError');
    if (!isBackendUnreachable) {
      throw backendErr;
    }

    const hourlyVars = 'temperature_2m,relative_humidity_2m,shortwave_radiation,wind_speed_10m,wind_direction_10m';
    const base = mode === 'historical' && date
      ? `https://archive-api.open-meteo.com/v1/archive?latitude=${city.latitude}&longitude=${city.longitude}&start_date=${date}&end_date=${date}&hourly=${hourlyVars}&wind_speed_unit=ms&timezone=auto`
      : `https://api.open-meteo.com/v1/forecast?latitude=${city.latitude}&longitude=${city.longitude}&hourly=${hourlyVars}&wind_speed_unit=ms&forecast_days=1&timezone=auto`;

    const res = await fetch(base);
    if (!res.ok) {
      throw new Error(
        `Weather data unavailable for ${city.name}. Please upload a valid EnergyPlus .epw weather file or provide verified observations.`
      );
    }
    const payload = await res.json();
    const h = payload.hourly;
    if (!h?.temperature_2m || h.temperature_2m.length < 24) {
      throw new Error(
        `Incomplete meteorological data for ${city.name}. Please upload a valid .epw weather file.`
      );
    }

    const toSafeArray = (arr: unknown): number[] =>
      Array.isArray(arr)
        ? arr.slice(0, 24).map(v => (typeof v === 'number' && Number.isFinite(v) ? Number(v.toFixed(1)) : 0))
        : [];
    const rawTemps = h.temperature_2m.slice(0, 24);
    if (rawTemps.some((v: unknown) => typeof v !== 'number' || !Number.isFinite(v))) {
      throw new Error(
        `Incomplete temperature observations for ${city.name}. Please upload a valid .epw weather file.`
      );
    }
    const t24: number[] = rawTemps.map((v: number) => Number(v.toFixed(1)));
    const rh24: number[] = toSafeArray(h.relative_humidity_2m);
    const sol24: number[] = toSafeArray(h.shortwave_radiation);
    const ws24: number[] = toSafeArray(h.wind_speed_10m);
    const wd24: number[] = toSafeArray(h.wind_direction_10m);
    const meanT = t24.reduce((a, b) => a + b, 0) / 24;

    return {
      id: city.id,
      name: `${city.name} (${mode === 'live' ? 'Live' : 'Observed'})`,
      region: city.region || city.country,
      altitude_m: city.elevation_m,
      description: `Real meteorological observations retrieved for ${city.name} (${city.latitude.toFixed(2)}°, ${city.longitude.toFixed(2)}°).`,
      latitude: city.latitude,
      longitude: city.longitude,
      design_day: mode === 'historical' && date ? `Historical Observations (${date})` : 'Live 24h Weather',
      hourly_outdoor_temp: t24,
      hourly_relative_humidity: rh24,
      hourly_solar_irradiance: sol24,
      hourly_wind_speed: ws24,
      hourly_wind_direction: wd24,
      ground_temp: Number(meanT.toFixed(1)),
      recommended_focus: 'Retrieved from documented Open-Meteo meteorological endpoint.',
      data_type: mode === 'historical' ? 'historical_observations' : 'live_weather',
      source_name: mode === 'historical' ? 'Open-Meteo ERA5 Historical Archive' : 'Open-Meteo Live Meteorological API',
      source_reference: base,
      observation_period: mode === 'historical' && date ? `Observed Date: ${date}` : 'Live 24h Diurnal Window',
      verification_status: 'verified'
    };
  }
}
