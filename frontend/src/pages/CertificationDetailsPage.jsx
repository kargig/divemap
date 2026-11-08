import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  CheckCircle,
  ExternalLink,
  Layers,
  Scale,
  ShieldCheck,
  Sparkles,
  Edit3,
  Send,
} from 'lucide-react';
import React, { useState } from 'react';
import { Helmet } from 'react-helmet-async';
import toast from 'react-hot-toast';
import { useQuery } from 'react-query';
import { Link, useParams } from 'react-router-dom';

import api from '../api';
import CertificationTacticalHud from '../components/certifications/CertificationTacticalHud';
import NearbyCertificationsNav, {
  TRACK_ACCENTS,
} from '../components/certifications/NearbyCertificationsNav';
import OrganizationLogo from '../components/OrganizationLogo';
import { AuthContext } from '../contexts/AuthContext';

export default function CertificationDetailsPage() {
  const { orgSlug, certSlug } = useParams();
  const auth = React.useContext(AuthContext);
  const user = auth?.user || null;

  // Fetch certification details
  const {
    data: cert,
    isLoading: isCertLoading,
    error: certError,
  } = useQuery({
    queryKey: ['certification-detail', orgSlug, certSlug],
    queryFn: async () => {
      const response = await api.get(
        `/api/v1/diving-organizations/${orgSlug}/certifications/${certSlug}`
      );
      return response.data;
    },
    enabled: !!orgSlug && !!certSlug,
  });

  // Fetch nearby subway line slice
  const { data: nearbyData, isLoading: isNearbyLoading } = useQuery({
    queryKey: ['certification-nearby', orgSlug, certSlug],
    queryFn: async () => {
      const response = await api.get(
        `/api/v1/diving-organizations/${orgSlug}/certifications/${certSlug}/nearby`
      );
      return response.data;
    },
    enabled: !!orgSlug && !!certSlug,
  });

  if (isCertLoading) {
    return (
      <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-6'>
        <div className='animate-pulse space-y-4'>
          <div className='h-8 w-48 bg-gray-200 dark:bg-slate-700 rounded'></div>
          <div className='h-32 bg-gray-100 dark:bg-slate-800 rounded-2xl'></div>
          <div className='grid grid-cols-4 gap-4'>
            <div className='h-24 bg-gray-100 dark:bg-slate-800 rounded-xl'></div>
            <div className='h-24 bg-gray-100 dark:bg-slate-800 rounded-xl'></div>
            <div className='h-24 bg-gray-100 dark:bg-slate-800 rounded-xl'></div>
            <div className='h-24 bg-gray-100 dark:bg-slate-800 rounded-xl'></div>
          </div>
        </div>
      </div>
    );
  }

  if (certError || !cert) {
    return (
      <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-4 py-12 text-center'>
        <h2 className='text-2xl font-bold text-gray-900 dark:text-slate-100'>
          Certification Not Found
        </h2>
        <p className='text-gray-500 dark:text-slate-400 mt-2'>
          Could not find certification &quot;{certSlug}&quot; under &quot;{orgSlug}&quot;.
        </p>
        <Link
          to={`/resources/diving-organizations/${orgSlug}`}
          className='inline-block mt-4 text-blue-600 dark:text-sky-400 hover:underline'
        >
          Back to Organization Page
        </Link>
      </div>
    );
  }

  const pageTitle = `${cert.name} (${cert.max_depth || `${cert.max_depth_meters}m`}) Specification & Prerequisites | Divemap`;
  const pageDescription =
    cert.prerequisites ||
    `Official technical requirements, maximum operating depth (${cert.max_depth || `${cert.max_depth_meters}m`}), breathing gases, and unlocked progression paths for ${cert.name}.`;

  return (
    <div
      data-testid='certification-details-page'
      className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-4 sm:py-6 space-y-6'
    >
      <Helmet>
        <title>{pageTitle}</title>
        <meta name='description' content={pageDescription} />
        <link
          rel='canonical'
          href={`/resources/diving-organizations/${orgSlug}/certifications/${certSlug}`}
        />
      </Helmet>

      {/* Breadcrumb Navigation */}
      <nav className='flex items-center space-x-2 text-xs sm:text-sm text-gray-500 dark:text-slate-400 px-3 sm:px-0'>
        <Link
          to='/resources/diving-organizations'
          className='hover:text-blue-600 dark:hover:text-sky-400'
        >
          Diving Organizations
        </Link>
        <span>&gt;</span>
        <Link
          to={`/resources/diving-organizations/${orgSlug}`}
          className='hover:text-blue-600 dark:hover:text-sky-400'
        >
          {orgSlug.toUpperCase()}
        </Link>
        <span>&gt;</span>
        <span className='text-gray-900 dark:text-slate-200 font-medium'>{cert.name}</span>
      </nav>

      {/* Superseded / Legacy Alert Banner */}
      {cert.status === 'superseded' && (
        <div className='p-4 rounded-xl sm:rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800 flex items-start gap-3 text-amber-900 dark:text-amber-200'>
          <AlertTriangle className='w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5' />
          <div className='text-xs sm:text-sm'>
            <div className='font-bold'>Legacy / Superseded Standard</div>
            <p className='mt-0.5'>
              This certification standard was updated or superseded
              {cert.version_year ? ` around ${cert.version_year}` : ''}. Divers holding this card
              remain certified under its grandfathered operational envelope.
              {cert.superseded_by && (
                <span className='ml-1 font-semibold'>
                  Active modern replacement:{' '}
                  <Link
                    to={`/resources/diving-organizations/${orgSlug}/certifications/${cert.superseded_by.slug || cert.superseded_by.id}`}
                    className='underline hover:text-amber-700 dark:hover:text-amber-100'
                  >
                    {cert.superseded_by.name} &rarr;
                  </Link>
                </span>
              )}
            </p>
          </div>
        </div>
      )}

      {/* Header Profile Title Block */}
      <div className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-6 shadow-sm'>
        <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
          <div>
            <div className='flex items-center flex-wrap gap-2 mb-2'>
              <span className='px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300'>
                {orgSlug.toUpperCase()}
              </span>
              {(() => {
                const trackKey = cert.track || 'recreational';
                const trackMeta = TRACK_ACCENTS[trackKey] || TRACK_ACCENTS.recreational;
                return (
                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-bold border ${trackMeta.badgeBg} ${trackMeta.badgeText} ${trackMeta.badgeBorder}`}
                  >
                    <span
                      className='w-2 h-2 rounded-full shrink-0'
                      style={{ backgroundColor: trackMeta.dotColor }}
                    />
                    <span>{trackMeta.fullName} Line</span>
                  </span>
                );
              })()}
              {cert.apparatus_type === 'closed_circuit_rebreather' && (
                <span className='px-2.5 py-0.5 rounded-full text-xs font-bold bg-purple-100 dark:bg-purple-900/60 text-purple-700 dark:text-purple-300'>
                  CCR Rebreather
                </span>
              )}
              {cert.overhead_environment && cert.overhead_environment !== 'open_water' && (
                <span className='px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-100 dark:bg-amber-900/60 text-amber-800 dark:text-amber-200'>
                  {cert.overhead_environment.toUpperCase()}
                </span>
              )}
              {cert.iso_standard && (
                <span className='px-2 py-0.5 rounded text-[11px] font-mono bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'>
                  {cert.iso_standard}
                </span>
              )}
              {cert.official_reference_url && (
                <a
                  href={cert.official_reference_url}
                  target='_blank'
                  rel='noopener noreferrer'
                  className='inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800 hover:bg-blue-100 dark:hover:bg-blue-900/60 transition-colors'
                  title='Visit official agency course specification'
                >
                  <ExternalLink className='w-3 h-3' />
                  <span>Official course link</span>
                </a>
              )}
            </div>

            <h1 className='text-2xl sm:text-3xl font-black text-gray-900 dark:text-slate-100'>
              {cert.name}
            </h1>
            <p className='text-xs sm:text-sm text-gray-600 dark:text-slate-300 mt-1.5 max-w-2xl leading-relaxed'>
              {cert.course_summary ||
                cert.dive_center_notes ||
                `Official ${orgSlug.toUpperCase()} curriculum certification for depths up to ${cert.max_depth || 'standard depths'}.`}
            </p>
          </div>

          <div className='flex items-center gap-2'>
            {user && (
              <Link
                to={`/resources/diving-organizations/${orgSlug}/certifications/${certSlug}/edit`}
                className='flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs sm:text-sm font-semibold border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 hover:bg-gray-50 dark:hover:bg-slate-600 text-gray-700 dark:text-slate-200 transition-colors'
                title={
                  user.is_admin || user.is_moderator
                    ? 'Edit this certification'
                    : 'Suggest a correction to this certification'
                }
              >
                <Edit3 className='w-4 h-4' />
                <span>
                  {user.is_admin || user.is_moderator ? 'Edit Certification' : 'Suggest Edit'}
                </span>
              </Link>
            )}
            <Link
              to={`/resources/certifications/compare?certs=${cert.slug}`}
              className='flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs sm:text-sm font-semibold bg-blue-600 hover:bg-blue-700 text-white shadow-sm transition-colors'
            >
              <Scale className='w-4 h-4' />
              <span>Compare with Other Agencies</span>
            </Link>
          </div>
        </div>
      </div>

      {/* Option A: Tactical HUD */}
      <CertificationTacticalHud cert={cert} />

      {/* Micro Nearby Subway Line */}
      <NearbyCertificationsNav orgSlug={orgSlug} nearbyData={nearbyData} currentCert={cert} />

      {/* 2 Detailed Content Columns */}
      <div className='grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-6 items-stretch'>
        {/* Panel 1: Required Entry Gates */}
        <div className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-5 shadow-sm flex flex-col justify-between'>
          <div>
            <div className='flex items-center gap-2 pb-3 border-b border-gray-100 dark:border-slate-700 text-rose-600 dark:text-rose-400'>
              <ShieldCheck className='w-5 h-5' />
              <h3 className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 uppercase tracking-wide'>
                1. Required Entry Gates
              </h3>
            </div>

            <div className='mt-4 space-y-3 text-xs sm:text-sm'>
              <div className='flex items-start gap-2'>
                <span className='font-bold text-gray-700 dark:text-slate-300 w-24 shrink-0'>
                  Age Limit:
                </span>
                <span className='text-gray-900 dark:text-slate-100'>
                  Minimum {cert.min_age || 15} years old
                </span>
              </div>

              <div className='flex items-start gap-2'>
                <span className='font-bold text-gray-700 dark:text-slate-300 w-24 shrink-0'>
                  Logged Dives:
                </span>
                <span className='text-gray-900 dark:text-slate-100'>
                  {cert.min_logged_dives > 0
                    ? `${cert.min_logged_dives} logged dives minimum`
                    : (cert.progression_order || 0) <= 50
                      ? 'None (Entry-level)'
                      : 'Refer to prerequisites summary'}
                </span>
              </div>

              {cert.min_ccr_hours > 0 && (
                <div className='flex items-start gap-2'>
                  <span className='font-bold text-gray-700 dark:text-slate-300 w-24 shrink-0'>
                    CCR Hours:
                  </span>
                  <span className='text-purple-600 dark:text-purple-400 font-semibold'>
                    {cert.min_ccr_hours} hours on unit
                  </span>
                </div>
              )}

              {cert.course_duration && (
                <div className='flex items-start gap-2 pt-2 border-t border-gray-100 dark:border-slate-700/60'>
                  <span className='font-bold text-gray-700 dark:text-slate-300 w-24 shrink-0'>
                    Duration:
                  </span>
                  <span className='text-gray-900 dark:text-slate-100 font-medium'>
                    {cert.course_duration}
                  </span>
                </div>
              )}

              {cert.min_training_dives > 0 && (
                <div className='flex items-start gap-2'>
                  <span className='font-bold text-gray-700 dark:text-slate-300 w-24 shrink-0'>
                    Training Dives:
                  </span>
                  <span className='text-gray-900 dark:text-slate-100 font-medium'>
                    {cert.min_training_dives} in-water dives
                  </span>
                </div>
              )}

              {cert.classroom_hours && (
                <div className='flex items-start gap-2'>
                  <span className='font-bold text-gray-700 dark:text-slate-300 w-24 shrink-0'>
                    Theory Hours:
                  </span>
                  <span className='text-gray-900 dark:text-slate-100 font-medium'>
                    {cert.classroom_hours} hours classroom & practical
                  </span>
                </div>
              )}

              {cert.dive_experience_conditions && (
                <div className='p-2.5 rounded-lg bg-gray-50 dark:bg-slate-750 border border-gray-200 dark:border-slate-700 text-gray-700 dark:text-slate-300'>
                  <span className='font-bold block mb-1 text-gray-900 dark:text-slate-100'>
                    Experience Breakdown:
                  </span>
                  {cert.dive_experience_conditions}
                </div>
              )}

              {cert.special_entry_requirements && (
                <div className='p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-xs'>
                  <span className='font-bold block mb-1'>Special Preconditions:</span>
                  {cert.special_entry_requirements}
                </div>
              )}

              <div className='pt-2'>
                <span className='font-bold text-gray-700 dark:text-slate-300 block mb-1'>
                  Prerequisites Summary:
                </span>
                <p className='text-gray-600 dark:text-slate-300 leading-relaxed bg-gray-50 dark:bg-slate-750 p-2.5 rounded-lg border border-gray-200 dark:border-slate-700'>
                  {cert.prerequisites || 'Direct open water entry.'}
                </p>
              </div>

              <div className='p-2.5 rounded-lg bg-blue-50/70 dark:bg-slate-750 border border-blue-200/60 dark:border-slate-700 text-xs text-blue-900 dark:text-sky-200'>
                <span className='font-bold block mb-0.5 text-blue-800 dark:text-sky-300'>
                  Prerequisite Fulfillment Rule:
                </span>
                Candidates must satisfy all listed entry courses from {orgSlug.toUpperCase()} (or
                recognized WRSTC/ISO international crossover equivalents), in addition to meeting
                the minimum age and logged dive experience requirements.
              </div>
            </div>
          </div>
        </div>

        {/* Panel 2: What This Qualifies You For */}
        <div className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-5 shadow-sm flex flex-col justify-between'>
          <div>
            <div className='flex items-center gap-2 pb-3 border-b border-gray-100 dark:border-slate-700 text-emerald-600 dark:text-emerald-400'>
              <CheckCircle className='w-5 h-5' />
              <h3 className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 uppercase tracking-wide'>
                2. Certified Qualifications
              </h3>
            </div>

            <div className='mt-4 space-y-3 text-xs sm:text-sm'>
              <ul className='space-y-2 text-gray-700 dark:text-slate-300'>
                {cert.qualifications_summary && Array.isArray(cert.qualifications_summary) ? (
                  cert.qualifications_summary.map((q, idx) => (
                    <li key={idx} className='flex items-start gap-2'>
                      <span className='text-emerald-500 font-bold shrink-0'>✓</span>
                      <span>{q}</span>
                    </li>
                  ))
                ) : (
                  <>
                    <li className='flex items-start gap-2'>
                      <span className='text-emerald-500 font-bold shrink-0'>✓</span>
                      <span>
                        Autonomous diving to a maximum depth of{' '}
                        {cert.max_depth || `${cert.max_depth_meters}m`}.
                      </span>
                    </li>
                    <li className='flex items-start gap-2'>
                      <span className='text-emerald-500 font-bold shrink-0'>✓</span>
                      <span>
                        Breathing gas handling:{' '}
                        {cert.gases || cert.bottom_gas_type || 'Standard Air'}.
                      </span>
                    </li>
                    <li className='flex items-start gap-2'>
                      <span className='text-emerald-500 font-bold shrink-0'>✓</span>
                      <span>
                        Decompression envelope: {cert.deco_time_limit || cert.deco_regime}.
                      </span>
                    </li>
                  </>
                )}
              </ul>

              {cert.dive_center_notes && (
                <div className='mt-4 p-2.5 rounded-lg bg-blue-50/50 dark:bg-slate-750 border border-blue-200/60 dark:border-slate-700 text-xs text-gray-700 dark:text-slate-300'>
                  <span className='font-bold block mb-1 text-blue-900 dark:text-sky-300'>
                    Dive Center Notes:
                  </span>
                  {cert.dive_center_notes}
                </div>
              )}

              {cert.official_reference_url && (
                <div className='mt-4 pt-3 border-t border-gray-100 dark:border-slate-700 flex items-center justify-between flex-wrap gap-2'>
                  <span className='font-semibold text-gray-500 dark:text-slate-400'>
                    Curriculum Specification:
                  </span>
                  <a
                    href={cert.official_reference_url}
                    target='_blank'
                    rel='noopener noreferrer'
                    className='text-blue-600 dark:text-sky-400 hover:underline font-semibold inline-flex items-center gap-1.5'
                  >
                    <span>Official course link</span>
                    <ExternalLink className='w-3.5 h-3.5' />
                  </a>
                </div>
              )}
            </div>
          </div>

          <div className='mt-6 pt-3 border-t border-gray-100 dark:border-slate-700'>
            <Link
              to={`/resources/certifications/compare?certs=${cert.slug}`}
              className='flex items-center justify-center gap-2 w-full py-2.5 px-3 rounded-xl bg-gray-100 dark:bg-slate-700 hover:bg-blue-600 hover:text-white dark:hover:bg-blue-600 text-gray-700 dark:text-slate-200 text-xs font-semibold transition-all'
            >
              <Scale className='w-3.5 h-3.5' />
              <span>Compare with Equivalent Cross-Agency Certifications</span>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
