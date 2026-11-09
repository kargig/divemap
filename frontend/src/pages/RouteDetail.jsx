import DOMPurify from 'dompurify';
import L from 'leaflet';
import escape from 'lodash/escape';
import {
  ArrowLeft,
  Edit,
  Trash2,
  Copy,
  Download,
  MapPin,
  Calendar,
  User,
  Route,
  Eye,
  EyeOff,
  Loader2,
  AlertCircle,
  Layers,
} from 'lucide-react';
import 'leaflet/dist/leaflet.css';
import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { toast } from 'react-hot-toast';
import { MapContainer, TileLayer, Marker, Popup, useMap } from 'react-leaflet';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { useNavigate, useParams, useLocation, Link } from 'react-router-dom';

import api from '../api';
import Breadcrumbs from '../components/Breadcrumbs';
import MapLayersPanel from '../components/MapLayersPanel';
import SEO from '../components/SEO';
import ShareButton from '../components/ShareButton';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import { useAuth } from '../contexts/AuthContext';
import { CHART_COLORS, getRouteTypeColor } from '../utils/colorPalette';
import { formatDate } from '../utils/dateHelpers';
import { decodeHtmlEntities } from '../utils/htmlDecode';
import { createDiveSiteIcon } from '../utils/mapPins';
import { MARKER_TYPES } from '../utils/markerTypes';
import { getRouteTypeLabel, calculateRouteBearings, formatBearing } from '../utils/routeUtils';
import { slugify, getDiveSiteSlug } from '../utils/slugify';
import { renderTextWithLinks } from '../utils/textHelpers';
import { isYouTubeUrl, extractYouTubeVideoId, getYouTubeEmbedUrl } from '../utils/youtubeHelpers';

import NotFound from './NotFound';
import UnprocessableEntity from './UnprocessableEntity';

// Fix default marker icons
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon-2x.png',
  iconUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-icon.png',
  shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.7.1/images/marker-shadow.png',
});

// Custom zoom control component for route detail page
const ZoomControl = ({ currentZoom }) => {
  return (
    <div className='absolute top-2 left-12 bg-white rounded px-2 py-1 text-xs font-medium z-10 shadow-sm border border-gray-200'>
      Zoom: {currentZoom.toFixed(1)}
    </div>
  );
};

// Custom zoom tracking component for route detail page
const ZoomTracker = ({ onZoomChange }) => {
  const map = useMap();

  useEffect(() => {
    const handleZoomEnd = () => {
      onZoomChange(map.getZoom());
    };

    map.on('zoomend', handleZoomEnd);

    // Set initial zoom
    onZoomChange(map.getZoom());

    return () => {
      map.off('zoomend', handleZoomEnd);
    };
  }, [map, onZoomChange]);

  return null;
};

// Route layer component that uses useMap hook
const RouteLayer = ({ route, diveSite, showBearings = true }) => {
  const map = useMap();
  const routeLayerRef = useRef();
  const bearingMarkersRef = useRef([]);
  const bearingsDataRef = useRef([]);

  // Function to update bearing markers visibility based on zoom and toggle state
  const updateBearingMarkersVisibility = useCallback(() => {
    const currentZoom = map.getZoom();
    const shouldShow = showBearings && currentZoom >= 16 && currentZoom <= 20;

    bearingMarkersRef.current.forEach(marker => {
      if (shouldShow) {
        if (!map.hasLayer(marker)) {
          map.addLayer(marker);
        }
      } else {
        if (map.hasLayer(marker)) {
          map.removeLayer(marker);
        }
      }
    });
  }, [map, showBearings]);

  // Track if we've set the initial view to prevent resetting zoom on updates
  const hasSetInitialViewRef = useRef(false);
  const lastRouteIdRef = useRef(null);

  useEffect(() => {
    // Reset initial view flag when route changes
    if (route?.id !== lastRouteIdRef.current) {
      hasSetInitialViewRef.current = false;
      lastRouteIdRef.current = route?.id;
    }

    if (!route?.route_data) return;

    // Clear existing route layer and bearing markers
    if (routeLayerRef.current) {
      map.removeLayer(routeLayerRef.current);
    }
    bearingMarkersRef.current.forEach(marker => {
      map.removeLayer(marker);
    });
    bearingMarkersRef.current = [];
    bearingsDataRef.current = [];

    // Create new route layer
    const routeLayer = L.geoJSON(route.route_data, {
      style: feature => {
        const geometry = feature.geometry;

        // For multi-segment routes, use individual segment colors
        // For single-segment routes, use the route type color
        let routeColor;
        if (feature.properties?.color) {
          // Multi-segment route with individual segment colors
          routeColor = feature.properties.color;
        } else if (feature.properties?.segmentType) {
          // Multi-segment route with segment type
          routeColor = getRouteTypeColor(feature.properties.segmentType);
        } else {
          // Single-segment route
          routeColor = getRouteTypeColor(route.route_type);
        }

        if (geometry.type === 'LineString') {
          return {
            color: routeColor,
            weight: 4,
            opacity: 0.8,
          };
        } else if (geometry.type === 'Polygon') {
          return {
            color: routeColor,
            weight: 3,
            opacity: 0.6,
            fillOpacity: 0.2,
          };
        } else if (geometry.type === 'Point') {
          return {
            color: routeColor,
            weight: 2,
            opacity: 0.8,
            fillOpacity: 0.6,
          };
        }

        return {
          color: routeColor,
          weight: 3,
          opacity: 0.8,
        };
      },
      pointToLayer: (feature, latlng) => {
        // Handle custom markers
        if (feature.geometry.type === 'Point') {
          const markerType = feature.properties?.markerType || 'generic';
          const markerConfig = MARKER_TYPES[markerType] || MARKER_TYPES.generic;
          const IconComponent = markerConfig.icon;

          const iconHtml = renderToStaticMarkup(
            <div
              style={{
                backgroundColor: markerConfig.color,
                width: '28px',
                height: '28px',
                borderRadius: '50%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                border: '2px solid white',
                boxShadow: '0 2px 5px rgba(0,0,0,0.3)',
              }}
            >
              <IconComponent size={16} color='white' />
            </div>
          );

          return L.marker(latlng, {
            icon: L.divIcon({
              className: 'custom-div-icon',
              html: iconHtml,
              iconSize: [28, 28],
              iconAnchor: [14, 14],
              popupAnchor: [0, -14],
            }),
          });
        }

        // Fallback for points that are NOT custom markers (though logic above catches all points)
        // For multi-segment routes, use individual segment colors
        // For single-segment routes, use the route type color
        let routeColor;
        if (feature.properties?.color) {
          // Multi-segment route with individual segment colors
          routeColor = feature.properties.color;
        } else if (feature.properties?.segmentType) {
          // Multi-segment route with segment type
          routeColor = getRouteTypeColor(feature.properties.segmentType);
        } else {
          // Single-segment route
          routeColor = getRouteTypeColor(route.route_type);
        }

        return L.circleMarker(latlng, {
          radius: 6,
          fillColor: routeColor,
          color: routeColor,
          weight: 2,
          opacity: 0.8,
          fillOpacity: 0.6,
        });
      },
      onEachFeature: (feature, layer) => {
        // Bind popups to markers
        if (feature.geometry.type === 'Point') {
          const markerType = feature.properties?.markerType || 'generic';
          const markerConfig = MARKER_TYPES[markerType] || MARKER_TYPES.generic;
          const comment = feature.properties?.comment || '';
          const mediaUrl = feature.properties?.mediaUrl;
          const mediaType = feature.properties?.mediaType;

          if (comment || markerConfig.name || mediaUrl) {
            let mediaHtml = '';
            if (mediaUrl) {
              if (mediaType === 'youtube' || isYouTubeUrl(mediaUrl)) {
                const videoId = extractYouTubeVideoId(mediaUrl);
                const embedUrl = videoId ? getYouTubeEmbedUrl(videoId) : mediaUrl;
                mediaHtml = `<div class="mb-2 aspect-video"><iframe src="${embedUrl}" class="w-full h-full" frameborder="0" allowfullscreen></iframe></div>`;
              } else if (mediaType === 'video') {
                mediaHtml = `<div class="mb-2"><video src="${mediaUrl}" controls class="w-full rounded"></video></div>`;
              } else {
                // Photo
                const thumbUrl = feature.properties?.mediaThumbnailUrl || mediaUrl;
                mediaHtml = `<div class="mb-2"><img src="${thumbUrl}" class="w-full rounded" /></div>`;
              }
            }

            const popupContent = `
               <div class="text-sm min-w-[200px]">
                 <div class="font-semibold mb-1">${escape(markerConfig.name)}</div>
                 ${mediaHtml}
                 ${comment ? `<div>${escape(comment)}</div>` : ''}
               </div>
             `;
            layer.bindPopup(
              DOMPurify.sanitize(popupContent, {
                ADD_TAGS: ['iframe'],
                ADD_ATTR: ['allowfullscreen', 'frameborder'],
              })
            );
          }
        }
      },
    });

    // Add route layer to map
    map.addLayer(routeLayer);
    routeLayerRef.current = routeLayer;

    // Calculate bearings and create markers (but don't add to map yet)
    const bearings = calculateRouteBearings(route.route_data);
    bearingsDataRef.current = bearings;

    bearings.forEach(({ position, bearing }) => {
      const bearingLabel = formatBearing(bearing, true);

      // Create a custom icon with bearing text
      const bearingIcon = L.divIcon({
        className: 'bearing-label',
        html: `
          <div style="
            background-color: rgba(255, 255, 255, 0.9);
            border: 2px solid #0072B2;
            border-radius: 4px;
            padding: 2px 6px;
            font-size: 11px;
            font-weight: bold;
            color: #1e40af;
            white-space: nowrap;
            box-shadow: 0 2px 4px rgba(0,0,0,0.3);
            text-align: center;
          ">
            ${bearingLabel}
          </div>
        `,
        iconSize: [60, 20],
        iconAnchor: [30, 10],
      });

      const bearingMarker = L.marker(position, {
        icon: bearingIcon,
        interactive: false,
        zIndexOffset: 500,
      });

      // Store marker but don't add to map yet
      bearingMarkersRef.current.push(bearingMarker);
    });

    // Update visibility based on initial zoom
    updateBearingMarkersVisibility();

    // Center map on dive site only on initial load, not on subsequent updates
    // This ensures the dive site marker is always visible and centered
    if (diveSite?.latitude && diveSite?.longitude && !hasSetInitialViewRef.current) {
      const diveSiteLat = parseFloat(diveSite.latitude);
      const diveSiteLng = parseFloat(diveSite.longitude);
      map.setView([diveSiteLat, diveSiteLng], 17);
      hasSetInitialViewRef.current = true;
    }

    return () => {
      if (routeLayerRef.current) {
        map.removeLayer(routeLayerRef.current);
      }
      bearingMarkersRef.current.forEach(marker => {
        map.removeLayer(marker);
      });
      bearingMarkersRef.current = [];
      bearingsDataRef.current = [];
    };
  }, [map, route, diveSite]);

  // Set up zoom event listener separately to ensure it always uses the latest callback
  useEffect(() => {
    if (!map) return;

    map.on('zoomend', updateBearingMarkersVisibility);

    return () => {
      map.off('zoomend', updateBearingMarkersVisibility);
    };
  }, [map, updateBearingMarkersVisibility]);

  // Update bearing markers visibility when showBearings changes or zoom changes
  useEffect(() => {
    updateBearingMarkersVisibility();
  }, [updateBearingMarkersVisibility]);

  return null; // This component doesn't render anything
};

// Route display component
const RouteDisplay = ({ route, diveSite, showBearings, onToggleBearings }) => {
  const [currentZoom, setCurrentZoom] = useState(17);
  const [showLayers, setShowLayers] = useState(false);
  const [selectedLayer, setSelectedLayer] = useState({
    id: 'satellite',
    name: 'Satellite',
    description: 'Satellite imagery view',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: '&copy; <a href="https://www.esri.com/">Esri</a>',
  });

  return (
    <div className='w-full h-[600px] rounded-lg overflow-hidden border border-gray-200 relative'>
      <MapContainer
        center={[diveSite?.latitude || 0, diveSite?.longitude || 0]}
        zoom={17}
        maxZoom={20}
        className='w-full h-full'
        style={{ height: '100%' }}
      >
        <TileLayer
          attribution={selectedLayer?.attribution || ''}
          url={selectedLayer?.url}
          maxZoom={20}
          maxNativeZoom={selectedLayer?.id === 'satellite' ? 19 : 18}
        />

        {/* Dive site marker */}
        {diveSite && (
          <Marker
            position={[diveSite.latitude, diveSite.longitude]}
            icon={createDiveSiteIcon()}
            zIndexOffset={1000}
          >
            <Popup>
              <div className='text-center'>
                <h3 className='font-semibold text-gray-800 dark:text-slate-100'>{diveSite.name}</h3>
                <p className='text-sm text-gray-600 dark:text-slate-400 mt-1'>Dive Site</p>
              </div>
            </Popup>
          </Marker>
        )}

        {/* Route layer component */}
        <RouteLayer route={route} diveSite={diveSite} showBearings={showBearings} />
        <ZoomTracker onZoomChange={setCurrentZoom} />
      </MapContainer>
      <ZoomControl currentZoom={currentZoom} />
      {/* Map Control Buttons */}
      <div className='absolute top-2 right-2 z-[1000] flex gap-2 pointer-events-none'>
        {/* Map Layers Toggle Button */}
        <button
          onClick={e => {
            e.preventDefault();
            e.stopPropagation();
            setShowLayers(!showLayers);
          }}
          onMouseDown={e => {
            e.preventDefault();
            e.stopPropagation();
          }}
          className='bg-white rounded px-3 py-1.5 text-xs font-medium shadow-sm border border-gray-200 hover:bg-gray-50 transition-colors flex items-center gap-1.5 pointer-events-auto'
          title='Map layers'
        >
          <Layers className='w-3.5 h-3.5' />
          <span>Layers</span>
        </button>
        {/* Bearing Toggle Button */}
        <button
          onClick={e => {
            e.preventDefault();
            e.stopPropagation();
            onToggleBearings();
          }}
          onMouseDown={e => {
            e.preventDefault();
            e.stopPropagation();
          }}
          className='bg-white rounded px-3 py-1.5 text-xs font-medium shadow-sm border border-gray-200 hover:bg-gray-50 transition-colors flex items-center gap-1.5 pointer-events-auto'
          title={showBearings ? 'Hide bearing icons' : 'Show bearing icons'}
        >
          {showBearings ? (
            <>
              <Eye className='w-3.5 h-3.5' />
              <span>Bearings</span>
            </>
          ) : (
            <>
              <EyeOff className='w-3.5 h-3.5' />
              <span>Bearings</span>
            </>
          )}
        </button>
      </div>
      {/* Map Layers Panel */}
      <MapLayersPanel
        isOpen={showLayers}
        onClose={() => setShowLayers(false)}
        selectedLayer={selectedLayer}
        onLayerChange={layer => {
          setSelectedLayer(layer);
          setShowLayers(false);
        }}
      />
    </div>
  );
};

const RouteDetail = () => {
  const { diveSiteId: paramDiveSiteId, routeId: paramRouteId, id, slug } = useParams();
  const routeId = paramRouteId || id;
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [showExportModal, setShowExportModal] = useState(false);
  const [exportFormats, setExportFormats] = useState([]);
  const [showBearings, setShowBearings] = useState(false);

  // Intelligent back navigation
  const handleBack = () => {
    if (location.state?.from) {
      navigate(location.state.from);
    } else {
      // Default to dive routes listing if no previous state is found
      navigate('/dive-routes');
    }
  };

  // Fetch route details
  const {
    data: route,
    isLoading,
    error,
  } = useQuery(['route', routeId], () => api.get(`/api/v1/dive-routes/${routeId}`), {
    select: response => response.data,
    enabled: !!routeId,
  });

  const diveSiteId = paramDiveSiteId || route?.dive_site_id;

  // Redirect to canonical URL with slug
  useEffect(() => {
    if (route && route.name) {
      const expectedSlug = slugify(route.name);
      if (!slug || slug !== expectedSlug) {
        navigate(`/dive-routes/${routeId}/${expectedSlug}${location.search}`, {
          replace: true,
        });
      }
    }
  }, [route, routeId, slug, navigate, location.search]);

  // Fetch dive site details
  const { data: diveSite } = useQuery(
    ['dive-site', diveSiteId],
    () => api.get(`/api/v1/dive-sites/${diveSiteId}`),
    {
      select: response => response.data,
      enabled: !!diveSiteId,
    }
  );

  const getMetaDescription = () => {
    if (!route) return '';

    let desc = `Dive route: ${route.name}`;

    if (diveSite) {
      desc += ` at ${diveSite.name}`;
    }

    if (route.creator?.username) {
      desc += `. Created by ${route.creator.username}`;
    }

    if (route.description) {
      desc += `. ${decodeHtmlEntities(route.description).substring(0, 100)}`;
    }

    return desc;
  };

  const getSchema = () => {
    if (!route) return null;

    const itemListElement = [
      {
        '@type': 'ListItem',
        position: 1,
        name: 'Home',
        item: window.location.origin,
      },
    ];

    let currentPosition = 2;

    if (diveSite) {
      itemListElement.push({
        '@type': 'ListItem',
        position: currentPosition++,
        name: 'Dive Sites',
        item: `${window.location.origin}/dive-sites`,
      });
      itemListElement.push({
        '@type': 'ListItem',
        position: currentPosition++,
        name: diveSite.name,
        item: `${window.location.origin}/dive-sites/${diveSite.id}/${getDiveSiteSlug(diveSite)}`,
      });
    } else {
      itemListElement.push({
        '@type': 'ListItem',
        position: currentPosition++,
        name: 'Dive Routes',
        item: `${window.location.origin}/dive-routes`,
      });
    }

    itemListElement.push({
      '@type': 'ListItem',
      position: currentPosition,
      name: route.name,
      item: window.location.href,
    });

    const schema = {
      '@context': 'https://schema.org',
      '@type': ['CreativeWork', 'Map'],
      name: route.name,
      description: route.description ? decodeHtmlEntities(route.description) : getMetaDescription(),
      author: {
        '@type': 'Person',
        name: route.creator?.username || 'Unknown',
      },
      dateCreated: route.created_at,
      dateModified: route.updated_at,
      breadcrumb: {
        '@type': 'BreadcrumbList',
        itemListElement: itemListElement,
      },
    };

    if (diveSite) {
      schema.about = {
        '@type': 'Place',
        name: diveSite.name,
        geo: {
          '@type': 'GeoCoordinates',
          latitude: diveSite.latitude,
          longitude: diveSite.longitude,
        },
      };
    }

    return schema;
  };

  // Fetch route analytics
  const { data: analytics } = useQuery(
    ['route-analytics', routeId],
    () => api.get(`/api/v1/dive-routes/${routeId}/community-stats`),
    {
      select: response => response.data,
      enabled: !!routeId,
    }
  );

  // Calculate route statistics (markers and segments)
  const routeStats = useMemo(() => {
    if (!route?.route_data?.features) return { markers: 0, segments: 0 };

    let markers = 0;
    let segments = 0;

    route.route_data.features.forEach(feature => {
      const type = feature.geometry?.type;
      if (type === 'Point') {
        markers++;
      } else if (
        type === 'LineString' ||
        type === 'Polygon' ||
        type === 'MultiLineString' ||
        type === 'MultiPolygon'
      ) {
        segments++;
      }
    });

    return { markers, segments };
  }, [route?.route_data]);

  // Fetch export formats
  useEffect(() => {
    api
      .get('/api/v1/dive-routes/export-formats')
      .then(response => setExportFormats(response.data))
      .catch(() => setExportFormats([]));
  }, []);

  // Delete route mutation
  const deleteRouteMutation = useMutation(
    async () => {
      // First check if route can be deleted
      const deletionCheck = await api.get(`/api/v1/dive-routes/${routeId}/deletion-check`);

      if (!deletionCheck.data.can_delete) {
        throw new Error(deletionCheck.data.reason);
      }

      // Perform soft delete (hide route)
      return api.post(`/api/v1/dive-routes/${routeId}/hide`);
    },
    {
      onSuccess: () => {
        toast.success('Route hidden successfully');
        queryClient.invalidateQueries(['dive-site-routes', diveSiteId]);
        queryClient.invalidateQueries(['dive-routes']);
        navigate(`/dive-sites/${diveSiteId}`);
      },
      onError: error => {
        console.error('Error deleting route:', error);
        toast.error(error.response?.data?.detail || error.message || 'Failed to delete route');
        setShowDeleteConfirm(false);
      },
    }
  );

  // Copy route mutation using new backend endpoint
  const copyRouteMutation = useMutation(
    async newName => {
      return api.post(
        `/api/v1/dive-routes/${routeId}/copy?new_name=${encodeURIComponent(newName)}`
      );
    },
    {
      onSuccess: data => {
        toast.success(`Route copied successfully! New route ID: ${data.new_route_id}`);
        queryClient.invalidateQueries(['dive-site-routes', diveSiteId]);
        queryClient.invalidateQueries(['dive-routes']);
      },
      onError: error => {
        console.error('Error copying route:', error);
        toast.error(error.response?.data?.detail || 'Failed to copy route');
      },
    }
  );

  const handleEditRoute = () => {
    navigate(`/dive-routes/${routeId}/draw`);
  };

  const handleCopyRoute = () => {
    const newName = window.prompt('Enter name for copied route:', `${route.name} (Copy)`);
    if (newName) {
      copyRouteMutation.mutate(newName);
    }
  };

  // Share functionality is now handled by ShareButton component
  // Keeping this function for backward compatibility if needed elsewhere
  const handleShareRoute = async () => {
    // This is now handled by ShareButton component
  };

  const handleExportRoute = async format => {
    try {
      const response = await api.get(`/api/v1/dive-routes/${routeId}/export/${format}`, {
        responseType: 'blob',
      });

      // Create download link
      const url = window.URL.createObjectURL(new window.Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${route.name.replace(' ', '_')}.${format}`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);

      toast.success(`${format.toUpperCase()} file downloaded successfully!`);
      setShowExportModal(false);
    } catch (error) {
      toast.error('Failed to export route');
    }
  };

  // Track route view
  useEffect(() => {
    if (route) {
      api.post(`/api/v1/dive-routes/${routeId}/view`).catch(() => {
        // Silently fail if tracking fails
      });
    }
  }, [route, routeId]);

  const handleDeleteRoute = () => {
    deleteRouteMutation.mutate();
  };

  const getRouteTypeIcon = routeType => {
    switch (routeType) {
      case 'walk':
        return <MapPin className='w-5 h-5' />;
      case 'swim':
        return <MapPin className='w-5 h-5' />;
      case 'scuba':
        return <MapPin className='w-5 h-5' />;
      case 'line':
        return <Route className='w-5 h-5' />;
      default:
        return <Route className='w-5 h-5' />;
    }
  };

  if (isLoading) {
    return (
      <div className='min-h-screen bg-gray-50 flex items-center justify-center'>
        <div className='text-center'>
          <Loader2 className='w-8 h-8 animate-spin text-blue-600 mx-auto mb-4' />
          <p className='text-gray-600'>Loading route...</p>
        </div>
      </div>
    );
  }

  if (error) {
    if (error.response?.status === 404) {
      return <NotFound />;
    }

    if (error.response?.status === 422) {
      return <UnprocessableEntity />;
    }

    return (
      <div className='min-h-screen bg-gray-50 flex items-center justify-center'>
        <div className='text-center'>
          <AlertCircle className='w-8 h-8 text-red-600 mx-auto mb-4' />
          <p className='text-red-600 mb-4'>Failed to load route</p>
          <button
            onClick={() => navigate(`/dive-sites/${diveSiteId}`)}
            className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700'
          >
            Back to Dive Site
          </button>
        </div>
      </div>
    );
  }

  // Only show "Route not found" if we're not loading and there's no error but no route data
  if (!isLoading && !error && !route) {
    return (
      <div className='min-h-screen bg-gray-50 flex items-center justify-center'>
        <div className='text-center'>
          <p className='text-gray-600 mb-4'>Route not found</p>
          <button
            onClick={() => navigate(`/dive-sites/${diveSiteId}`)}
            className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700'
          >
            Back to Dive Site
          </button>
        </div>
      </div>
    );
  }

  const canEdit = user && (route.created_by === user.id || user.is_admin);

  return (
    <div className='min-h-screen bg-gray-50 dark:bg-slate-900'>
      {route && (
        <SEO
          title={`Route: ${route.name} - ${diveSite?.name || 'Dive Site'}`}
          description={getMetaDescription()}
          type='article'
          siteName='Divemap'
          author={route.creator?.username}
          publishedTime={route.created_at}
          modifiedTime={route.updated_at}
          schema={getSchema()}
        />
      )}
      <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-3 sm:py-6 lg:py-8'>
        {/* Breadcrumbs */}
        <Breadcrumbs
          items={
            diveSite
              ? [
                  { label: 'Dive Sites', to: '/dive-sites' },
                  {
                    label: diveSite.name,
                    to: `/dive-sites/${diveSite.id}/${getDiveSiteSlug(diveSite)}`,
                  },
                  { label: route?.name || 'Dive Route' },
                ]
              : [
                  { label: 'Dive Routes', to: '/dive-routes' },
                  { label: route?.name || 'Dive Route' },
                ]
          }
        />

        {/* Archived Site Banner */}
        {diveSite?.deleted_at && (
          <div className='bg-yellow-50 border-l-4 border-yellow-400 p-4 mb-6 mt-4'>
            <div className='flex items-center'>
              <div className='flex-shrink-0'>
                <AlertCircle className='h-5 w-5 text-yellow-500' />
              </div>
              <div className='ml-3'>
                <p className='text-sm text-yellow-800'>
                  <strong>Warning:</strong> This route belongs to an archived dive site and is
                  currently hidden from the public.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Header */}
        <div className='bg-white dark:bg-slate-800 rounded-lg shadow-sm border border-gray-100 dark:border-slate-700 p-6 mb-6'>
          <div className='flex flex-col sm:flex-row sm:items-center justify-between mb-4 gap-4'>
            <div className='flex items-center gap-1.5 sm:gap-4 w-full'>
              <button
                onClick={handleBack}
                className='text-gray-500 dark:text-slate-400 hover:text-gray-800 dark:hover:text-slate-200 p-1 rounded-full hover:bg-gray-100 dark:hover:bg-slate-700 transition-colors flex-shrink-0'
                title='Go back'
              >
                <ArrowLeft className='w-4 h-4 sm:w-6 sm:h-6' />
              </button>
              <div className='min-w-0 flex-1'>
                <div className='flex items-center gap-2 mb-2'>
                  {getRouteTypeIcon(route.route_type)}
                  <h1 className='text-2xl sm:text-3xl lg:text-4xl font-display font-bold text-gray-900 dark:text-slate-100 break-words leading-tight'>
                    {route.name}
                  </h1>
                  <span className='ml-2 inline-flex items-center px-2 py-0.5 rounded-full text-xs font-bold bg-blue-100 text-blue-800 align-middle uppercase tracking-tighter'>
                    {getRouteTypeLabel(route.route_type, null, route.route_data)}
                  </span>
                </div>
                <div className='flex flex-wrap items-center gap-x-4 gap-y-1'>
                  <p className='text-sm text-gray-600 dark:text-slate-400 flex items-center gap-1'>
                    <span className='leading-tight mt-1'>Route for</span>
                    <Link
                      to={
                        diveSite && getDiveSiteSlug(diveSite)
                          ? `/dive-sites/${diveSite.id}/${getDiveSiteSlug(diveSite)}`
                          : `/dive-sites/${diveSiteId}`
                      }
                      className='text-blue-600 dark:text-blue-400 hover:underline font-medium flex items-center'
                    >
                      <span className='leading-tight mt-1'>
                        {diveSite?.name || 'Unknown Dive Site'}
                      </span>
                    </Link>
                  </p>
                  <Link
                    to='/dive-routes'
                    className='text-sm text-gray-500 dark:text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 flex items-center gap-1 transition-colors'
                  >
                    <Route size={14} />
                    <span>Back to all routes</span>
                  </Link>
                </div>
              </div>
            </div>

            <div className='flex gap-2 flex-wrap'>
              {/* Share button - available for all users (authenticated and unauthenticated) */}
              {route && (
                <ShareButton
                  entityType='route'
                  entityData={{
                    ...route,
                    dive_site_id: diveSiteId,
                    dive_site: diveSite,
                  }}
                  className='flex items-center'
                />
              )}

              {/* Actions that require authentication */}
              {user && (
                <>
                  <Button
                    onClick={handleCopyRoute}
                    disabled={copyRouteMutation.isLoading}
                    variant='secondary'
                    icon={<Copy className='w-4 h-4' />}
                  >
                    Copy
                  </Button>

                  <Button
                    onClick={() => setShowExportModal(true)}
                    variant='secondary'
                    icon={<Download className='w-4 h-4' />}
                  >
                    Export
                  </Button>

                  {canEdit && (
                    <>
                      <Button
                        onClick={handleEditRoute}
                        variant='primary'
                        icon={<Edit className='w-4 h-4' />}
                      >
                        Edit
                      </Button>

                      <Button
                        onClick={() => setShowDeleteConfirm(true)}
                        variant='danger'
                        icon={<Trash2 className='w-4 h-4' />}
                      >
                        Delete
                      </Button>
                    </>
                  )}
                </>
              )}
            </div>
          </div>

          {/* Route Info */}
          <div className='grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-4 border-t border-gray-200 dark:border-slate-700'>
            <div className='flex items-center text-sm text-gray-600 dark:text-slate-300'>
              <User className='w-4 h-4 mr-2' />
              <span>Created by {route.creator?.username || 'Unknown'}</span>
            </div>
            <div className='flex items-center text-sm text-gray-600 dark:text-slate-300'>
              <Calendar className='w-4 h-4 mr-2' />
              <span>Created: {formatDate(route.created_at)}</span>
            </div>
            <div className='flex items-center text-sm text-gray-600 dark:text-slate-300'>
              <Calendar className='w-4 h-4 mr-2' />
              <span>Updated: {formatDate(route.updated_at)}</span>
            </div>
            <div className='flex items-center text-sm text-gray-600 dark:text-slate-300'>
              <MapPin className='w-4 h-4 mr-2' />
              <span>
                {diveSite?.region}, {diveSite?.country}
              </span>
            </div>
          </div>
        </div>

        {/* Route Description */}
        {route.description && (
          <div className='bg-white dark:bg-slate-800 rounded-lg shadow-sm border border-gray-100 dark:border-slate-700 p-6 mb-6'>
            <h2 className='text-lg font-semibold text-gray-900 dark:text-slate-100 mb-3'>
              Description
            </h2>
            <p className='text-gray-700 dark:text-slate-300 whitespace-pre-wrap'>
              {renderTextWithLinks(decodeHtmlEntities(route.description), {
                shorten: false,
                isUGC: true,
              })}
            </p>
          </div>
        )}

        {/* Route Statistics */}
        {analytics && (
          <div className='bg-white dark:bg-slate-800 rounded-lg shadow-sm border border-gray-100 dark:border-slate-700 p-6 mb-6'>
            <h2 className='text-base font-semibold text-gray-900 dark:text-slate-100 mb-3'>
              Statistics
            </h2>
            <div className='flex flex-col lg:flex-row gap-6'>
              {/* Community Stats Group */}
              <div className='flex-1'>
                <h3 className='text-xs font-medium text-gray-500 dark:text-slate-400 uppercase tracking-wider mb-2'>
                  Usage
                </h3>
                <div className='grid grid-cols-3 gap-4 text-sm'>
                  <div className='text-center p-2 bg-gray-50 dark:bg-slate-700/60 rounded-lg border border-transparent dark:border-slate-700'>
                    <div className='text-xl font-bold text-blue-600 dark:text-blue-400'>
                      {analytics.community_stats?.total_dives_using_route || 0}
                    </div>
                    <div className='text-gray-600 dark:text-slate-200'>Total Dives</div>
                  </div>
                  <div className='text-center p-2 bg-gray-50 dark:bg-slate-700/60 rounded-lg border border-transparent dark:border-slate-700'>
                    <div className='text-xl font-bold text-green-600 dark:text-emerald-400'>
                      {analytics.community_stats?.unique_users_used_route || 0}
                    </div>
                    <div className='text-gray-600 dark:text-slate-200'>Unique Users</div>
                  </div>
                  <div className='text-center p-2 bg-gray-50 dark:bg-slate-700/60 rounded-lg border border-transparent dark:border-slate-700'>
                    <div className='text-xl font-bold text-orange-600 dark:text-amber-400'>
                      {analytics.community_stats?.recent_dives_7_days || 0}
                    </div>
                    <div className='text-gray-600 dark:text-slate-200'>Recent (7d)</div>
                  </div>
                </div>
              </div>

              {/* Separator for mobile/desktop */}
              <div className='hidden lg:block w-px bg-gray-200 dark:bg-slate-700'></div>

              {/* Route Elements Group */}
              <div className='flex-1 lg:flex-none lg:w-1/3'>
                <h3 className='text-xs font-medium text-gray-500 dark:text-slate-400 uppercase tracking-wider mb-2'>
                  Composition
                </h3>
                <div className='grid grid-cols-2 gap-4 text-sm'>
                  <div className='text-center p-2 bg-gray-50 dark:bg-slate-700/60 rounded-lg border border-transparent dark:border-slate-700'>
                    <div className='text-xl font-bold text-purple-600 dark:text-purple-400'>
                      {routeStats.segments}
                    </div>
                    <div className='text-gray-600 dark:text-slate-200'>Segments</div>
                  </div>
                  <div className='text-center p-2 bg-gray-50 dark:bg-slate-700/60 rounded-lg border border-transparent dark:border-slate-700'>
                    <div className='text-xl font-bold text-indigo-600 dark:text-indigo-400'>
                      {routeStats.markers}
                    </div>
                    <div className='text-gray-600 dark:text-slate-200'>Markers</div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Route Map */}
        <div className='bg-white dark:bg-slate-800 rounded-lg shadow-sm border border-gray-100 dark:border-slate-700 p-6 mb-6'>
          <div className='flex flex-col sm:flex-row sm:items-center justify-between mb-4 gap-4'>
            <h2 className='text-lg font-semibold text-gray-900 dark:text-slate-100'>Route Map</h2>

            {/* Color Legend for Multi-Segment Routes */}
            {route.route_data?.type === 'FeatureCollection' &&
              route.route_data?.features &&
              route.route_data?.features.length > 0 &&
              route.route_data?.features.some(
                feature =>
                  feature.properties &&
                  feature.properties.segmentType &&
                  ['walk', 'swim', 'scuba'].includes(feature.properties.segmentType)
              ) && (
                <div className='flex flex-wrap gap-3 text-sm'>
                  <div className='flex items-center gap-2'>
                    <div
                      className='w-4 h-4 rounded border border-gray-300 dark:border-slate-600'
                      style={{ backgroundColor: getRouteTypeColor('walk') }}
                    ></div>
                    <span className='text-gray-700 dark:text-slate-200'>Walk</span>
                  </div>
                  <div className='flex items-center gap-2'>
                    <div
                      className='w-4 h-4 rounded border border-gray-300 dark:border-slate-600'
                      style={{ backgroundColor: getRouteTypeColor('swim') }}
                    ></div>
                    <span className='text-gray-700 dark:text-slate-200'>Swim</span>
                  </div>
                  <div className='flex items-center gap-2'>
                    <div
                      className='w-4 h-4 rounded border border-gray-300 dark:border-slate-600'
                      style={{ backgroundColor: getRouteTypeColor('scuba') }}
                    ></div>
                    <span className='text-gray-700 dark:text-slate-200'>Scuba</span>
                  </div>
                </div>
              )}
          </div>
          <RouteDisplay
            route={route}
            diveSite={diveSite}
            showBearings={showBearings}
            onToggleBearings={() => setShowBearings(!showBearings)}
          />
        </div>
      </div>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={showDeleteConfirm}
        onClose={() => setShowDeleteConfirm(false)}
        title='Delete Route'
        className='max-w-md'
      >
        <div className='flex items-start mb-4'>
          <AlertCircle className='w-6 h-6 text-red-600 mr-3 mt-0.5' />
          <p className='text-gray-600 dark:text-slate-300'>
            Are you sure you want to hide this route? This action can be undone by restoring the
            route later.
          </p>
        </div>

        <div className='flex justify-end gap-3'>
          <button
            onClick={() => setShowDeleteConfirm(false)}
            className='px-4 py-2 text-gray-700 dark:text-slate-200 bg-gray-100 dark:bg-slate-700 hover:bg-gray-200 dark:hover:bg-slate-600 rounded-md transition-colors'
          >
            Cancel
          </button>
          <button
            onClick={handleDeleteRoute}
            disabled={deleteRouteMutation.isLoading}
            className='px-4 py-2 bg-red-600 text-white hover:bg-red-700 rounded-md transition-colors disabled:opacity-50 flex items-center'
          >
            {deleteRouteMutation.isLoading ? (
              <>
                <Loader2 className='w-4 h-4 mr-2 animate-spin' />
                Deleting...
              </>
            ) : (
              'Hide Route'
            )}
          </button>
        </div>
      </Modal>

      {/* Export Modal */}
      <Modal
        isOpen={showExportModal}
        onClose={() => setShowExportModal(false)}
        title='Export Route'
        className='max-w-md'
      >
        <p className='text-gray-600 dark:text-slate-300 mb-4'>
          Choose a format to download your route:
        </p>

        <div className='space-y-2'>
          {exportFormats.map(format => (
            <button
              key={format.format}
              onClick={() => handleExportRoute(format.format)}
              className='w-full text-left p-3 border border-gray-200 dark:border-slate-700 rounded hover:bg-gray-50 dark:hover:bg-slate-700 transition-colors'
            >
              <div className='font-medium text-gray-900 dark:text-slate-100'>{format.name}</div>
              <div className='text-sm text-gray-600 dark:text-slate-400'>{format.description}</div>
            </button>
          ))}
        </div>

        <div className='flex justify-end mt-6'>
          <button
            onClick={() => setShowExportModal(false)}
            className='px-4 py-2 text-gray-700 dark:text-slate-200 bg-gray-100 dark:bg-slate-700 hover:bg-gray-200 dark:hover:bg-slate-600 rounded-md transition-colors'
          >
            Cancel
          </button>
        </div>
      </Modal>
    </div>
  );
};

// Helper functions for route type display
const getRouteTypeIcon = routeType => {
  switch (routeType) {
    case 'walk':
      return <Route className='w-5 h-5 text-green-600' />;
    case 'swim':
      return <Route className='w-5 h-5 text-blue-600' />;
    case 'scuba':
      return <Route className='w-5 h-5 text-orange-600' />;
    case 'line':
      return <Route className='w-5 h-5 text-purple-600' />;
    default:
      return <Route className='w-5 h-5 text-gray-600' />;
  }
};

export default RouteDetail;
