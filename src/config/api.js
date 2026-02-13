// API Configuration
// Centralized configuration for backend API endpoints

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8000';

export const API_ENDPOINTS = {
  // Health check
  HEALTH: `${API_BASE_URL}/health`,
  
  // Donor registration (used by BecomeDonor component)
  REGISTER_DONOR: `${API_BASE_URL}/`,
  
  // Donor operations
  DONORS: `${API_BASE_URL}/donors`,
  DONOR_BY_ID: (id) => `${API_BASE_URL}/donors/${id}`,
  
  // Search donors
  SEARCH_DONORS: (bloodGroup, location) => {
    const params = new URLSearchParams();
    params.append('bloodGroup', bloodGroup);
    if (location) {
      params.append('q', location);
    }
    params.append('limit', '50');
    return `${API_BASE_URL}/donors?${params.toString()}`;
  }
};

export default API_BASE_URL;


