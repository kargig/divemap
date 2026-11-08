import { ExternalLink } from 'lucide-react';
import React from 'react';
import { Helmet } from 'react-helmet-async';
import { useQuery } from 'react-query';
import { Link, useParams } from 'react-router-dom';

import api from '../api';
import OrganizationLogo from '../components/OrganizationLogo';
import OrganizationProgressionMap from '../components/organizations/OrganizationProgressionMap';

export default function DivingOrganizationPage() {
  const { orgSlug } = useParams();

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

  // Fetch certification levels list for counter
  const { data: levels = [] } = useQuery({
    queryKey: ['diving-organization-levels', orgSlug],
    queryFn: async () => {
      const response = await api.get(`/api/v1/diving-organizations/${orgSlug}/levels`);
      return response.data;
    },
    enabled: !!orgSlug,
  });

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
        <h2 className='text-xl font-bold text-gray-900 dark:text-slate-100'>
          Diving Organization Not Found
        </h2>
        <p className='text-sm text-gray-500 dark:text-slate-400 mt-2'>
          The organization &quot;{orgSlug}&quot; could not be loaded.
        </p>
        <Link
          to='/resources/diving-organizations'
          className='inline-block mt-4 text-sm font-semibold text-blue-600 dark:text-sky-400 hover:underline'
        >
          &larr; Back to Diving Organizations
        </Link>
      </div>
    );
  }

  return (
    <div
      data-testid='diving-organization-page'
      className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-6 space-y-6'
    >
      <Helmet>
        <title>{org.name} Scuba Certifications & Progression Roadmap | Divemap</title>
        <meta
          name='description'
          content={`Explore ${org.name} (${org.acronym || ''}) scuba certification progression roadmap, operational depth limits, decompression regimes, and prerequisite pathways.`}
        />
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
    </div>
  );
}
