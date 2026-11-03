import { ChevronDown, ExternalLink, Layers, Search, ShieldCheck } from 'lucide-react';
import React, { useState, useMemo } from 'react';
import { Helmet } from 'react-helmet-async';
import { useQuery } from 'react-query';
import { Link, useParams } from 'react-router-dom';

import api from '../api';
import OrganizationLogo from '../components/OrganizationLogo';
import OrganizationProgressionMap from '../components/organizations/OrganizationProgressionMap';

const getCategoryPriority = category => {
  const cat = (category || '').toLowerCase();
  if (cat.includes('recreational')) return 1;
  if (cat.includes('foundation') || cat.includes('primer')) return 2;
  if (cat.includes('specialt')) return 3;
  if (cat.includes('technical') || cat.includes('extended range') || cat.includes('tecrec'))
    return 4;
  if (cat.includes('professional') || cat.includes('instructor') || cat.includes('leadership'))
    return 5;
  if (
    cat.includes('overhead') ||
    cat.includes('cave') ||
    cat.includes('cavern') ||
    cat.includes('mine')
  )
    return 6;
  if (cat.includes('ccr') || cat.includes('rebreather') || cat.includes('scr')) return 7;
  return 8;
};

export default function DivingOrganizationPage() {
  const { orgSlug } = useParams();
  const [searchQuery, setSearchQuery] = useState('');
  // Accordion state: by default only 'recreational' categories are expanded
  const [expandedCategories, setExpandedCategories] = useState(() => new Set(['recreational']));

  const isCatExpanded = catName => {
    const lower = (catName || '').toLowerCase();
    if (expandedCategories.has(catName)) return true;
    if (lower.includes('recreational') && expandedCategories.has('recreational')) return true;
    return false;
  };

  const toggleCategory = catName => {
    setExpandedCategories(prev => {
      const next = new Set(prev);
      const lower = (catName || '').toLowerCase();
      const currentlyExpanded = isCatExpanded(catName);
      if (currentlyExpanded) {
        next.delete(catName);
        if (lower.includes('recreational')) next.delete('recreational');
      } else {
        next.add(catName);
      }
      return next;
    });
  };

  // Fetch organization profile
  const {
    data: org,
    isLoading: isOrgLoading,
    error: orgError,
  } = useQuery({
    queryKey: ['diving-organization', orgSlug],
    queryFn: async () => {
      const response = await api.get(`/api/v1/diving-organizations/${orgSlug}`);
      return response.data;
    },
    enabled: !!orgSlug,
  });

  // Fetch progression tree for Metro Transit Map
  const { data: progressionTree, isLoading: isTreeLoading } = useQuery({
    queryKey: ['diving-organization-tree', orgSlug],
    queryFn: async () => {
      const response = await api.get(
        `/api/v1/diving-organizations/${orgSlug}/progression-tree?include_legacy=true`
      );
      return response.data;
    },
    enabled: !!orgSlug,
  });

  // Fetch certification levels list
  const { data: levels = [], isLoading: isLevelsLoading } = useQuery({
    queryKey: ['diving-organization-levels', orgSlug],
    queryFn: async () => {
      const response = await api.get(`/api/v1/diving-organizations/${orgSlug}/levels`);
      return response.data;
    },
    enabled: !!orgSlug,
  });

  // Filter levels by search query
  const filteredLevels = useMemo(() => {
    const safeLevels = Array.isArray(levels) ? levels : [];
    if (!searchQuery.trim()) return safeLevels;
    const q = searchQuery.toLowerCase();
    return safeLevels.filter(
      lvl =>
        lvl.name?.toLowerCase().includes(q) ||
        lvl.category?.toLowerCase().includes(q) ||
        lvl.gases?.toLowerCase().includes(q) ||
        lvl.max_depth?.toLowerCase().includes(q)
    );
  }, [levels, searchQuery]);

  // Group filtered levels by category
  const levelsByCategory = useMemo(() => {
    const groups = {};
    filteredLevels.forEach(lvl => {
      const cat = lvl.category || 'General';
      if (!groups[cat]) groups[cat] = [];
      groups[cat].push(lvl);
    });
    Object.keys(groups).forEach(cat => {
      groups[cat].sort((a, b) => {
        const orderA = a.progression_order ?? 100;
        const orderB = b.progression_order ?? 100;
        if (orderA !== orderB) return orderA - orderB;
        return (a.max_depth_meters || 0) - (b.max_depth_meters || 0);
      });
    });
    return groups;
  }, [filteredLevels]);

  const sortedCategories = useMemo(() => {
    return Object.entries(levelsByCategory).sort(([catA], [catB]) => {
      return getCategoryPriority(catA) - getCategoryPriority(catB);
    });
  }, [levelsByCategory]);

  if (isOrgLoading) {
    return (
      <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-6'>
        <div className='animate-pulse space-y-4'>
          <div className='h-8 w-48 bg-gray-200 dark:bg-slate-700 rounded'></div>
          <div className='h-40 bg-gray-100 dark:bg-slate-800 rounded-2xl'></div>
        </div>
      </div>
    );
  }

  if (orgError || !org) {
    return (
      <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-4 py-12 text-center'>
        <h2 className='text-2xl font-bold text-gray-900 dark:text-slate-100'>
          Organization Not Found
        </h2>
        <p className='text-gray-500 dark:text-slate-400 mt-2'>
          Could not find diving agency matching &quot;{orgSlug}&quot;.
        </p>
        <Link
          to='/resources/diving-organizations'
          className='inline-block mt-4 text-blue-600 dark:text-sky-400 hover:underline'
        >
          Back to Diving Organizations
        </Link>
      </div>
    );
  }

  const pageTitle = `${org.acronym || org.name} Scuba Certifications & Progression Roadmap | Divemap`;
  const pageDescription =
    org.description ||
    `Explore scuba certifications, operational depth limits, breathing gases, and course progression pathways for ${org.name}.`;

  return (
    <div
      data-testid='diving-organization-page'
      className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-4 sm:py-6 space-y-6'
    >
      <Helmet>
        <title>{pageTitle}</title>
        <meta name='description' content={pageDescription} />
        <link rel='canonical' href={`/resources/diving-organizations/${orgSlug}`} />
      </Helmet>

      {/* Breadcrumbs */}
      <nav className='flex items-center space-x-2 text-xs sm:text-sm text-gray-500 dark:text-slate-400 px-3 sm:px-0'>
        <Link
          to='/resources/diving-organizations'
          className='hover:text-blue-600 dark:hover:text-sky-400'
        >
          Diving Organizations
        </Link>
        <span>&gt;</span>
        <span className='text-gray-900 dark:text-slate-200 font-medium'>
          {org.acronym || org.name}
        </span>
      </nav>

      {/* Header Profile Card */}
      <div className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-6 shadow-sm'>
        <div className='flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4'>
          <div className='flex items-center space-x-4'>
            <OrganizationLogo org={org} size='h-16 w-16 sm:h-20 sm:w-20' />
            <div>
              <div className='flex items-center gap-2'>
                <h1 className='text-xl sm:text-2xl font-bold text-gray-900 dark:text-slate-100'>
                  {org.name}
                </h1>
                {org.acronym && (
                  <span className='px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300'>
                    {org.acronym}
                  </span>
                )}
              </div>
              <p className='text-xs sm:text-sm text-gray-500 dark:text-slate-400 mt-1'>
                {org.country && `${org.country} • `}
                {org.founded_year && `Founded ${org.founded_year} • `}
                {levels.length} Certifications Offered
              </p>
            </div>
          </div>

          <div className='flex items-center gap-2 w-full sm:w-auto'>
            {org.website && (
              <a
                href={org.website}
                target='_blank'
                rel='noopener noreferrer'
                className='flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl text-xs sm:text-sm font-medium bg-gray-100 dark:bg-slate-700 text-gray-700 dark:text-slate-200 hover:bg-gray-200 dark:hover:bg-slate-600 transition-colors w-full sm:w-auto'
              >
                <span>Official Website</span>
                <ExternalLink className='w-3.5 h-3.5' />
              </a>
            )}
            <Link
              to='/resources/certifications/compare'
              className='flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl text-xs sm:text-sm font-medium bg-blue-600 hover:bg-blue-700 text-white transition-colors w-full sm:w-auto'
            >
              <span>Compare Agency</span>
            </Link>
          </div>
        </div>

        {org.description && (
          <p className='mt-4 text-sm text-gray-600 dark:text-slate-300 border-t border-gray-100 dark:border-slate-700 pt-3 leading-relaxed'>
            {org.description}
          </p>
        )}
      </div>

      {/* Macro Progression Map (Option 1 Metro Transit Map) */}
      <OrganizationProgressionMap
        orgSlug={orgSlug}
        progressionTree={progressionTree}
        isLoading={isTreeLoading}
      />

      {/* Certification Catalog by Category */}
      <div className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-6 shadow-sm space-y-6'>
        <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
          <div>
            <h2 className='text-lg font-bold text-gray-900 dark:text-slate-100'>
              Certifications Catalog
            </h2>
            <p className='text-xs text-gray-500 dark:text-slate-400'>
              Browse operational limits, breathing gases, and entry prerequisites.
            </p>
          </div>

          <div className='relative w-full sm:w-64'>
            <Search className='absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400' />
            <input
              type='text'
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              placeholder='Search certifications...'
              className='w-full pl-9 pr-3 py-1.5 text-xs rounded-xl border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500'
            />
          </div>
        </div>

        <div className='flex items-center justify-between pt-1'>
          <button
            type='button'
            onClick={() => {
              const allExpanded = sortedCategories.every(([cat]) => isCatExpanded(cat));
              if (allExpanded) {
                setExpandedCategories(new Set());
              } else {
                setExpandedCategories(new Set(sortedCategories.map(([cat]) => cat)));
              }
            }}
            className='text-xs text-blue-600 dark:text-sky-400 hover:text-blue-700 dark:hover:text-sky-300 font-semibold transition-colors'
          >
            {sortedCategories.every(([cat]) => isCatExpanded(cat))
              ? 'Collapse All Categories'
              : 'Expand All Categories'}
          </button>
        </div>

        <div className='space-y-4'>
          {sortedCategories.map(([category, catLevels]) => {
            const isExpanded = isCatExpanded(category);

            return (
              <div
                key={category}
                className='rounded-xl border border-gray-200 dark:border-slate-700 overflow-hidden bg-white dark:bg-slate-800'
              >
                <button
                  type='button'
                  onClick={() => toggleCategory(category)}
                  className='w-full flex items-center justify-between p-3 sm:px-4 bg-gray-50/80 dark:bg-slate-750/70 hover:bg-gray-100 dark:hover:bg-slate-700/80 transition-all text-left group'
                  aria-expanded={isExpanded}
                >
                  <div className='flex items-center gap-2'>
                    <Layers className='w-4 h-4 text-blue-600 dark:text-sky-400' />
                    <h3 className='text-sm font-bold text-gray-800 dark:text-slate-200 uppercase tracking-wide group-hover:text-blue-600 dark:group-hover:text-sky-400 transition-colors'>
                      {category}
                    </h3>
                    <span className='text-xs text-gray-400 font-normal'>
                      ({catLevels.length} {catLevels.length === 1 ? 'course' : 'courses'})
                    </span>
                  </div>
                  <div className='flex items-center gap-2 text-xs text-gray-400 dark:text-slate-400'>
                    <span className='text-[11px] font-medium hidden sm:inline'>
                      {isExpanded ? 'Collapse' : 'Expand'}
                    </span>
                    <ChevronDown
                      className={`w-4 h-4 text-gray-400 group-hover:text-gray-600 dark:group-hover:text-slate-200 transition-transform duration-200 ${
                        isExpanded ? 'rotate-180' : ''
                      }`}
                    />
                  </div>
                </button>

                {isExpanded && (
                  <div className='p-3 sm:p-4 border-t border-gray-100 dark:border-slate-700 bg-gray-50/30 dark:bg-slate-800/50'>
                    <div className='grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3'>
                      {catLevels.map(lvl => (
                        <Link
                          key={lvl.id}
                          to={`/resources/diving-organizations/${orgSlug}/certifications/${lvl.slug || lvl.id}`}
                          className='group p-3.5 rounded-xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-750 hover:bg-blue-50/40 dark:hover:bg-slate-700 transition-all flex flex-col justify-between'
                        >
                          <div>
                            <div className='flex items-start justify-between gap-2'>
                              <h4 className='text-sm font-bold text-gray-900 dark:text-slate-100 group-hover:text-blue-600 dark:group-hover:text-sky-400'>
                                {lvl.name}
                              </h4>
                              {lvl.status === 'superseded' && (
                                <span className='text-[10px] font-bold px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-200'>
                                  Legacy
                                </span>
                              )}
                            </div>

                            <div className='mt-2 flex flex-wrap gap-1.5 text-[11px] text-gray-600 dark:text-slate-300'>
                              {lvl.max_depth && (
                                <span className='px-2 py-0.5 rounded bg-white dark:bg-slate-700 border border-gray-200 dark:border-slate-600 font-medium text-blue-600 dark:text-sky-400'>
                                  {lvl.max_depth}
                                </span>
                              )}
                              {lvl.deco_regime && (
                                <span className='px-2 py-0.5 rounded bg-white dark:bg-slate-700 border border-gray-200 dark:border-slate-600 text-gray-600 dark:text-slate-300'>
                                  {lvl.deco_time_limit || lvl.deco_regime.replace('_', ' ')}
                                </span>
                              )}
                              {lvl.gases && (
                                <span className='px-2 py-0.5 rounded bg-white dark:bg-slate-700 border border-gray-200 dark:border-slate-600 text-gray-600 dark:text-slate-300'>
                                  {lvl.gases}
                                </span>
                              )}
                            </div>
                          </div>

                          <div className='mt-3 pt-2 border-t border-gray-200/60 dark:border-slate-700/60 flex items-center justify-between text-xs text-blue-600 dark:text-sky-400 font-medium'>
                            <span>View Specifications & Entry Gates</span>
                            <span className='group-hover:translate-x-1 transition-transform'>
                              &rarr;
                            </span>
                          </div>
                        </Link>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
