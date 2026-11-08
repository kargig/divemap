import { isApplePlatform } from './shareUtils';

/**
 * Returns the platform-appropriate directions URL:
 * - Apple (iOS / macOS): Apple Maps URL (opens Apple Maps app natively)
 * - Android / Others: Google Maps Directions URL
 *
 * @param {object} params
 * @param {number|string} params.latitude - Latitude coordinate
 * @param {number|string} params.longitude - Longitude coordinate
 * @param {string} [params.label] - Optional destination label / site name
 * @returns {string} URL to launch navigation
 */
export function getDirectionsUrl({ latitude, longitude, label = '' }) {
  const lat = parseFloat(latitude);
  const lng = parseFloat(longitude);
  const encodedLabel = encodeURIComponent(label || 'Dive Location');

  if (isApplePlatform()) {
    // https://maps.apple.com opens native Apple Maps on iOS/macOS with turn-by-turn routing
    return `https://maps.apple.com/?daddr=${lat},${lng}&q=${encodedLabel}`;
  }

  // Google Maps Universal Directions URL for Android and desktop
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
}

export default getDirectionsUrl;
