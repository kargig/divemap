import { ArrowLeft, Save, RotateCcw, Loader2 } from 'lucide-react';
import { useState, useEffect, useCallback } from 'react';
import { toast } from 'react-hot-toast';
import { useMutation, useQuery, useQueryClient } from 'react-query';
import { useNavigate, useParams } from 'react-router-dom';

import api from '../api';
import RouteCanvas from '../components/RouteCanvas';
import SEO from '../components/SEO';
import Button from '../components/ui/Button';
import { useAuth } from '../contexts/AuthContext';
import { decodeHtmlEntities } from '../utils/htmlDecode';
import { slugify } from '../utils/slugify';

const DiveRouteDrawing = () => {
  const { diveSiteId: urlSiteId, id } = useParams();
  const navigate = useNavigate();

  // Handle both /dive-routes/:id/draw (id) and /dive-sites/:diveSiteId/dive-route (urlSiteId)
  const editRouteId = id;
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const isEditing = !!editRouteId;

  const [routeName, setRouteName] = useState('');
  const [routeDescription, setRouteDescription] = useState('');
  const [routeType, setRouteType] = useState('scuba'); // Default to scuba
  const [routeData, setRouteData] = useState(null);

  const [isSaving, setIsSaving] = useState(false);

  // Function to auto-detect drawing type from GeoJSON geometry
  const detectDrawingType = geoJsonData => {
    if (!geoJsonData || !geoJsonData.features || geoJsonData.features.length === 0) {
      return 'line'; // Default fallback
    }

    const geometryTypes = geoJsonData.features
      .map(feature => feature.geometry?.type)
      .filter(Boolean);

    // If all features are the same type, use that type
    const uniqueTypes = [...new Set(geometryTypes)];
    if (uniqueTypes.length === 1) {
      switch (uniqueTypes[0]) {
        case 'LineString':
        case 'MultiLineString':
          return 'line';
        case 'Polygon':
        case 'MultiPolygon':
          return 'polygon';
        case 'Point':
        case 'MultiPoint':
          return 'waypoint';
        default:
          return 'line';
      }
    }

    // If mixed types, determine the primary type
    const typeCounts = geometryTypes.reduce((acc, type) => {
      acc[type] = (acc[type] || 0) + 1;
      return acc;
    }, {});

    // Return the most common type, defaulting to line
    const mostCommonType = Object.keys(typeCounts).reduce((a, b) =>
      typeCounts[a] > typeCounts[b] ? a : b
    );

    switch (mostCommonType) {
      case 'LineString':
      case 'MultiLineString':
        return 'line';
      case 'Polygon':
      case 'MultiPolygon':
        return 'polygon';
      case 'Point':
      case 'MultiPoint':
        return 'waypoint';
      default:
        return 'line';
    }
  };

  // Fetch route data for editing
  const { data: existingRoute, isLoading: routeLoading } = useQuery(
    ['route', editRouteId],
    () => api.get(`/api/v1/dive-routes/${editRouteId}`).then(res => res.data),
    {
      enabled: !!editRouteId,
    }
  );

  // Determine which dive site ID to use
  const diveSiteId = urlSiteId || existingRoute?.dive_site_id;

  // Fetch dive site data
  const {
    data: diveSite,
    isLoading,
    error: diveSiteError,
  } = useQuery(
    ['dive-site', diveSiteId],
    () => api.get(`/api/v1/dive-sites/${diveSiteId}`).then(res => res.data),
    {
      enabled: !!diveSiteId,
    }
  );

  // Detect existing route and set appropriate data
  useEffect(() => {
    if (existingRoute?.route_data) {
      const routeData = existingRoute.route_data;

      // Populate form fields
      setRouteName(existingRoute.name || '');
      setRouteDescription(
        existingRoute.description ? decodeHtmlEntities(existingRoute.description) : ''
      );
      setRouteType(existingRoute.route_type || 'scuba');

      // Set the route data for editing
      setRouteData(routeData);
    }
  }, [existingRoute]);

  // Route creation mutation
  const createRouteMutation = useMutation(
    async routeData => {
      const response = await api.post('/api/v1/dive-routes/', {
        dive_site_id: parseInt(diveSiteId),
        name: routeData.name,
        description: routeData.description,
        route_data: routeData.route_data,
        route_type: routeData.route_type,
        // drawing_type will be auto-detected by backend
      });

      return response.data;
    },
    {
      onSuccess: async data => {
        toast.success('Route saved successfully!');

        // Refetch dive site data to ensure it's available before navigation
        await queryClient.refetchQueries(['dive-site', diveSiteId]);

        // Invalidate related queries to ensure consistency
        queryClient.invalidateQueries(['dive-routes']);
        queryClient.invalidateQueries(['dive-site-routes', diveSiteId]);

        navigate(`/dive-sites/${diveSiteId}`);
      },
      onError: error => {
        console.error('Error creating route:', error);

        // Handle different types of error responses
        let errorMessage = 'Failed to save route';

        if (error.response?.data?.detail) {
          const detail = error.response.data.detail;

          // If detail is an array (Pydantic validation errors), extract the first error message
          if (Array.isArray(detail)) {
            errorMessage = detail[0]?.msg || detail[0]?.message || 'Validation error';
          }
          // If detail is a string, use it directly
          else if (typeof detail === 'string') {
            errorMessage = detail;
          }
          // If detail is an object, try to extract a meaningful message
          else if (typeof detail === 'object') {
            errorMessage = detail.msg || detail.message || 'Validation error';
          }
        }

        toast.error(errorMessage);
      },
    }
  );

  // Route update mutation
  const updateRouteMutation = useMutation(
    async routeData => {
      const response = await api.put(`/api/v1/dive-routes/${editRouteId}`, {
        name: routeData.name,
        description: routeData.description,
        route_data: routeData.route_data,
        route_type: routeData.route_type,
      });

      return response.data;
    },
    {
      onSuccess: data => {
        toast.success('Route updated successfully!');

        // Immediately update the cache with the new route data to prevent race condition
        queryClient.setQueryData(['route', editRouteId], data);

        // Invalidate related queries to ensure consistency
        queryClient.invalidateQueries(['dive-site', diveSiteId]);
        queryClient.invalidateQueries(['dive-routes']);
        queryClient.invalidateQueries(['dive-site-routes', diveSiteId]);

        const routeSlug = slugify(data?.name || routeName);
        navigate(
          routeSlug ? `/dive-routes/${editRouteId}/${routeSlug}` : `/dive-routes/${editRouteId}`
        );
      },
      onError: error => {
        console.error('Error updating route:', error);

        // Handle different types of error responses
        let errorMessage = 'Failed to update route';

        if (error.response?.data?.detail) {
          const detail = error.response.data.detail;

          // If detail is an array (Pydantic validation errors), extract the first error message
          if (Array.isArray(detail)) {
            errorMessage = detail[0]?.msg || detail[0]?.message || 'Validation error';
          }
          // If detail is a string, use it directly
          else if (typeof detail === 'string') {
            errorMessage = detail;
          }
          // If detail is an object, try to extract a meaningful message
          else if (typeof detail === 'object') {
            errorMessage = detail.msg || detail.message || 'Validation error';
          }
        }

        toast.error(errorMessage);
      },
    }
  );

  // Populate form fields when editing
  useEffect(() => {
    if (existingRoute) {
      setRouteName(existingRoute.name || '');
      setRouteDescription(
        existingRoute.description ? decodeHtmlEntities(existingRoute.description) : ''
      );
      setRouteType(existingRoute.route_type || 'line');
    }
  }, [existingRoute]);

  // Authentication check - redirect if not logged in
  if (!user) {
    toast.error('Please log in to draw routes');
    navigate('/login');
    return null;
  }

  const handleSave = drawnRouteData => {
    // Validation checks
    if (!routeName.trim()) {
      toast.error('Please enter a route name');
      return;
    }

    if (routeName.trim().length < 3) {
      toast.error('Route name must be at least 3 characters long');
      return;
    }

    // Use the provided routeData or the stored routeData
    const dataToSave = drawnRouteData || routeData;

    if (!dataToSave) {
      toast.error('Please draw a route before saving');
      return;
    }

    // Validate route data structure (all routes are now multi-segment)
    if (!dataToSave.type || dataToSave.type !== 'FeatureCollection') {
      toast.error('Invalid route data');
      return;
    }
    if (!dataToSave.features || dataToSave.features.length === 0) {
      toast.error('Please draw at least one route segment');
      return;
    }

    const payload = {
      dive_site_id: parseInt(diveSiteId),
      name: routeName,
      description: routeDescription,
      route_data: dataToSave,
      route_type: routeType,
      // drawing_type will be auto-detected by backend from geometry
    };

    if (isEditing) {
      updateRouteMutation.mutate(payload);
    } else {
      createRouteMutation.mutate(payload);
    }
  };

  const handleCancel = () => {
    navigate(`/dive-sites/${diveSiteId}`);
  };

  // Show loading state
  if (isLoading || routeLoading || !diveSite || !diveSite.latitude || !diveSite.longitude) {
    return (
      <div className='min-h-screen bg-gray-50 dark:bg-slate-900 flex items-center justify-center'>
        <div className='text-center'>
          <div className='animate-spin rounded-full h-12 w-12 border-b-2 border-green-600 dark:border-green-400 mx-auto mb-4'></div>
          <p className='text-gray-600 dark:text-slate-400'>
            {isEditing ? 'Loading route...' : 'Loading dive site...'}
          </p>
        </div>
      </div>
    );
  }

  // Show error state
  if (diveSiteError) {
    return (
      <div className='min-h-screen bg-gray-50 dark:bg-slate-900 flex items-center justify-center'>
        <div className='text-center'>
          <p className='text-red-600 dark:text-red-400 mb-4'>Failed to load dive site</p>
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

  // Show not found state
  if (!diveSite) {
    return (
      <div className='min-h-screen bg-gray-50 dark:bg-slate-900 flex items-center justify-center'>
        <div className='text-center'>
          <p className='text-gray-600 dark:text-slate-400 mb-4'>Dive site not found</p>
          <button
            onClick={() => navigate('/dive-sites')}
            className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700'
          >
            Browse Dive Sites
          </button>
        </div>
      </div>
    );
  }

  return (
    <>
      <SEO
        title={isEditing ? 'Edit Dive Route | Divemap' : 'Draw Dive Route | Divemap'}
        description='Create and edit underwater navigation routes for dive sites on Divemap.'
      />
      <div className='min-h-screen bg-gray-50 dark:bg-slate-900 flex flex-col'>
        {/* Header */}
        <div className='bg-white dark:bg-slate-800 shadow-sm border-b border-gray-200 dark:border-slate-700 z-20 relative'>
          <div className='container mx-auto px-4 py-3'>
            <div className='flex items-center justify-between'>
              <div className='flex items-center space-x-4'>
                <button
                  onClick={handleCancel}
                  className='flex items-center text-gray-600 dark:text-slate-300 hover:text-gray-800 dark:hover:text-white transition-colors'
                >
                  <ArrowLeft className='w-5 h-5 mr-2' />
                  Back to Dive Site
                </button>
                <div className='h-6 w-px bg-gray-300 dark:bg-slate-700'></div>
                <h1 className='text-lg font-semibold text-gray-800 dark:text-slate-100'>
                  {isEditing ? 'Edit Route' : 'Draw Route'} for {diveSite.name}
                </h1>
              </div>

              <div className='flex items-center space-x-3'>
                <div className='text-sm text-gray-500 dark:text-slate-400'>
                  Use the drawing tools on the map to create your route
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Form */}
        <div className='bg-white dark:bg-slate-800 border-b border-gray-200 dark:border-slate-700 z-10 relative'>
          <div className='px-4 py-3'>
            <div className='max-w-6xl mx-auto flex flex-col gap-3'>
              {/* Row 1: Route Name, Type, Status, Buttons */}
              <div className='flex gap-3 items-end'>
                <div className='pointer-events-auto flex-1'>
                  <label className='block text-xs font-medium text-gray-700 dark:text-slate-300 mb-1'>
                    Route Name *
                  </label>
                  <input
                    type='text'
                    value={routeName}
                    onChange={e => setRouteName(e.target.value)}
                    placeholder='Enter route name...'
                    className='w-full px-2 py-1.5 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded text-sm focus:ring-1 focus:ring-blue-500 focus:border-blue-500'
                    required
                  />
                </div>

                {/* Route Status Indicator */}
                <div className='w-32'>
                  <div className='px-2 py-1.5 bg-gray-50 dark:bg-slate-750 border border-gray-200 dark:border-slate-700 rounded text-sm text-gray-600 dark:text-slate-300 flex items-center justify-center h-[34px]'>
                    {routeData ? (
                      <span className='text-green-600 dark:text-emerald-400'>✓ Ready</span>
                    ) : (
                      <span className='text-orange-600 dark:text-amber-400'>⚠ Draw first</span>
                    )}
                  </div>
                </div>

                <div className='flex gap-2'>
                  <Button onClick={handleCancel} variant='secondary' size='sm'>
                    Cancel
                  </Button>
                  <Button
                    onClick={() => handleSave(routeData)}
                    disabled={isSaving || !routeName.trim() || !routeData}
                    variant='primary'
                    size='sm'
                    icon={
                      isSaving ? (
                        <Loader2 className='w-3 h-3 animate-spin' />
                      ) : (
                        <Save className='w-3 h-3' />
                      )
                    }
                  >
                    {isSaving ? 'Saving...' : 'Save'}
                  </Button>
                </div>
              </div>

              {/* Row 2: Description */}
              <div className='w-full'>
                <label className='block text-xs font-medium text-gray-700 dark:text-slate-300 mb-1'>
                  Description
                </label>
                <textarea
                  value={routeDescription}
                  onChange={e => setRouteDescription(e.target.value)}
                  placeholder='Optional description...'
                  rows={3}
                  className='w-full px-2 py-1.5 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded text-sm focus:ring-1 focus:ring-blue-500 focus:border-blue-500 resize-y'
                />
              </div>
            </div>
          </div>
        </div>

        {/* Map Container */}
        <div className='flex-1 relative h-[80vh] min-h-[600px] w-full'>
          <RouteCanvas
            diveSite={diveSite}
            onSave={handleSave}
            onCancel={handleCancel}
            isVisible={true}
            routeName={routeName}
            setRouteName={setRouteName}
            routeDescription={routeDescription}
            setRouteDescription={setRouteDescription}
            routeType={routeType}
            setRouteType={setRouteType}
            showForm={false} // Hide the internal form as we have a compact one
            onSegmentsChange={setRouteData} // Callback to update route data
            existingRouteData={existingRoute?.route_data} // Pass existing route data for editing
          />
        </div>
      </div>
    </>
  );
};

export default DiveRouteDrawing;
