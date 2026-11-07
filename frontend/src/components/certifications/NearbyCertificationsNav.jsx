import { CheckCircle2, Globe, Navigation } from 'lucide-react';
import React, { useState } from 'react';
import { Link } from 'react-router-dom';

export const TRACK_ACCENTS = {
  recreational: {
    borderLeft: 'border-l-[3.5px] border-l-[#0284c7]',
    badgeBg: 'bg-sky-50 dark:bg-sky-950/60',
    badgeText: 'text-sky-700 dark:text-sky-300',
    badgeBorder: 'border-sky-200 dark:border-sky-800',
    activeCard: 'bg-sky-50/70 dark:bg-sky-950/40 border-sky-500 dark:border-sky-500',
    activeTag: 'bg-[#0284c7] text-white',
    activeText: 'text-sky-600 dark:text-sky-400',
    activeDivider: 'border-sky-200 dark:border-sky-900/60',
    dotColor: '#0284c7',
    name: 'Recreational',
    fullName: 'Recreational Core',
  },
  foundations: {
    borderLeft: 'border-l-[3.5px] border-l-[#06b6d4]',
    badgeBg: 'bg-cyan-50 dark:bg-cyan-950/60',
    badgeText: 'text-cyan-700 dark:text-cyan-300',
    badgeBorder: 'border-cyan-200 dark:border-cyan-800',
    activeCard: 'bg-cyan-50/70 dark:bg-cyan-950/40 border-cyan-500 dark:border-cyan-500',
    activeTag: 'bg-[#06b6d4] text-white',
    activeText: 'text-cyan-600 dark:text-cyan-400',
    activeDivider: 'border-cyan-200 dark:border-cyan-900/60',
    dotColor: '#06b6d4',
    name: 'Foundations',
    fullName: 'Foundations & Primers',
  },
  specialty: {
    borderLeft: 'border-l-[3.5px] border-l-[#64748b]',
    badgeBg: 'bg-slate-100 dark:bg-slate-800',
    badgeText: 'text-slate-700 dark:text-slate-300',
    badgeBorder: 'border-slate-200 dark:border-slate-700',
    activeCard: 'bg-slate-100/70 dark:bg-slate-900/50 border-slate-500 dark:border-slate-500',
    activeTag: 'bg-[#64748b] text-white',
    activeText: 'text-slate-600 dark:text-slate-400',
    activeDivider: 'border-slate-200 dark:border-slate-800',
    dotColor: '#64748b',
    name: 'Specialty',
    fullName: 'Specialties & Skills',
  },
  technical: {
    borderLeft: 'border-l-[3.5px] border-l-[#dc2626]',
    badgeBg: 'bg-rose-50 dark:bg-rose-950/60',
    badgeText: 'text-rose-700 dark:text-rose-300',
    badgeBorder: 'border-rose-200 dark:border-rose-800',
    activeCard: 'bg-rose-50/70 dark:bg-rose-950/40 border-rose-500 dark:border-rose-500',
    activeTag: 'bg-[#dc2626] text-white',
    activeText: 'text-rose-600 dark:text-rose-400',
    activeDivider: 'border-rose-200 dark:border-rose-900/60',
    dotColor: '#dc2626',
    name: 'Technical',
    fullName: 'Technical Open Circuit',
  },
  professional: {
    borderLeft: 'border-l-[3.5px] border-l-[#059669]',
    badgeBg: 'bg-emerald-50 dark:bg-emerald-950/60',
    badgeText: 'text-emerald-700 dark:text-emerald-300',
    badgeBorder: 'border-emerald-200 dark:border-emerald-800',
    activeCard:
      'bg-emerald-50/70 dark:bg-emerald-950/40 border-emerald-500 dark:border-emerald-500',
    activeTag: 'bg-[#059669] text-white',
    activeText: 'text-emerald-600 dark:text-emerald-400',
    activeDivider: 'border-emerald-200 dark:border-emerald-900/60',
    dotColor: '#059669',
    name: 'Professional',
    fullName: 'Professional Leadership',
  },
  overhead: {
    borderLeft: 'border-l-[3.5px] border-l-[#d97706]',
    badgeBg: 'bg-amber-50 dark:bg-amber-950/60',
    badgeText: 'text-amber-700 dark:text-amber-300',
    badgeBorder: 'border-amber-200 dark:border-amber-800',
    activeCard: 'bg-amber-50/70 dark:bg-amber-950/40 border-amber-500 dark:border-amber-500',
    activeTag: 'bg-[#d97706] text-white',
    activeText: 'text-amber-600 dark:text-amber-400',
    activeDivider: 'border-amber-200 dark:border-amber-900/60',
    dotColor: '#d97706',
    name: 'Cave / Overhead',
    fullName: 'Overhead / Cave',
  },
  ccr: {
    borderLeft: 'border-l-[3.5px] border-l-[#8b5cf6]',
    badgeBg: 'bg-purple-50 dark:bg-purple-950/60',
    badgeText: 'text-purple-700 dark:text-purple-300',
    badgeBorder: 'border-purple-200 dark:border-purple-800',
    activeCard: 'bg-purple-50/70 dark:bg-purple-950/40 border-purple-500 dark:border-purple-500',
    activeTag: 'bg-[#8b5cf6] text-white',
    activeText: 'text-purple-600 dark:text-purple-400',
    activeDivider: 'border-purple-200 dark:border-purple-900/60',
    dotColor: '#8b5cf6',
    name: 'Rebreather',
    fullName: 'Rebreather (CCR & SCR)',
  },
  sidemount: {
    borderLeft: 'border-l-[3.5px] border-l-[#b45309]',
    badgeBg: 'bg-amber-50/80 dark:bg-amber-950/60',
    badgeText: 'text-amber-800 dark:text-amber-200',
    badgeBorder: 'border-amber-300 dark:border-amber-800',
    activeCard: 'bg-amber-50/70 dark:bg-amber-950/40 border-amber-600 dark:border-amber-600',
    activeTag: 'bg-[#b45309] text-white',
    activeText: 'text-amber-700 dark:text-amber-300',
    activeDivider: 'border-amber-200 dark:border-amber-900/60',
    dotColor: '#b45309',
    name: 'Sidemount',
    fullName: 'Sidemount Diving',
  },
  first_aid: {
    borderLeft: 'border-l-[3.5px] border-l-[#e11d48]',
    badgeBg: 'bg-rose-50 dark:bg-rose-950/60',
    badgeText: 'text-rose-700 dark:text-rose-300',
    badgeBorder: 'border-rose-200 dark:border-rose-800',
    activeCard: 'bg-rose-50/70 dark:bg-rose-950/40 border-rose-500 dark:border-rose-500',
    activeTag: 'bg-[#e11d48] text-white',
    activeText: 'text-rose-600 dark:text-rose-400',
    activeDivider: 'border-rose-200 dark:border-rose-900/60',
    dotColor: '#e11d48',
    name: 'First Aid',
    fullName: 'Emergency First Response',
  },
  gas_blending: {
    borderLeft: 'border-l-[3.5px] border-l-[#eab308]',
    badgeBg: 'bg-yellow-50 dark:bg-yellow-950/60',
    badgeText: 'text-yellow-800 dark:text-yellow-200',
    badgeBorder: 'border-yellow-200 dark:border-yellow-800',
    activeCard: 'bg-yellow-50/70 dark:bg-yellow-950/40 border-yellow-500 dark:border-yellow-500',
    activeTag: 'bg-[#eab308] text-white',
    activeText: 'text-yellow-700 dark:text-yellow-300',
    activeDivider: 'border-yellow-200 dark:border-yellow-900/60',
    dotColor: '#eab308',
    name: 'Gas Blending',
    fullName: 'Gas Blending & Service',
  },
};

export default function NearbyCertificationsNav({ orgSlug, nearbyData, currentCert }) {
  const [showCrossOrg, setShowCrossOrg] = useState(false);

  if (!nearbyData) return null;

  const currentOrgSlug = (orgSlug || '').toLowerCase();
  const allPrecursors = nearbyData.precursors || [];
  const allUnlocked = nearbyData.unlocked || [];

  const sameOrgPrecursors = allPrecursors.filter(
    p => (p.organization_slug || '').toLowerCase() === currentOrgSlug
  );
  const sameOrgUnlocked = allUnlocked.filter(
    u => (u.organization_slug || '').toLowerCase() === currentOrgSlug
  );

  const displayedPrecursors = showCrossOrg ? allPrecursors : sameOrgPrecursors;
  const displayedUnlocked = showCrossOrg ? allUnlocked : sameOrgUnlocked;

  const hasCrossOrg =
    allPrecursors.length > sameOrgPrecursors.length || allUnlocked.length > sameOrgUnlocked.length;

  const currentOrgAcronym = currentCert?.organization_acronym || currentOrgSlug.toUpperCase();
  const currentTrackMeta = TRACK_ACCENTS[currentCert?.track] || TRACK_ACCENTS.recreational;

  return (
    <div
      data-testid='nearby-nav'
      className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-5 shadow-sm'
    >
      <div className='flex items-center justify-between mb-3 flex-wrap gap-2'>
        <div className='flex items-center gap-2'>
          <Navigation className='w-4 h-4 text-blue-600 dark:text-sky-400' />
          <h3 className='text-xs sm:text-sm font-bold uppercase tracking-wider text-gray-700 dark:text-slate-300'>
            Progression Subway Neighborhood
          </h3>
        </div>

        {hasCrossOrg && (
          <button
            type='button'
            onClick={() => setShowCrossOrg(!showCrossOrg)}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
              showCrossOrg
                ? 'bg-blue-600 text-white shadow-xs'
                : 'bg-gray-100 dark:bg-slate-700 hover:bg-gray-200 dark:hover:bg-slate-600 text-gray-700 dark:text-slate-200 border border-gray-200 dark:border-slate-600'
            }`}
          >
            <Globe className='w-3.5 h-3.5' />
            <span>{showCrossOrg ? 'Showing All Agencies' : 'View Cross-Agency Paths'}</span>
            <span
              className={`ml-1 px-1.5 py-0.2 rounded-full text-[10px] font-bold ${
                showCrossOrg
                  ? 'bg-white/20 text-white'
                  : 'bg-gray-200 dark:bg-slate-800 text-gray-700 dark:text-slate-300'
              }`}
            >
              {showCrossOrg
                ? `${allPrecursors.length + allUnlocked.length}`
                : `${sameOrgPrecursors.length + sameOrgUnlocked.length}`}
            </span>
          </button>
        )}
      </div>

      <div className='grid grid-cols-1 md:grid-cols-3 gap-3 items-stretch'>
        {/* 1. Precursor Inflow */}
        <div className='p-3 rounded-xl bg-gray-50 dark:bg-slate-750 border border-gray-200 dark:border-slate-700 flex flex-col'>
          <div>
            <div className='text-[10px] font-bold uppercase tracking-wider text-rose-600 dark:text-rose-400 flex items-center justify-between'>
              <span className='flex items-center gap-1'>
                <span>&#9664;</span>
                <span>Required Precursors</span>
              </span>
              <span className='text-[9px] font-semibold text-gray-400 dark:text-slate-400'>
                {showCrossOrg ? 'All Agencies' : `${currentOrgAcronym} Only`}
              </span>
            </div>

            {displayedPrecursors.length > 0 && (
              <div className='mt-2 mb-1 px-2 py-1 rounded-md bg-rose-50/80 dark:bg-rose-950/40 border border-rose-200/70 dark:border-rose-900/60 text-[10px] text-rose-800 dark:text-rose-300 font-medium flex items-center justify-between'>
                <span className='font-bold flex items-center gap-1.5'>
                  <span className='w-1.5 h-1.5 rounded-full bg-rose-500 inline-block shrink-0' />
                  <span>
                    {showCrossOrg
                      ? 'Cross-Agency Equivalents:'
                      : displayedPrecursors.length === 1
                        ? 'Mandatory Precursor:'
                        : 'Core Prerequisites:'}
                  </span>
                </span>
                <span className='text-[9px] uppercase tracking-wider text-rose-600 dark:text-rose-400 font-semibold'>
                  {showCrossOrg
                    ? 'Alternative Options'
                    : displayedPrecursors.length === 1
                      ? '1 Required'
                      : `${displayedPrecursors.length} Required`}
                </span>
              </div>
            )}
          </div>

          <div className='mt-2 space-y-1.5'>
            {displayedPrecursors.length === 0 ? (
              <div className='p-3 text-center rounded-lg bg-white/60 dark:bg-slate-800/60 border border-gray-200/60 dark:border-slate-700'>
                <p className='text-xs text-gray-500 dark:text-slate-400 italic'>
                  {allPrecursors.length > 0 && !showCrossOrg
                    ? `No direct ${currentOrgAcronym} precursors.`
                    : 'Entry-level course (No prior dive agency cert required).'}
                </p>
                {allPrecursors.length > 0 && !showCrossOrg && (
                  <button
                    type='button'
                    onClick={() => setShowCrossOrg(true)}
                    className='mt-1 text-[11px] font-semibold text-blue-600 dark:text-sky-400 hover:underline cursor-pointer'
                  >
                    View {allPrecursors.length} cross-agency prerequisite(s) &rarr;
                  </button>
                )}
              </div>
            ) : (
              displayedPrecursors.map(p => {
                const targetOrg = p.organization_slug || orgSlug;
                const orgBadge =
                  p.organization_acronym ||
                  (p.organization_name ? p.organization_name.slice(0, 4) : orgSlug.toUpperCase());
                const trackMeta = TRACK_ACCENTS[p.track] || TRACK_ACCENTS.recreational;

                return (
                  <Link
                    key={p.id}
                    to={`/resources/diving-organizations/${targetOrg}/certifications/${p.slug || p.id}`}
                    className={`flex items-center gap-2 p-2 rounded-lg bg-white dark:bg-slate-700 hover:border-blue-300 dark:hover:border-sky-500 border border-gray-200 dark:border-slate-600 ${trackMeta.borderLeft} transition-all`}
                  >
                    <div className='w-6 h-6 rounded bg-gray-50 dark:bg-slate-800 border border-gray-200 dark:border-slate-600 p-0.5 flex items-center justify-center shrink-0 overflow-hidden shadow-2xs'>
                      {p.organization_logo_url ? (
                        <img
                          src={p.organization_logo_url}
                          alt={orgBadge}
                          className='w-full h-full object-contain'
                          onError={e => {
                            e.currentTarget.style.display = 'none';
                          }}
                        />
                      ) : (
                        <span className='text-[8px] font-bold text-gray-600 dark:text-slate-300'>
                          {orgBadge}
                        </span>
                      )}
                    </div>
                    <div className='min-w-0 flex-1'>
                      <div className='flex items-center gap-1.5 flex-wrap'>
                        <span className='px-1 py-0.2 rounded text-[9px] font-extrabold uppercase bg-gray-100 dark:bg-slate-800 text-gray-600 dark:text-slate-300'>
                          {orgBadge}
                        </span>
                        <span
                          className={`px-1.5 py-0.2 rounded text-[8px] font-bold border ${trackMeta.badgeBg} ${trackMeta.badgeText} ${trackMeta.badgeBorder}`}
                        >
                          {trackMeta.name}
                        </span>
                        <span className='text-xs font-semibold text-gray-900 dark:text-slate-100 hover:text-blue-600 dark:hover:text-sky-400 truncate'>
                          {p.name}
                        </span>
                      </div>
                      <div className='text-[10px] text-gray-500 dark:text-slate-400 mt-0.5'>
                        {p.max_depth || (p.max_depth_meters ? `${p.max_depth_meters}m` : '')}
                      </div>
                    </div>
                  </Link>
                );
              })
            )}
          </div>
        </div>

        {/* 2. Active Current Node with Dynamic Subway Track Styling */}
        <div
          className={`p-3.5 rounded-xl border-2 shadow-sm flex flex-col justify-between ${currentTrackMeta.activeCard}`}
        >
          <div>
            <div
              className={`text-[10px] font-extrabold uppercase tracking-wider flex items-center justify-between ${currentTrackMeta.activeText}`}
            >
              <span className='flex items-center gap-1.5'>
                <span
                  className='w-2 h-2 rounded-full inline-block shrink-0'
                  style={{ backgroundColor: currentTrackMeta.dotColor }}
                />
                <span>{currentTrackMeta.fullName} Line</span>
              </span>
              <span
                className={`px-1.5 py-0.2 rounded text-[9px] font-bold ${currentTrackMeta.activeTag}`}
              >
                Active
              </span>
            </div>
            <div className='mt-2 text-sm sm:text-base font-black text-gray-950 dark:text-slate-100'>
              {currentCert?.name}
            </div>
            <div className={`text-xs mt-1 font-semibold ${currentTrackMeta.activeText}`}>
              {currentCert?.max_depth ||
                (currentCert?.max_depth_meters ? `${currentCert.max_depth_meters}m` : '')}{' '}
              • {currentCert?.gases || currentCert?.bottom_gas_type || 'Air'}
            </div>
          </div>

          <div
            className={`mt-3 pt-2 border-t flex items-center justify-between text-[11px] font-semibold ${currentTrackMeta.activeDivider} ${currentTrackMeta.activeText}`}
          >
            <span>Viewing Specifications</span>
            <CheckCircle2 className='w-3.5 h-3.5' />
          </div>
        </div>

        {/* 3. Downstream Outflow */}
        <div className='p-3 rounded-xl bg-gray-50 dark:bg-slate-750 border border-gray-200 dark:border-slate-700 flex flex-col'>
          <div>
            <div className='text-[10px] font-bold uppercase tracking-wider text-emerald-600 dark:text-emerald-400 flex items-center justify-between'>
              <span className='flex items-center gap-1'>
                <span>Future Paths Unlocked</span>
                <span>&#9654;</span>
              </span>
              <span className='text-[9px] font-semibold text-gray-400 dark:text-slate-400'>
                {showCrossOrg ? 'All Agencies' : `${currentOrgAcronym} Only`}
              </span>
            </div>

            {displayedUnlocked.length > 0 && (
              <div className='mt-2 mb-1 px-2 py-1 rounded-md bg-emerald-50/80 dark:bg-emerald-950/40 border border-emerald-200/70 dark:border-emerald-900/60 text-[10px] text-emerald-800 dark:text-emerald-300 font-medium flex items-center justify-between'>
                <span className='font-bold flex items-center gap-1.5'>
                  <span className='w-1.5 h-1.5 rounded-full bg-emerald-500 inline-block shrink-0' />
                  <span>Next Milestones Unlocked:</span>
                </span>
                <span className='text-[9px] uppercase tracking-wider text-emerald-600 dark:text-emerald-400 font-semibold'>
                  Choose Any
                </span>
              </div>
            )}
          </div>

          <div className='mt-2 space-y-1.5'>
            {displayedUnlocked.length === 0 ? (
              <div className='p-3 text-center rounded-lg bg-white/60 dark:bg-slate-800/60 border border-gray-200/60 dark:border-slate-700'>
                <p className='text-xs text-gray-500 dark:text-slate-400 italic'>
                  {allUnlocked.length > 0 && !showCrossOrg
                    ? `No direct ${currentOrgAcronym} unlocked courses.`
                    : 'Terminal or specialty certification milestone.'}
                </p>
                {allUnlocked.length > 0 && !showCrossOrg && (
                  <button
                    type='button'
                    onClick={() => setShowCrossOrg(true)}
                    className='mt-1 text-[11px] font-semibold text-blue-600 dark:text-sky-400 hover:underline cursor-pointer'
                  >
                    View {allUnlocked.length} cross-agency path(s) &rarr;
                  </button>
                )}
              </div>
            ) : (
              displayedUnlocked.map(u => {
                const targetOrg = u.organization_slug || orgSlug;
                const orgBadge =
                  u.organization_acronym ||
                  (u.organization_name ? u.organization_name.slice(0, 4) : orgSlug.toUpperCase());
                const trackMeta = TRACK_ACCENTS[u.track] || TRACK_ACCENTS.recreational;

                return (
                  <Link
                    key={u.id}
                    to={`/resources/diving-organizations/${targetOrg}/certifications/${u.slug || u.id}`}
                    className={`flex items-center gap-2 p-2 rounded-lg bg-white dark:bg-slate-700 hover:border-blue-300 dark:hover:border-sky-500 border border-gray-200 dark:border-slate-600 ${trackMeta.borderLeft} transition-all`}
                  >
                    <div className='w-6 h-6 rounded bg-gray-50 dark:bg-slate-800 border border-gray-200 dark:border-slate-600 p-0.5 flex items-center justify-center shrink-0 overflow-hidden shadow-2xs'>
                      {u.organization_logo_url ? (
                        <img
                          src={u.organization_logo_url}
                          alt={orgBadge}
                          className='w-full h-full object-contain'
                          onError={e => {
                            e.currentTarget.style.display = 'none';
                          }}
                        />
                      ) : (
                        <span className='text-[8px] font-bold text-gray-600 dark:text-slate-300'>
                          {orgBadge}
                        </span>
                      )}
                    </div>
                    <div className='min-w-0 flex-1'>
                      <div className='flex items-center gap-1.5 flex-wrap'>
                        <span className='px-1 py-0.2 rounded text-[9px] font-extrabold uppercase bg-gray-100 dark:bg-slate-800 text-gray-600 dark:text-slate-300'>
                          {orgBadge}
                        </span>
                        <span
                          className={`px-1.5 py-0.2 rounded text-[8px] font-bold border ${trackMeta.badgeBg} ${trackMeta.badgeText} ${trackMeta.badgeBorder}`}
                        >
                          {trackMeta.name}
                        </span>
                        <span className='text-xs font-semibold text-gray-900 dark:text-slate-100 hover:text-blue-600 dark:hover:text-sky-400 truncate'>
                          {u.name}
                        </span>
                      </div>
                      <div className='text-[10px] text-gray-500 dark:text-slate-400 mt-0.5'>
                        {u.max_depth || (u.max_depth_meters ? `${u.max_depth_meters}m` : '')}
                      </div>
                    </div>
                  </Link>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
