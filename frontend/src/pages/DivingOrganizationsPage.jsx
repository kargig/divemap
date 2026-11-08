import { Award, Search, ExternalLink, Globe } from 'lucide-react';
import PropTypes from 'prop-types';
import { useState, useEffect } from 'react';
import { useQuery } from 'react-query';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';

import OrganizationLogo from '../components/OrganizationLogo';
import PageHeader from '../components/PageHeader';
import SEO from '../components/SEO';
import { getDivingOrganizations } from '../services/organizations';
import { slugify } from '../utils/slugify';

const OrganizationCard = ({ org }) => {
  const navigate = useNavigate();
  const orgSlug = org.acronym ? org.acronym.toLowerCase() : slugify(org.name);

  return (
    <div
      className='bg-white dark:bg-slate-800 rounded-lg shadow-sm border border-gray-200 dark:border-slate-700 overflow-hidden hover:shadow-md hover:border-blue-300 dark:hover:border-slate-600 transition-all duration-200 cursor-pointer'
      onClick={() => navigate(`/resources/diving-organizations/${orgSlug}`)}
      onKeyDown={e => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          navigate(`/resources/diving-organizations/${orgSlug}`);
        }
      }}
      role='button'
      tabIndex={0}
    >
      <div className='p-4 sm:p-5'>
        <div className='flex justify-between items-start'>
          <div className='flex items-start space-x-3'>
            <OrganizationLogo
              org={org}
              size='h-16 w-16 sm:h-24 sm:w-24'
              textSize='text-base sm:text-xl'
            />
            <div>
              <h3 className='text-lg font-medium text-gray-900 dark:text-slate-100'>{org.name}</h3>
              {org.acronym && (
                <p className='text-sm text-gray-500 dark:text-slate-400 font-medium'>
                  {org.acronym}
                </p>
              )}
            </div>
          </div>
        </div>

        {org.website && (
          <div
            className='mt-3 flex items-center text-sm text-blue-600 dark:text-sky-400 hover:text-blue-800 dark:hover:text-sky-300'
            onClick={e => e.stopPropagation()}
            onKeyDown={e => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.stopPropagation();
              }
            }}
            role='button'
            tabIndex={0}
          >
            <Globe className='h-3 w-3 mr-1' />
            <a
              href={org.website}
              target='_blank'
              rel='noopener noreferrer'
              className='hover:underline'
              tabIndex={-1}
            >
              Visit Website
            </a>
            <ExternalLink className='h-3 w-3 ml-1' />
          </div>
        )}
      </div>
    </div>
  );
};

OrganizationCard.propTypes = {
  org: PropTypes.shape({
    id: PropTypes.number.isRequired,
    name: PropTypes.string.isRequired,
    acronym: PropTypes.string,
    description: PropTypes.string,
    website: PropTypes.string,
  }).isRequired,
};

const DivingOrganizationsPage = () => {
  const [searchTerm, setSearchTerm] = useState('');
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const orgParam = searchParams.get('org');
  const courseParam = searchParams.get('course');

  useEffect(() => {
    if (orgParam && courseParam) {
      navigate(
        `/resources/diving-organizations/${slugify(orgParam)}/certifications/${slugify(courseParam)}`,
        { replace: true }
      );
    } else if (orgParam) {
      navigate(`/resources/diving-organizations/${slugify(orgParam)}`, {
        replace: true,
      });
    }
  }, [orgParam, courseParam, navigate]);

  const { data: organizations, isLoading } = useQuery(
    'public-organizations',
    () => getDivingOrganizations({ limit: 100 }), // Get all reasonable amount
    {
      staleTime: 60 * 60 * 1000, // 1 hour
    }
  );

  const filteredOrgs = organizations?.filter(org => {
    const term = searchTerm.toLowerCase();
    return (
      org.name.toLowerCase().includes(term) ||
      (org.acronym && org.acronym.toLowerCase().includes(term))
    );
  });

  return (
    <>
      <SEO
        title='Diving Organizations & Certification Agencies | Divemap'
        description='Directory of recognized scuba certification agencies such as PADI, SSI, CMAS, and GUE. Explore certification levels and diving courses.'
      />
      <div className='w-full max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-4 sm:py-6 lg:py-8'>
        <PageHeader
          title='Diving Organizations'
          titleIcon={Award}
          badge={filteredOrgs?.length || organizations?.length || null}
          breadcrumbItems={[{ label: 'Resources' }, { label: 'Organizations' }]}
        />
        <div className='bg-white dark:bg-slate-800 shadow-sm rounded-lg overflow-hidden mb-8 border border-gray-100 dark:border-slate-700'>
          <div className='p-4 sm:p-6 border-b border-gray-200 dark:border-slate-700'>
            <div className='flex flex-col md:flex-row md:items-center justify-between gap-4'>
              <div>
                <p className='text-sm text-gray-600 dark:text-slate-400'>
                  Browse recognized diving organizations, view Metro progression roadmaps, or
                  compare certifications.
                </p>
                <div className='mt-2'>
                  <Link
                    to='/resources/certifications/compare'
                    className='inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-50 dark:bg-blue-900/40 text-blue-700 dark:text-sky-300 border border-blue-200 dark:border-blue-800 hover:bg-blue-100 transition-colors'
                  >
                    <span>Compare Certifications Across Agencies</span>
                    <span>&rarr;</span>
                  </Link>
                </div>
              </div>
              <div className='relative w-full md:w-64'>
                <div className='absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none'>
                  <Search className='h-5 w-5 text-gray-400 dark:text-slate-500' />
                </div>
                <input
                  type='text'
                  className='block w-full pl-10 pr-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md leading-5 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 placeholder-gray-500 dark:placeholder-slate-400 focus:outline-none focus:placeholder-gray-400 focus:ring-1 focus:ring-blue-500 focus:border-blue-500 sm:text-sm transition duration-150 ease-in-out'
                  placeholder='Search organizations...'
                  value={searchTerm}
                  onChange={e => setSearchTerm(e.target.value)}
                />
              </div>
            </div>
          </div>

          {isLoading ? (
            <div className='flex justify-center items-center h-64'>
              <div className='animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600'></div>
            </div>
          ) : (
            <div className='bg-gray-50 dark:bg-slate-900 p-2 sm:p-4 lg:p-6'>
              {filteredOrgs?.length > 0 ? (
                <div className='grid grid-cols-1 md:grid-cols-2 lg:grid-cols-2 gap-6'>
                  {filteredOrgs.map(org => (
                    <OrganizationCard key={org.id} org={org} />
                  ))}
                </div>
              ) : (
                <div className='text-center py-12 bg-white dark:bg-slate-800 rounded-lg border border-dashed border-gray-300 dark:border-slate-700'>
                  <Award className='mx-auto h-12 w-12 text-gray-400 dark:text-slate-500' />
                  <h3 className='mt-2 text-sm font-medium text-gray-900 dark:text-slate-100'>
                    No organizations found
                  </h3>
                  <p className='mt-1 text-sm text-gray-500 dark:text-slate-400'>
                    {searchTerm
                      ? `No organizations matching "${searchTerm}"`
                      : 'There are no diving organizations in the system yet.'}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </>
  );
};

export default DivingOrganizationsPage;
