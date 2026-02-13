import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import Navbar from './Navbar';
import Footer from './Footer';

// API URL from environment variable
const API_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const FindDonor = () => {
  const [searchData, setSearchData] = useState({ bloodGroup: '', address: '' });
  const [locationStatus, setLocationStatus] = useState('idle');
  const [error, setError] = useState('');
  const [donors, setDonors] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searchPerformed, setSearchPerformed] = useState(false);
  const [showMap, setShowMap] = useState(false);
  const [userLocation, setUserLocation] = useState(null);
  const [mapCenter, setMapCenter] = useState({ lat: 21.1458, lon: 79.0882 });
  const [compatibleGroups, setCompatibleGroups] = useState([]);
  const [selectedDonor, setSelectedDonor] = useState(null);
  const mapRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markersRef = useRef([]);
  const routeControlRef = useRef(null);

  const bloodGroupColors = {
    'A+': '#ef4444', 'A-': '#f87171', 'B+': '#3b82f6', 'B-': '#60a5fa',
    'AB+': '#8b5cf6', 'AB-': '#a78bfa', 'O+': '#10b981', 'O-': '#34d399'
  };

  const statusColors = { available: '#10b981', recently_donated: '#f59e0b', unavailable: '#ef4444' };

  useEffect(() => {
    if (showMap && mapRef.current && !mapInstanceRef.current) {
      loadMapScripts();
    }
    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, [showMap]);

  useEffect(() => {
    if (mapInstanceRef.current && donors.length > 0) {
      addDonorMarkers();
    }
  }, [donors, mapInstanceRef.current]);

  const loadMapScripts = () => {
    if (!document.querySelector('link[href*="leaflet"]')) {
      const link = document.createElement('link');
      link.rel = 'stylesheet';
      link.href = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';
      document.head.appendChild(link);
      const routingCss = document.createElement('link');
      routingCss.rel = 'stylesheet';
      routingCss.href = 'https://unpkg.com/leaflet-routing-machine@3.2.12/dist/leaflet-routing-machine.css';
      document.head.appendChild(routingCss);
    }

    const loadScript = (src) => new Promise(resolve => {
      if (src.includes('leaflet.js') && window.L) return resolve();
      if (src.includes('routing') && window.L && window.L.Routing) return resolve();
      const s = document.createElement('script');
      s.src = src;
      s.onload = resolve;
      document.body.appendChild(s);
    });

    loadScript('https://unpkg.com/leaflet@1.9.4/dist/leaflet.js')
      .then(() => loadScript('https://unpkg.com/leaflet-routing-machine@3.2.12/dist/leaflet-routing-machine.js'))
      .then(() => setTimeout(initMap, 100));
  };

  const initMap = () => {
    if (!mapRef.current || mapInstanceRef.current) return;
    const L = window.L;
    mapInstanceRef.current = L.map(mapRef.current).setView([mapCenter.lat, mapCenter.lon], 13);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap'
    }).addTo(mapInstanceRef.current);

    if (userLocation) {
      const userIcon = L.divIcon({
        html: '<div style="background:#3b82f6;width:20px;height:20px;border-radius:50%;border:3px solid white;box-shadow:0 2px 5px rgba(0,0,0,0.3);"></div>',
        className: 'user-marker', iconSize: [20, 20], iconAnchor: [10, 10]
      });
      L.marker([userLocation.latitude, userLocation.longitude], { icon: userIcon })
        .bindPopup('<b>Your Location</b>').addTo(mapInstanceRef.current);
    }
    addDonorMarkers();
  };

  const addDonorMarkers = () => {
    if (!mapInstanceRef.current || !window.L) return;
    const L = window.L;
    markersRef.current.forEach(m => m.remove());
    markersRef.current = [];

    donors.forEach(donor => {
      if (!donor.latitude || !donor.longitude) return;
      const color = bloodGroupColors[donor.bloodGroup] || '#6b7280';
      const statusColor = statusColors[donor.availability?.status] || '#6b7280';
      
      const icon = L.divIcon({
        html: `<div style="position:relative;">
          <div style="background:${color};width:30px;height:30px;border-radius:50%;border:3px solid white;box-shadow:0 2px 8px rgba(0,0,0,0.3);display:flex;align-items:center;justify-content:center;color:white;font-weight:bold;font-size:10px;">${donor.bloodGroup}</div>
          <div style="position:absolute;bottom:-3px;right:-3px;width:12px;height:12px;border-radius:50%;background:${statusColor};border:2px solid white;"></div>
        </div>`,
        className: 'donor-marker', iconSize: [30, 30], iconAnchor: [15, 15]
      });

      const popupContent = `
        <div style="min-width:200px;">
          <h3 style="margin:0 0 8px 0;font-size:16px;">${donor.name}</h3>
          <div style="display:flex;gap:8px;margin-bottom:8px;">
            <span style="background:${color};color:white;padding:2px 8px;border-radius:4px;font-weight:bold;">${donor.bloodGroup}</span>
            <span style="background:${statusColor};color:white;padding:2px 8px;border-radius:4px;font-size:12px;">${donor.availability?.status || 'unknown'}</span>
          </div>
          <p style="margin:4px 0;font-size:13px;"><b>📍</b> ${donor.distance} km away</p>
          <p style="margin:4px 0;font-size:13px;"><b>🚗</b> ~${donor.eta?.car} min by car</p>
          ${donor.availability?.canDonateIn > 0 ? `<p style="margin:4px 0;font-size:12px;color:orange;"><b>⏳</b> Can donate in ${donor.availability.canDonateIn} days</p>` : ''}
          <div style="margin-top:10px;display:flex;gap:8px;">
            <a href="tel:${donor.mobile}" style="flex:1;text-align:center;background:#10b981;color:white;padding:6px;border-radius:4px;text-decoration:none;">📞 Call</a>
            <button onclick="window.showRoute(${donor.latitude},${donor.longitude})" style="flex:1;background:#3b82f6;color:white;padding:6px;border-radius:4px;border:none;cursor:pointer;">🗺️ Route</button>
          </div>
        </div>
      `;

      const marker = L.marker([donor.latitude, donor.longitude], { icon }).bindPopup(popupContent);
      marker.addTo(mapInstanceRef.current);
      markersRef.current.push(marker);
    });

    window.showRoute = (lat, lng) => {
      if (!userLocation || !window.L.Routing) return;
      if (routeControlRef.current) routeControlRef.current.remove();
      routeControlRef.current = window.L.Routing.control({
        waypoints: [window.L.latLng(userLocation.latitude, userLocation.longitude), window.L.latLng(lat, lng)],
        routeWhileDragging: false,
        showAlternatives: false,
        fitSelectedRoutes: true
      }).addTo(mapInstanceRef.current);
    };
  };

  const getCurrentLocation = () => {
    setLocationStatus('loading');
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const loc = { latitude: pos.coords.latitude, longitude: pos.coords.longitude };
        setUserLocation(loc);
        setMapCenter({ lat: loc.latitude, lon: loc.longitude });
        setLocationStatus('success');
        fetchAddressFromCoords(loc.latitude, loc.longitude);
      },
      () => setLocationStatus('error'),
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const fetchAddressFromCoords = async (lat, lon) => {
    try {
      const res = await fetch(`https://nominatim.openstreetmap.org/reverse?lat=${lat}&lon=${lon}&format=json`);
      const data = await res.json();
      if (data.display_name) setSearchData(prev => ({ ...prev, address: data.display_name }));
    } catch (e) { console.error(e); }
  };

  const geocodeAddress = async (address) => {
    try {
      const res = await fetch(`https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(address)}&format=json&limit=1`);
      const data = await res.json();
      if (data.length > 0) {
        return { latitude: parseFloat(data[0].lat), longitude: parseFloat(data[0].lon) };
      }
    } catch (e) { console.error(e); }
    return null;
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchData.bloodGroup) {
      setError('Please select blood group');
      return;
    }

    setLoading(true);
    setError('');
    setSearchPerformed(true);

    let searchLoc = userLocation;
    if (!searchLoc && searchData.address) {
      searchLoc = await geocodeAddress(searchData.address);
      if (searchLoc) {
        setUserLocation(searchLoc);
        setMapCenter({ lat: searchLoc.latitude, lon: searchLoc.longitude });
      }
    }
    if (!searchLoc) {
      searchLoc = { latitude: 21.1458, longitude: 79.0882 };
    }

    try {
      const res = await axios.get(`${API_URL}/donors/smart-match`, {
        params: {
          recipientBloodGroup: searchData.bloodGroup,
          userLatitude: searchLoc.latitude,
          userLongitude: searchLoc.longitude,
          maxDistanceKm: 50,
          includeUnavailable: true
        }
      });
      setDonors(res.data.donors || []);
      setCompatibleGroups(res.data.compatibleBloodGroups || []);
      setShowMap(true);
    } catch (err) {
      console.error(err);
      setError('Failed to fetch donors');
    }
    setLoading(false);
  };

  return (
    <>
      <Navbar />
      <div className="min-h-screen bg-gradient-to-br from-red-50 to-pink-50 pt-20 pb-10">
        <div className="max-w-7xl mx-auto px-4">
          <div className="text-center mb-8">
            <h1 className="text-4xl font-bold text-gray-800 mb-2">🩸 Smart Donor Finder</h1>
            <p className="text-gray-600">Find compatible blood donors near you with real-time availability</p>
          </div>

          {/* Search Form */}
          <div className="bg-white rounded-2xl shadow-xl p-6 mb-8">
            <form onSubmit={handleSearch} className="space-y-4">
              <div className="grid md:grid-cols-3 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Blood Group Needed</label>
                  <select value={searchData.bloodGroup} onChange={(e) => setSearchData({ ...searchData, bloodGroup: e.target.value })}
                    className="w-full px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-red-500 focus:border-red-500">
                    <option value="">Select Blood Group</option>
                    {['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'].map(bg => (
                      <option key={bg} value={bg}>{bg}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Your Location</label>
                  <div className="flex gap-2">
                    <input type="text" value={searchData.address} onChange={(e) => setSearchData({ ...searchData, address: e.target.value })}
                      placeholder="Enter address or use GPS" className="flex-1 px-4 py-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-red-500" />
                    <button type="button" onClick={getCurrentLocation}
                      className={`px-4 py-3 rounded-lg ${locationStatus === 'success' ? 'bg-green-500' : 'bg-blue-500'} text-white hover:opacity-90`}>
                      {locationStatus === 'loading' ? '...' : '📍'}
                    </button>
                  </div>
                </div>
                <div className="flex items-end">
                  <button type="submit" disabled={loading}
                    className="w-full px-6 py-3 bg-red-600 text-white font-semibold rounded-lg hover:bg-red-700 disabled:opacity-50 transition">
                    {loading ? 'Searching...' : '🔍 Find Donors'}
                  </button>
                </div>
              </div>
            </form>
            {error && <p className="mt-4 text-red-500 text-center">{error}</p>}
          </div>

          {/* Compatible Blood Groups Info */}
          {compatibleGroups.length > 0 && (
            <div className="bg-white rounded-xl shadow-lg p-4 mb-6">
              <h3 className="font-semibold text-gray-700 mb-2">✅ Compatible Blood Types for {searchData.bloodGroup}:</h3>
              <div className="flex flex-wrap gap-2">
                {compatibleGroups.map(bg => (
                  <span key={bg} style={{ backgroundColor: bloodGroupColors[bg] }}
                    className="px-3 py-1 rounded-full text-white text-sm font-bold">{bg}</span>
                ))}
              </div>
              <p className="text-sm text-gray-500 mt-2">
                {searchData.bloodGroup === 'AB+' && '💡 AB+ can receive from all blood types (Universal Recipient)'}
                {compatibleGroups.includes('O-') && searchData.bloodGroup !== 'AB+' && '💡 O- is the universal donor'}
              </p>
            </div>
          )}

          {/* Results */}
          {searchPerformed && (
            <div className="grid lg:grid-cols-2 gap-6">
              {/* Map */}
              <div className="bg-white rounded-2xl shadow-xl overflow-hidden">
                <div className="bg-gradient-to-r from-red-600 to-pink-600 text-white px-6 py-4">
                  <h2 className="text-xl font-bold">📍 Donor Locations</h2>
                  <p className="text-sm opacity-90">{donors.length} compatible donors found</p>
                </div>
                <div ref={mapRef} style={{ height: '500px', width: '100%' }}></div>
                <div className="p-4 bg-gray-50 flex flex-wrap gap-2 text-xs">
                  <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-green-500"></span> Available</span>
                  <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-yellow-500"></span> Recently Donated</span>
                  <span className="flex items-center gap-1"><span className="w-3 h-3 rounded-full bg-red-500"></span> Unavailable</span>
                </div>
              </div>

              {/* Donor List */}
              <div className="bg-white rounded-2xl shadow-xl overflow-hidden">
                <div className="bg-gradient-to-r from-blue-600 to-indigo-600 text-white px-6 py-4">
                  <h2 className="text-xl font-bold">🩸 Donor List</h2>
                  <p className="text-sm opacity-90">Sorted by availability, compatibility & distance</p>
                </div>
                <div className="max-h-[550px] overflow-y-auto">
                  {donors.length === 0 ? (
                    <p className="p-6 text-center text-gray-500">No donors found nearby</p>
                  ) : (
                    donors.map((donor, idx) => (
                      <div key={donor.id || idx} className={`p-4 border-b hover:bg-gray-50 transition ${donor.availability?.status === 'unavailable' ? 'opacity-60' : ''}`}>
                        <div className="flex justify-between items-start">
                          <div className="flex-1">
                            <div className="flex items-center gap-2 mb-1">
                              <h3 className="font-bold text-lg text-gray-800">{donor.name}</h3>
                              {donor.compatibility?.isExactMatch && <span className="text-xs bg-green-100 text-green-800 px-2 py-0.5 rounded">Exact Match</span>}
                              {donor.compatibility?.isUniversalDonor && <span className="text-xs bg-blue-100 text-blue-800 px-2 py-0.5 rounded">Universal</span>}
                            </div>
                            <p className="text-sm text-gray-600">{donor.address}</p>
                            <div className="flex flex-wrap gap-2 mt-2 text-xs text-gray-500">
                              <span>📍 {donor.distance} km</span>
                              <span>🚶 {donor.eta?.walking} min</span>
                              <span>🚗 {donor.eta?.car} min</span>
                            </div>
                            {donor.availability?.canDonateIn > 0 && (
                              <p className="text-xs text-orange-600 mt-1">⏳ Available in {donor.availability.canDonateIn} days</p>
                            )}
                            {donor.prediction?.totalDonations && (
                              <p className="text-xs text-blue-600 mt-1">🎖️ {donor.prediction.totalDonations} donations (avg every {donor.prediction.avgFrequency} days)</p>
                            )}
                          </div>
                          <div className="text-right">
                            <span style={{ backgroundColor: bloodGroupColors[donor.bloodGroup] }}
                              className="inline-block px-3 py-1 rounded-full text-white font-bold text-sm mb-2">{donor.bloodGroup}</span>
                            <div className="flex items-center justify-end gap-1 mb-2">
                              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: statusColors[donor.availability?.status] }}></span>
                              <span className="text-xs capitalize">{donor.availability?.status}</span>
                            </div>
                            <div className="flex gap-2">
                              <a href={`tel:${donor.mobile}`} className="px-3 py-1 bg-green-500 text-white rounded-lg text-sm hover:bg-green-600">📞</a>
                              <a href={`https://wa.me/${donor.whatsapp || donor.mobile}`} target="_blank" rel="noreferrer"
                                className="px-3 py-1 bg-emerald-500 text-white rounded-lg text-sm hover:bg-emerald-600">💬</a>
                            </div>
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
      <Footer />
    </>
  );
};

export default FindDonor;
