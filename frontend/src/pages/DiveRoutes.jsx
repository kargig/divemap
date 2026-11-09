import {
  Route,
  MapPin,
  Calendar,
  User,
  Clock,
  Navigation,
  Activity,
  Layers,
  ChevronRight,
  ChevronLeft,
  Filter,
  Grid,
  List,
} from 'lucide-react';
import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useInfiniteQuery } from 'react-query';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';

import DesktopSearchBar from '../components/DesktopSearchBar';
import EmptyState from '../components/EmptyState';
import ErrorPage from '../components/ErrorPage';
import LoadingSkeleton from '../components/LoadingSkeleton';
import PageHeader from '../components/PageHeader';
import ResponsiveFilterBar from '../components/ResponsiveFilterBar';
import SEO from '../components/SEO';
import InFeedPromoCard from '../components/ui/InFeedPromoCard';
import InfiniteScrollTrigger from '../components/ui/InfiniteScrollTrigger';
import { useAuth } from '../contexts/AuthContext';
import { useCompactLayout } from '../hooks/useCompactLayout';
import { useResponsive } from '../hooks/useResponsive';
import useSorting from '../hooks/useSorting';
import { getDiveRoutes } from '../services/diveSites';
import { formatDate } from '../utils/dateHelpers';
import { decodeHtmlEntities } from '../utils/htmlDecode';
import { MARKER_TYPES } from '../utils/markerTypes';
import { getPromoEligibility } from '../utils/promoStorage';
import { getRouteTypeLabel } from '../utils/routeUtils';
import { slugify, getDiveSiteSlug } from '../utils/slugify';
import { getSortOptions } from '../utils/sortOptions';
import { renderTextWithLinks } from '../utils/textHelpers';

const DiveRoutes = () => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const eligibility = getPromoEligibility();
  const shouldShowFeedPromo = !user && eligibility.isEligible;

  // State for filters
  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [debouncedSearch, setDebouncedSearch] = useState(searchParams.get('search') || '');
  const [routeType, setRouteType] = useState(searchParams.get('route_type') || '');
  const [poiTypes, setPoiTypes] = useState(searchParams.getAll('poi_types') || []);

  // Debounce search input for React Query key
  useEffect(() => {
    const timeoutId = setTimeout(() => {
      setDebouncedSearch(search);
    }, 500); // 500ms debounce
    return () => clearTimeout(timeoutId);
  }, [search]);

  // Sorting
  const { sortBy, sortOrder, handleSortChange, resetSorting } = useSorting('dive-routes');

  const { isMobile } = useResponsive();
  const { compactLayout, handleDisplayOptionChange } = useCompactLayout();
  const pageSize = isMobile ? 10 : 20;

  // View mode state
  const [viewMode, setViewMode] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return params.get('view') || 'list';
  });

  const [showFilters, setShowFilters] = useState(false);
  const [quickFilters, setQuickFilters] = useState([]);

  // Fetch Routes with infinite query
  const {
    data: infiniteRoutesData,
    isLoading,
    isFetchingNextPage,
    fetchNextPage,
    hasNextPage,
    error,
  } = useInfiniteQuery(
    ['dive-routes', debouncedSearch, routeType, poiTypes, pageSize, sortBy, sortOrder],
    ({ pageParam = 1 }) =>
      getDiveRoutes({
        search: debouncedSearch,
        route_type: routeType,
        poi_types: poiTypes,
        page: pageParam,
        page_size: pageSize,
        sort_by: sortBy,
        sort_order: sortOrder,
      }),
    {
      getNextPageParam: lastPage => {
        if (lastPage.page < lastPage.total_pages) {
          return lastPage.page + 1;
        }
        return undefined;
      },
      staleTime: 5 * 60 * 1000,
    }
  );

  // Flatten the pages into a single list
  const routes = useMemo(() => {
    if (!infiniteRoutesData) return [];
    return infiniteRoutesData.pages.flatMap(page => page.routes || []);
  }, [infiniteRoutesData]);

  const totalCount = infiniteRoutesData?.pages[0]?.total || 0;

  // Update URL params
  useEffect(() => {
    const urlParams = new URLSearchParams();
    if (search) urlParams.append('search', search);
    if (routeType) urlParams.append('route_type', routeType);
    if (poiTypes.length > 0) {
      poiTypes.forEach(t => urlParams.append('poi_types', t));
    }
    if (viewMode !== 'list') urlParams.append('view', viewMode);

    setSearchParams(urlParams, { replace: true });
  }, [search, routeType, poiTypes, viewMode, setSearchParams]);

  const handleSearchChange = value => {
    setSearch(value);
  };

  const handleTypeChange = type => {
    setRouteType(type === routeType ? '' : type);
  };

  const handlePoiTypeToggle = type => {
    setPoiTypes(prev => (prev.includes(type) ? prev.filter(t => t !== type) : [...prev, type]));
  };

  const clearFilters = () => {
    setSearch('');
    setRouteType('');
    setPoiTypes([]);
    resetSorting();
  };

  const handleViewModeChange = newMode => {
    setViewMode(newMode);
  };

  const handleQuickFilter = filterType => {
    if (filterType === 'scuba' || filterType === 'swim' || filterType === 'walk') {
      handleTypeChange(filterType);
    }
  };

  const getActiveFiltersCount = () => {
    let count = 0;
    if (search) count++;
    if (routeType) count++;
    if (poiTypes.length > 0) count++;
    return count;
  };

  return (
    <div className='min-h-screen bg-gray-50 dark:bg-slate-900'>
      <SEO
        title='Underwater Dive Routes & Maps | Divemap'
        description='Explore user-created underwater navigation routes for popular dive sites. Discover headings, distances, POIs, and detailed dive plans.'
      />
      <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-3 sm:py-6 lg:py-8'>
        <PageHeader
          title='Dive Routes'
          titleIcon={Route}
          badge={isLoading ? null : totalCount}
          breadcrumbItems={[{ label: 'Dive Routes' }]}
        />

        {/* Responsive Filter Bar */}
        <div className='mb-8'>
          {!isMobile && (
            <DesktopSearchBar
              searchValue={search}
              onSearchChange={handleSearchChange}
              onSearchSelect={selectedItem => {
                handleSearchChange(selectedItem.name);
              }}
              data={routes || []}
              configType='diveRoutes'
              placeholder='Search routes by name or description...'
              className='w-full mb-4'
            />
          )}

          <ResponsiveFilterBar
            showFilters={showFilters}
            onToggleFilters={() => setShowFilters(!showFilters)}
            onClearFilters={clearFilters}
            activeFiltersCount={getActiveFiltersCount()}
            filters={{}} // No complex filters yet besides quick ones
            onFilterChange={() => {}}
            onQuickFilter={handleQuickFilter}
            quickFilters={routeType ? [routeType] : []}
            variant='inline'
            showQuickFilters={false} // We handle custom quick filters below or repurpose
            showAdvancedToggle={false}
            searchQuery={search}
            onSearchChange={handleSearchChange}
            onSearchSubmit={() => {}}
            sortBy={sortBy}
            sortOrder={sortOrder}
            sortOptions={getSortOptions('dive-routes')}
            onSortChange={handleSortChange}
            onReset={resetSorting}
            viewMode={viewMode}
            onViewModeChange={handleViewModeChange}
            compactLayout={compactLayout}
            onDisplayOptionChange={handleDisplayOptionChange}
            pageType='dive-routes'
          />

          {/* Custom Route Type Filter Pills (acting as Quick Filters) */}
          <div className='flex flex-wrap items-center gap-1.5 sm:gap-2 mt-4 px-1'>
            <span className='text-[11px] sm:text-sm font-bold text-gray-500 dark:text-slate-400 mr-1 sm:mr-2 flex items-center gap-1 uppercase tracking-wider'>
              <Filter className='w-3 h-3 sm:w-4 sm:h-4' /> Filter:
            </span>
            <button
              onClick={() => handleTypeChange('scuba')}
              className={`px-2 py-1 sm:px-3 sm:py-1.5 rounded-full text-[10px] sm:text-xs font-bold uppercase tracking-wider transition-colors border ${
                routeType === 'scuba'
                  ? 'bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800 shadow-sm'
                  : 'bg-white dark:bg-slate-800 text-gray-600 dark:text-slate-300 border-gray-200 dark:border-slate-700 hover:border-blue-300'
              }`}
            >
              Scuba
            </button>
            <button
              onClick={() => handleTypeChange('swim')}
              className={`px-2 py-1 sm:px-3 sm:py-1.5 rounded-full text-[10px] sm:text-xs font-bold uppercase tracking-wider transition-colors border ${
                routeType === 'swim'
                  ? 'bg-cyan-100 dark:bg-cyan-900/60 text-cyan-700 dark:text-cyan-300 border-cyan-200 dark:border-cyan-800 shadow-sm'
                  : 'bg-white dark:bg-slate-800 text-gray-600 dark:text-slate-300 border-gray-200 dark:border-slate-700 hover:border-cyan-300'
              }`}
            >
              Swim / Snorkel
            </button>
            <button
              onClick={() => handleTypeChange('walk')}
              className={`px-2 py-1 sm:px-3 sm:py-1.5 rounded-full text-[10px] sm:text-xs font-bold uppercase tracking-wider transition-colors border ${
                routeType === 'walk'
                  ? 'bg-emerald-100 dark:bg-emerald-900/60 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800 shadow-sm'
                  : 'bg-white dark:bg-slate-800 text-gray-600 dark:text-slate-300 border-gray-200 dark:border-slate-700 hover:border-emerald-300'
              }`}
            >
              Walk
            </button>
          </div>

          {/* POI Feature Filter Pills */}
          <div className='flex flex-wrap items-center gap-1.5 sm:gap-2 mt-3 px-1'>
            <span className='text-[11px] sm:text-sm font-bold text-gray-500 dark:text-slate-400 mr-1 sm:mr-2 flex items-center gap-1 uppercase tracking-wider'>
              <MapPin className='w-3 h-3 sm:w-4 sm:h-4' /> Features:
            </span>
            {Object.values(MARKER_TYPES)
              .filter(t => t.id !== 'generic')
              .map(poi => {
                const Icon = poi.icon;
                const isSelected = poiTypes.includes(poi.id);
                return (
                  <button
                    key={poi.id}
                    onClick={() => handlePoiTypeToggle(poi.id)}
                    className={`flex items-center gap-1 px-2 py-1 sm:px-3 sm:py-1.5 rounded-full text-[10px] sm:text-xs font-medium transition-colors border ${
                      isSelected
                        ? 'bg-gray-800 dark:bg-slate-200 text-white dark:text-slate-900 border-gray-800 dark:border-slate-200 shadow-sm'
                        : 'bg-white dark:bg-slate-800 text-gray-600 dark:text-slate-300 border-gray-200 dark:border-slate-700 hover:border-gray-400 dark:hover:border-slate-500'
                    }`}
                  >
                    <Icon
                      className='w-2.5 h-2.5 sm:w-3 h-3'
                      style={{ color: isSelected ? 'currentColor' : poi.color }}
                    />
                    {poi.name}
                  </button>
                );
              })}
          </div>
        </div>

        {/* Loading State */}
        {isLoading ? (
          <LoadingSkeleton type='card' count={pageSize} compact={compactLayout} />
        ) : error ? (
          <ErrorPage error={error} />
        ) : routes.length === 0 ? (
          <EmptyState
            title='No routes found'
            message='We couldn’t find any dive routes matching your search.'
            onClearFilters={clearFilters}
          />
        ) : (
          <div
            className={
              viewMode === 'grid'
                ? 'grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6'
                : 'flex flex-col gap-4'
            }
          >
            {routes.map((route, index) => {
              const detectedType = getRouteTypeLabel(route.route_type, null, route.route_data);

              return (
                <React.Fragment key={`${route.id}-${index}`}>
                  <div
                    className={`dive-item bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-gray-100 dark:border-slate-700 border-l-4 border-l-[rgb(0,114,178)] hover:shadow-md hover:-translate-y-1 transition-all duration-200 flex flex-col ${compactLayout ? 'p-2 sm:p-4' : 'p-3 sm:p-6'}`}
                  >
                    {/* Header: Title & Type */}
                    <div className='mb-2'>
                      <div className='flex items-start justify-between gap-2 sm:gap-3'>
                        <h3
                          className={`font-bold text-gray-900 dark:text-slate-100 leading-snug ${compactLayout ? 'text-sm sm:text-base' : 'text-base sm:text-lg'}`}
                        >
                          <Link
                            to={`/dive-routes/${route.id}/${slugify(route.name)}`}
                            className='hover:text-blue-600 dark:hover:text-sky-400 transition-colors'
                          >
                            {decodeHtmlEntities(route.name)}
                          </Link>
                        </h3>
                        {/* Route Type Badge */}
                        <span
                          className={`flex-shrink-0 px-1.5 py-0 sm:px-2 sm:py-0.5 rounded text-[9px] sm:text-[10px] font-bold uppercase tracking-wider border ${
                            detectedType === 'scuba'
                              ? 'bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 border-blue-100 dark:border-blue-900'
                              : detectedType === 'swim' || detectedType === 'free_swim'
                                ? 'bg-cyan-50 dark:bg-cyan-950/40 text-cyan-700 dark:text-cyan-300 border-cyan-100 dark:border-cyan-900'
                                : detectedType === 'mixed'
                                  ? 'bg-purple-50 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 border-purple-100 dark:border-purple-900'
                                  : 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border-emerald-100 dark:border-emerald-900'
                          }`}
                        >
                          {detectedType.replace('_', ' ')}
                        </span>
                      </div>
                    </div>

                    {/* Meta Info: Site & Creator */}
                    <div className='mb-2 sm:mb-4 flex flex-col gap-1 sm:gap-1.5'>
                      {route.dive_site && (
                        <div className='flex items-center gap-1 sm:gap-1.5 text-[11px] sm:text-xs font-medium text-gray-600 dark:text-slate-300'>
                          <MapPin className='w-3 h-3 sm:w-3.5 sm:h-3.5 text-blue-600 dark:text-sky-400 flex-shrink-0' />
                          <span className='text-gray-500 dark:text-slate-400 leading-tight mt-0.5 sm:mt-1'>
                            at
                          </span>
                          <Link
                            to={`/dive-sites/${route.dive_site_id}/${getDiveSiteSlug(route.dive_site) || slugify(route.dive_site.name)}`}
                            className='text-blue-600 dark:text-sky-400 hover:text-blue-800 dark:hover:text-sky-300 hover:underline flex items-center'
                          >
                            <span className='leading-tight mt-0.5 sm:mt-1'>
                              {route.dive_site.name}
                            </span>
                          </Link>
                        </div>
                      )}

                      <div className='text-[11px] sm:text-xs text-gray-500 dark:text-slate-400 flex items-center gap-1 sm:gap-1.5'>
                        <User className='w-3 h-3 sm:w-3.5 sm:h-3.5' />
                        <span>{route.creator?.username || route.owner?.username || 'Unknown'}</span>
                      </div>
                    </div>

                    {/* Body: Description (Hidden in List Compact Mode if desired, but good to keep) */}
                    {route.description && (
                      <div
                        className={`text-gray-500 dark:text-slate-400 leading-relaxed line-clamp-2 mb-2 sm:mb-4 ${compactLayout ? 'text-[10px] sm:text-xs' : 'text-[11px] sm:text-sm'}`}
                      >
                        {renderTextWithLinks(decodeHtmlEntities(route.description))}
                      </div>
                    )}

                    {/* Stats Strip & Actions */}
                    <div
                      className={`flex items-center justify-between py-2 sm:py-3 border-y border-gray-50 dark:border-slate-700/80 mt-auto ${compactLayout ? 'py-1.5 sm:py-2' : 'py-2 sm:py-3'}`}
                    >
                      <div className='flex flex-col'>
                        <span className='text-[9px] sm:text-[10px] font-medium text-gray-400 dark:text-slate-500 uppercase tracking-wider mb-0 sm:mb-0.5'>
                          Created
                        </span>
                        <div className='flex items-center gap-1 sm:gap-1.5'>
                          <Calendar className='w-3 h-3 sm:w-3.5 sm:h-3.5 text-gray-400 dark:text-slate-500' />
                          <span
                            className={`font-semibold text-gray-700 dark:text-slate-200 ${compactLayout ? 'text-[10px] sm:text-[11px]' : 'text-xs sm:text-sm'}`}
                          >
                            {formatDate(route.created_at, {
                              day: 'numeric',
                              month: 'short',
                              year: 'numeric',
                            })}
                          </span>
                        </div>
                      </div>

                      <Link
                        to={`/dive-routes/${route.id}/${slugify(route.name)}`}
                        className='w-8 h-8 inline-flex items-center justify-center bg-gray-50 dark:bg-slate-700 hover:bg-gray-100 dark:hover:bg-slate-600 text-gray-400 dark:text-slate-400 hover:text-gray-600 dark:hover:text-slate-200 rounded-lg transition-all group'
                        title='View Route Details'
                      >
                        <ChevronRight className='w-4 h-4 transition-transform group-hover:translate-x-0.5 flex-shrink-0' />
                      </Link>
                    </div>
                  </div>
                  {shouldShowFeedPromo && (index - 2) % 15 === 0 && (
                    <InFeedPromoCard platform={eligibility.platform} index={index} />
                  )}
                </React.Fragment>
              );
            })}
          </div>
        )}

        {/* Infinite Scroll Trigger */}
        {!isLoading && !error && routes.length > 0 && (
          <InfiniteScrollTrigger
            onIntersect={fetchNextPage}
            hasNextPage={!!hasNextPage}
            isFetchingNextPage={isFetchingNextPage}
          />
        )}
      </div>
    </div>
  );
};

export default DiveRoutes;
