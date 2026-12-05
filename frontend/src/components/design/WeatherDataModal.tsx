import React, { useState } from 'react';
import {
  X,
  CloudSun,
  Upload,
  Search,
  CheckCircle2,
  AlertTriangle,
  MapPin,
  Wind,
  Droplets,
  Sun,
  Thermometer,
  Compass,
  Calendar
} from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';
import { fetchRealWeatherApi, uploadEpwWeatherApi } from '../../services/api';
import { searchLocations, type CityLocation } from '../../utils/locationService';

interface Props {
  isOpen: boolean;
  onClose: () => void;
}

export const WEATHER_DATA_TYPE_LABELS: Record<string, { label: string; badgeClass: string }> = {
  live_weather: {
    label: 'Live Weather',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200'
  },
  historical_observations: {
    label: 'Historical Observations',
    badgeClass: 'bg-sky-50 text-sky-700 border-sky-200'
  },
  typical_meteorological: {
    label: 'Typical Meteorological (TMY / EPW)',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200'
  }
};

export const WeatherDataModal: React.FC<Props> = ({ isOpen, onClose }) => {
  const { climates, currentDesign, updateDesign, addCustomClimate } = useShelter();
  const activeClimate = climates.find(c => c.id === currentDesign.location_id);

  const [tab, setTab] = useState<'inspect' | 'fetch' | 'epw'>('inspect');

  // City / Coordinate fetch state
  const [cityQuery, setCityQuery] = useState<string>('');
  const [cityResults, setCityResults] = useState<CityLocation[]>([]);
  const [latInput, setLatInput] = useState<string>(String(activeClimate?.latitude ?? 34.15));
  const [lonInput, setLonInput] = useState<string>(String(activeClimate?.longitude ?? 77.58));
  const [nameInput, setNameInput] = useState<string>(activeClimate?.name.split(' (')[0] || 'Custom Site');
  const [fetchMode, setFetchMode] = useState<'live' | 'historical'>('live');
  const [histDate, setHistDate] = useState<string>('2025-01-15');

  // EPW upload state
  const [epwMode, setEpwMode] = useState<'peak_winter' | 'peak_summer' | 'monthly_mean' | 'specific_date'>('peak_winter');
  const [epwMonth, setEpwMonth] = useState<string>('1');
  const [epwDay, setEpwDay] = useState<string>('15');

  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleCitySearch = async (q: string) => {
    setCityQuery(q);
    if (q.trim().length < 2) {
      setCityResults([]);
      return;
    }
    const res = await searchLocations(q);
    setCityResults(res);
  };

  const handlePickCity = (c: CityLocation) => {
    setNameInput(c.name);
    setLatInput(String(c.latitude));
    setLonInput(String(c.longitude));
    setCityResults([]);
    setCityQuery(c.name);
  };

  const handleFetchWeather = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setStatusMsg(null);
    setIsLoading(true);
    try {
      const lat = parseFloat(latInput);
      const lon = parseFloat(lonInput);
      if (Number.isNaN(lat) || Number.isNaN(lon)) {
        throw new Error('Please enter valid numeric latitude and longitude.');
      }
      const fetched = await fetchRealWeatherApi({
        location_name: nameInput.trim() || `Site ${lat.toFixed(2)}, ${lon.toFixed(2)}`,
        latitude: lat,
        longitude: lon,
        mode: fetchMode,
        date: fetchMode === 'historical' ? histDate : undefined
      });
      addCustomClimate(fetched);
      updateDesign({ location_id: fetched.id });
      setStatusMsg(`Loaded verified ${fetched.data_type?.replace('_', ' ')} data for ${fetched.name}.`);
      setTab('inspect');
    } catch (err: any) {
      setErrorMsg(
        err?.message ||
          'Weather data is unavailable for this location. Please upload a valid EnergyPlus .epw weather file.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  const handleEpwUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErrorMsg(null);
    setStatusMsg(null);
    setIsLoading(true);
    try {
      const parsed = await uploadEpwWeatherApi(
        file,
        epwMode,
        epwMode === 'monthly_mean' || epwMode === 'specific_date' ? parseInt(epwMonth, 10) : undefined,
        epwMode === 'specific_date' ? parseInt(epwDay, 10) : undefined
      );
      addCustomClimate(parsed);
      updateDesign({ location_id: parsed.id });
      setStatusMsg(`Imported EnergyPlus EPW station '${parsed.name}' (${parsed.design_day}).`);
      setTab('inspect');
    } catch (err: any) {
      setErrorMsg(err?.message || 'Failed to parse .epw weather file.');
    } finally {
      setIsLoading(false);
    }
  };

  const typeInfo = WEATHER_DATA_TYPE_LABELS[activeClimate?.data_type || 'typical_meteorological'] ||
    WEATHER_DATA_TYPE_LABELS.typical_meteorological;

  const avgRh = activeClimate?.hourly_relative_humidity?.length
    ? Math.round(activeClimate.hourly_relative_humidity.reduce((a, b) => a + b, 0) / activeClimate.hourly_relative_humidity.length)
    : null;
  const avgWindDir = activeClimate?.hourly_wind_direction?.length
    ? Math.round(activeClimate.hourly_wind_direction.reduce((a, b) => a + b, 0) / activeClimate.hourly_wind_direction.length)
    : null;

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
      <div className="bg-white w-full max-w-5xl rounded-3xl shadow-2xl border border-[#E0DED3] overflow-hidden flex flex-col max-h-[90vh]">
        {/* Header */}
        <div className="bg-forest text-white px-6 py-4 flex items-center justify-between shrink-0">
          <div className="flex items-center space-x-3">
            <CloudSun className="w-5 h-5 text-solar" />
            <div>
              <h2 className="text-base font-extrabold tracking-tight">
                Real Weather & Environmental Data System
              </h2>
              <p className="text-[11px] text-white/75">
                EnergyPlus EPW • Open-Meteo Live & ERA5 Historical Observations • Zero Random Substitution
              </p>
            </div>
          </div>

          <div className="flex items-center space-x-2">
            <button
              onClick={() => setTab('inspect')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold ${tab === 'inspect' ? 'bg-white text-forest' : 'bg-white/10 text-white hover:bg-white/20'}`}
            >
              Active Dataset
            </button>
            <button
              onClick={() => setTab('fetch')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold ${tab === 'fetch' ? 'bg-solar text-forest' : 'bg-white/10 text-white hover:bg-white/20'}`}
            >
              Fetch Live / Historical
            </button>
            <button
              onClick={() => setTab('epw')}
              className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center space-x-1 ${tab === 'epw' ? 'bg-solar text-forest' : 'bg-white/10 text-white hover:bg-white/20'}`}
            >
              <Upload className="w-3.5 h-3.5" />
              <span>Upload EPW</span>
            </button>
            <button onClick={onClose} className="p-1.5 rounded-full hover:bg-white/15">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="p-6 overflow-y-auto space-y-5 text-xs">
          {statusMsg && (
            <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-2.5 rounded-xl font-semibold flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{statusMsg}</span>
            </div>
          )}

          {errorMsg && (
            <div className="bg-rose-50 border border-rose-200 text-rose-800 px-4 py-3 rounded-xl font-semibold flex items-start space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <p>{errorMsg}</p>
                <button
                  type="button"
                  onClick={() => setTab('epw')}
                  className="underline font-bold text-rose-900"
                >
                  Upload an EnergyPlus (.epw) weather file instead →
                </button>
              </div>
            </div>
          )}

          {tab === 'inspect' && (
            activeClimate ? (
              <div className="space-y-5">
                <div className="bg-[#FAF9F5] border border-[#E5E3D8] rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <div>
                    <div className="flex items-center space-x-2">
                      <MapPin className="w-4 h-4 text-earth" />
                      <h3 className="text-base font-extrabold text-forest">{activeClimate.name}</h3>
                      <span className={`px-2 py-0.5 rounded-full border text-[10px] font-bold ${typeInfo.badgeClass}`}>
                        {typeInfo.label}
                      </span>
                    </div>
                    <p className="text-[11px] text-gray-600 mt-1">
                      <strong>Source:</strong> {activeClimate.source_name || 'Verified Meteorological Reference'} •{' '}
                      <strong>Period:</strong> {activeClimate.observation_period || activeClimate.design_day}
                    </p>
                    {activeClimate.source_reference && (
                      <p className="text-[10px] text-gray-500 mt-0.5 break-all">
                        <strong>Reference:</strong> {activeClimate.source_reference}
                      </p>
                    )}
                  </div>
                  <div className="text-right text-[11px] text-gray-600 shrink-0">
                    <div>Lat: <strong>{activeClimate.latitude}°</strong> {activeClimate.longitude !== undefined ? `• Lon: ${activeClimate.longitude}°` : ''}</div>
                    <div>Elevation: <strong>{activeClimate.altitude_m} m</strong></div>
                  </div>
                </div>

                {/* 6 Environmental Parameters Summary */}
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                  <div className="bg-white border border-[#E5E3D8] rounded-2xl p-3">
                    <div className="flex items-center space-x-1 text-gray-500 text-[10px] font-bold uppercase">
                      <Thermometer className="w-3.5 h-3.5 text-rose-500" />
                      <span>Outdoor Temp</span>
                    </div>
                    <div className="text-sm font-extrabold text-forest mt-1">
                      {Math.min(...activeClimate.hourly_outdoor_temp)}° to {Math.max(...activeClimate.hourly_outdoor_temp)}°C
                    </div>
                  </div>
                  <div className="bg-white border border-[#E5E3D8] rounded-2xl p-3">
                    <div className="flex items-center space-x-1 text-gray-500 text-[10px] font-bold uppercase">
                      <Droplets className="w-3.5 h-3.5 text-sky-500" />
                      <span>Rel. Humidity</span>
                    </div>
                    <div className="text-sm font-extrabold text-forest mt-1">
                      {avgRh !== null ? `${avgRh}% mean` : 'Unavailable'}
                    </div>
                  </div>
                  <div className="bg-white border border-[#E5E3D8] rounded-2xl p-3">
                    <div className="flex items-center space-x-1 text-gray-500 text-[10px] font-bold uppercase">
                      <Sun className="w-3.5 h-3.5 text-amber-500" />
                      <span>Peak Solar GHI</span>
                    </div>
                    <div className="text-sm font-extrabold text-forest mt-1">
                      {Math.max(...activeClimate.hourly_solar_irradiance)} W/m²
                    </div>
                  </div>
                  <div className="bg-white border border-[#E5E3D8] rounded-2xl p-3">
                    <div className="flex items-center space-x-1 text-gray-500 text-[10px] font-bold uppercase">
                      <Wind className="w-3.5 h-3.5 text-teal-600" />
                      <span>Wind Speed</span>
                    </div>
                    <div className="text-sm font-extrabold text-forest mt-1">
                      {(activeClimate.hourly_wind_speed.reduce((a, b) => a + b, 0) / 24).toFixed(1)} m/s avg
                    </div>
                  </div>
                  <div className="bg-white border border-[#E5E3D8] rounded-2xl p-3">
                    <div className="flex items-center space-x-1 text-gray-500 text-[10px] font-bold uppercase">
                      <Compass className="w-3.5 h-3.5 text-indigo-500" />
                      <span>Wind Direction</span>
                    </div>
                    <div className="text-sm font-extrabold text-forest mt-1">
                      {avgWindDir !== null ? `${avgWindDir}°` : 'Unavailable'}
                    </div>
                  </div>
                  <div className="bg-white border border-[#E5E3D8] rounded-2xl p-3">
                    <div className="flex items-center space-x-1 text-gray-500 text-[10px] font-bold uppercase">
                      <Calendar className="w-3.5 h-3.5 text-earth" />
                      <span>Diurnal Swing</span>
                    </div>
                    <div className="text-sm font-extrabold text-forest mt-1">
                      {(Math.max(...activeClimate.hourly_outdoor_temp) - Math.min(...activeClimate.hourly_outdoor_temp)).toFixed(1)}°C
                    </div>
                  </div>
                </div>

                {/* 24h Hourly Table */}
                <div className="border border-[#E5E3D8] rounded-2xl overflow-x-auto">
                  <table className="w-full text-left text-[11px]">
                    <thead className="bg-[#FAF9F5] border-b border-[#E5E3D8] text-forest font-bold">
                      <tr>
                        <th className="px-3 py-2">Hour</th>
                        <th className="px-3 py-2">Air Temp (°C)</th>
                        <th className="px-3 py-2">RH (%)</th>
                        <th className="px-3 py-2">Solar GHI (W/m²)</th>
                        <th className="px-3 py-2">Wind (m/s)</th>
                        <th className="px-3 py-2">Wind Dir (°)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F0EFE6]">
                      {activeClimate.hourly_outdoor_temp.map((t, h) => (
                        <tr key={h} className="hover:bg-[#FAF9F5]/60">
                          <td className="px-3 py-1.5 font-bold text-forest">{String(h).padStart(2, '0')}:00</td>
                          <td className="px-3 py-1.5">{t}</td>
                          <td className="px-3 py-1.5">{activeClimate.hourly_relative_humidity?.[h] ?? '—'}</td>
                          <td className="px-3 py-1.5">{activeClimate.hourly_solar_irradiance?.[h] ?? '—'}</td>
                          <td className="px-3 py-1.5">{activeClimate.hourly_wind_speed?.[h] ?? '—'}</td>
                          <td className="px-3 py-1.5">{activeClimate.hourly_wind_direction?.[h] ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <div className="bg-rose-50 border border-rose-200 rounded-2xl p-5 text-rose-900 space-y-2">
                <p className="font-bold">No verified weather dataset selected for '{currentDesign.location_id}'.</p>
                <p>Use "Fetch Live / Historical" or "Upload EPW" above to load verified site weather. Aashray will never substitute another location's weather.</p>
              </div>
            )
          )}

          {tab === 'fetch' && (
            <form onSubmit={handleFetchWeather} className="space-y-4">
              <div className="bg-mint/40 border border-[#C8E6C9] rounded-2xl p-4 text-forest">
                Retrieve real meteorological observations for any shelter site coordinates via documented <strong>Open-Meteo Live Forecast</strong> or <strong>ERA5 Historical Reanalysis Archive</strong>.
              </div>

              <div className="relative">
                <label className="block font-bold text-forest mb-1">Search City / Site to Populate Coordinates</label>
                <div className="relative">
                  <Search className="w-4 h-4 text-gray-400 absolute left-3 top-2.5" />
                  <input
                    value={cityQuery}
                    onChange={e => handleCitySearch(e.target.value)}
                    placeholder="Type city name (e.g., Leh, Shimla, Pune, Jaipur)..."
                    className="w-full pl-9 pr-3 py-2 border border-[#D5D3C5] rounded-xl bg-[#FAF9F5]"
                  />
                </div>
                {cityResults.length > 0 && (
                  <div className="mt-1 border border-[#D5D3C5] rounded-xl bg-white shadow-md max-h-40 overflow-y-auto divide-y">
                    {cityResults.map(c => (
                      <button
                        key={c.id}
                        type="button"
                        onClick={() => handlePickCity(c)}
                        className="w-full text-left px-3 py-2 hover:bg-mint/40 flex items-center justify-between"
                      >
                        <span className="font-bold text-forest">{c.name}, {c.region}</span>
                        <span className="text-[10px] text-gray-500">{c.latitude}°, {c.longitude}°</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block font-bold text-forest mb-1">Site Name *</label>
                  <input required value={nameInput} onChange={e => setNameInput(e.target.value)} className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
                </div>
                <div>
                  <label className="block font-bold text-forest mb-1">Latitude (°) *</label>
                  <input required type="number" step="0.0001" value={latInput} onChange={e => setLatInput(e.target.value)} className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
                </div>
                <div>
                  <label className="block font-bold text-forest mb-1">Longitude (°) *</label>
                  <input required type="number" step="0.0001" value={lonInput} onChange={e => setLonInput(e.target.value)} className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block font-bold text-forest mb-1">Weather Dataset Type *</label>
                  <select
                    value={fetchMode}
                    onChange={e => setFetchMode(e.target.value as 'live' | 'historical')}
                    className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5] font-semibold"
                  >
                    <option value="live">Live Weather (Current 24h Forecast)</option>
                    <option value="historical">Historical Observations (ERA5 Reanalysis Archive)</option>
                  </select>
                </div>

                {fetchMode === 'historical' && (
                  <div>
                    <label className="block font-bold text-forest mb-1">Historical Observation Date *</label>
                    <input
                      required
                      type="date"
                      value={histDate}
                      onChange={e => setHistDate(e.target.value)}
                      className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]"
                    />
                  </div>
                )}
              </div>

              <div className="flex justify-end">
                <button disabled={isLoading} type="submit" className="px-5 py-2.5 rounded-xl bg-forest text-white font-bold hover:bg-teal-dark disabled:opacity-50">
                  {isLoading ? 'Retrieving Meteorological Data...' : 'Fetch & Apply Verified Weather'}
                </button>
              </div>
            </form>
          )}

          {tab === 'epw' && (
            <div className="space-y-4">
              <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 text-amber-950 space-y-1">
                <p className="font-bold">EnergyPlus EPW Weather Dataset Import</p>
                <p>
                  Download official TMY / ISHRAE2 / IWEC <code>.epw</code> files from{' '}
                  <a href="https://energyplus.net/weather" target="_blank" rel="noreferrer" className="underline font-bold">
                    https://energyplus.net/weather
                  </a>{' '}
                  and upload below. Extracts Dry Bulb Temperature, Relative Humidity, Global Horizontal Solar Radiation, Wind Speed, and Wind Direction.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label className="block font-bold text-forest mb-1">Design Day Extraction Mode</label>
                  <select
                    value={epwMode}
                    onChange={e => setEpwMode(e.target.value as any)}
                    className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5] font-semibold"
                  >
                    <option value="peak_winter">Coldest Day (Peak Winter)</option>
                    <option value="peak_summer">Hottest Day (Peak Summer)</option>
                    <option value="monthly_mean">Monthly Diurnal Mean</option>
                    <option value="specific_date">Specific Month & Day</option>
                  </select>
                </div>

                {(epwMode === 'monthly_mean' || epwMode === 'specific_date') && (
                  <div>
                    <label className="block font-bold text-forest mb-1">Month (1-12)</label>
                    <input type="number" min="1" max="12" value={epwMonth} onChange={e => setEpwMonth(e.target.value)} className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
                  </div>
                )}

                {epwMode === 'specific_date' && (
                  <div>
                    <label className="block font-bold text-forest mb-1">Day (1-31)</label>
                    <input type="number" min="1" max="31" value={epwDay} onChange={e => setEpwDay(e.target.value)} className="w-full border border-[#D5D3C5] rounded-xl px-3 py-2 bg-[#FAF9F5]" />
                  </div>
                )}
              </div>

              <label className="block border-2 border-dashed border-forest/40 hover:border-forest rounded-2xl p-8 text-center cursor-pointer bg-[#FAF9F5] transition-colors">
                <Upload className="w-8 h-8 text-forest mx-auto mb-2" />
                <span className="font-bold text-forest block">
                  {isLoading ? 'Parsing EnergyPlus EPW file...' : 'Click to Upload .epw Weather File'}
                </span>
                <span className="text-[11px] text-gray-500">Standard 8-line header + 8760 hourly rows</span>
                <input type="file" accept=".epw" className="hidden" onChange={handleEpwUpload} disabled={isLoading} />
              </label>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
