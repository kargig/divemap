import * as PopoverPrimitive from '@radix-ui/react-popover';
import {
  Anchor,
  ArrowDownAZ,
  Award,
  Check,
  ChevronDown,
  Compass,
  Cpu,
  Flame,
  FlaskConical,
  HeartPulse,
  Layers,
  Milestone,
  Plus,
  Search,
  SlidersHorizontal,
  Sparkles,
  X,
} from 'lucide-react';
import PropTypes from 'prop-types';
import React, { useId, useMemo, useRef, useState } from 'react';

export const LEFT_TRACKS = [
  { id: 'recreational', name: 'Recreational Core', color: '#0284c7', icon: Anchor },
  { id: 'technical', name: 'Technical Open Circuit', color: '#dc2626', icon: Flame },
  { id: 'ccr', name: 'Rebreathers (CCR & SCR)', color: '#8b5cf6', icon: Cpu },
  { id: 'overhead', name: 'Overhead Environments', color: '#d97706', icon: Milestone },
  { id: 'sidemount', name: 'Sidemount Diving', color: '#b45309', icon: SlidersHorizontal },
];

export const RIGHT_TRACKS = [
  { id: 'foundations', name: 'Foundations & Primers', color: '#06b6d4', icon: Layers },
  { id: 'first_aid', name: 'Emergency First Response', color: '#e11d48', icon: HeartPulse },
  { id: 'gas_blending', name: 'Gas Blending & Service', color: '#eab308', icon: FlaskConical },
  { id: 'specialty', name: 'Specialties & Skills', color: '#64748b', icon: Sparkles },
  { id: 'professional', name: 'Professional Leadership', color: '#059669', icon: Award },
];

export const PROGRESSION_TRACKS = [
  { id: 'all', name: 'All Lines', color: '#475569', icon: Compass },
  ...LEFT_TRACKS,
  ...RIGHT_TRACKS,
];

const TRACK_ORDER_MAP = {
  recreational: 10,
  technical: 20,
  ccr: 30,
  overhead: 40,
  sidemount: 50,
  foundations: 60,
  first_aid: 70,
  gas_blending: 80,
  specialty: 90,
  professional: 100,
};

function getTrackId(cert) {
  // 1. Authoritative track from database / curriculum
  if (cert.track && TRACK_ORDER_MAP[cert.track]) {
    return cert.track;
  }

  const cat = (cert.category || '').toLowerCase();
  const name = (cert.name || '').toLowerCase();

  // 2. Overhead & Cave
  if (
    cat.includes('cave') ||
    cat.includes('cavern') ||
    cat.includes('overhead') ||
    cat.includes('mine') ||
    name.includes('cave') ||
    name.includes('cavern') ||
    name.includes('mine') ||
    (name.includes('wreck') &&
      (name.includes('penetration') || name.includes('technical') || name.includes('xr')))
  ) {
    return 'overhead';
  }

  // 4. Professional Leadership
  if (
    cat.includes('professional') ||
    cat.includes('instructor') ||
    cat.includes('leadership') ||
    name.includes('divemaster') ||
    name.includes('dive guide') ||
    name.includes('assistant instructor') ||
    (name.includes('instructor') && !cat.includes('specialt'))
  ) {
    return 'professional';
  }

  // 5. Technical Open Circuit
  const regime = (cert.deco_regime || '').toLowerCase();
  const isDeco =
    Boolean(cert.staged_decompression_allowed) || (regime !== '' && regime !== 'no_decompression');

  if (
    isDeco ||
    cat.includes('technical') ||
    cat.includes('tecrec') ||
    cat.includes('extended range') ||
    name.includes('tec ') ||
    name.includes('trimix') ||
    name.includes('deco') ||
    name.includes('helitrox')
  ) {
    return 'technical';
  }

  // 6. Foundations
  if (cat.includes('foundations') || cat.includes('primers') || name.includes('fundamentals')) {
    return 'foundations';
  }

  // 7. Specialties
  if (cat.includes('specialt') || cert.equivalency_tier === 'specialty') {
    return 'specialty';
  }

  return 'recreational';
}

function getTrackDisplayName(trackId) {
  const match = PROGRESSION_TRACKS.find(t => t.id === trackId);
  return match ? match.name : 'Recreational Core';
}

function getTrackColor(trackId) {
  const match = PROGRESSION_TRACKS.find(t => t.id === trackId);
  return match?.color || '#0284c7';
}

const DEPTH_FEET_MAP = {
  5: 16,
  6: 20,
  10: 33,
  12: 40,
  18: 60,
  20: 65,
  21: 70,
  30: 100,
  39: 130,
  40: 130,
  42: 140,
  45: 145,
  48: 160,
  50: 165,
  51: 170,
  60: 200,
  75: 245,
  100: 330,
};

function formatDepthBadge(maxDepth, maxDepthMeters) {
  if (!maxDepth && !maxDepthMeters) return null;
  const lower = (maxDepth || '').toLowerCase();
  if (lower.includes('ft')) return maxDepth;
  if (lower.includes('surface') || lower.includes('varies') || lower.includes('n/a')) {
    return maxDepth;
  }
  const meters = maxDepthMeters || parseInt(maxDepth, 10);
  if (!meters) return maxDepth;
  const feet = DEPTH_FEET_MAP[meters] || Math.round(meters * 3.28084);
  if (lower.includes('pool')) {
    return `${meters}m (${feet}ft / Pool)`;
  }
  return `${meters}m (${feet}ft)`;
}

export default function CertificationSelector({
  availableCerts = [],
  selectedSlugs = [],
  selectedHeaders = [],
  onAddCert,
  onRemoveCert,
  maxCerts = 4,
  isOpen: controlledIsOpen,
  onOpenChange: controlledOnOpenChange,
}) {
  const [internalIsOpen, setInternalIsOpen] = useState(false);
  const isControlled = controlledIsOpen !== undefined;
  const isOpen = isControlled ? controlledIsOpen : internalIsOpen;
  const setIsOpen = isControlled ? controlledOnOpenChange : setInternalIsOpen;

  const [searchTerm, setSearchTerm] = useState('');
  const [selectedOrgFilter, setSelectedOrgFilter] = useState('ALL');
  const [selectedTrackFilter, setSelectedTrackFilter] = useState('all');
  const [sortMode, setSortMode] = useState('PROGRESSION'); // 'PROGRESSION' or 'ALPHABETICAL'
  const searchInputId = useId();
  const triggerRef = useRef(null);

  const handleOpenChange = nextOpen => {
    if (nextOpen && triggerRef.current) {
      const rect = triggerRef.current.getBoundingClientRect();
      if (rect.top < 84 || window.innerHeight - rect.bottom < 380) {
        if (typeof triggerRef.current.scrollIntoView === 'function') {
          triggerRef.current.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }
    }
    setIsOpen(nextOpen);
  };

  const certsList = useMemo(() => {
    return Array.isArray(availableCerts) ? availableCerts : [];
  }, [availableCerts]);

  // Extract unique organizations from available certs
  const organizations = useMemo(() => {
    const orgMap = new Map();
    certsList.forEach(cert => {
      const acronym = cert?.organization_acronym || 'OTHER';
      if (!orgMap.has(acronym)) {
        orgMap.set(acronym, cert?.organization_name || acronym);
      }
    });
    return Array.from(orgMap.entries()).map(([acronym, name]) => ({
      acronym,
      name,
    }));
  }, [certsList]);

  // Count courses per track for preview stickers
  const trackCounts = useMemo(() => {
    const counts = { all: certsList.length };
    certsList.forEach(cert => {
      const tid = getTrackId(cert);
      counts[tid] = (counts[tid] || 0) + 1;
    });
    return counts;
  }, [certsList]);

  // Set of selected IDs to determine if a course is currently compared without cross-agency slug collisions
  const selectedIdSet = useMemo(() => {
    const idSet = new Set();
    // 1. Exact match from selectedHeaders
    if (selectedHeaders && selectedHeaders.length > 0) {
      selectedHeaders.forEach(h => {
        if (h?.id) idSet.add(String(h.id));
      });
      return idSet;
    }

    // 2. Fallback matching against selectedSlugs
    (selectedSlugs || []).forEach(token => {
      if (!token) return;
      const lower = token.toLowerCase();
      if (/^\d+$/.test(lower)) {
        idSet.add(lower);
        return;
      }
      let orgPrefix = null;
      let cleanSlug = lower;
      if (lower.includes(':')) {
        [orgPrefix, cleanSlug] = lower.split(':', 2);
      } else if (lower.includes('/')) {
        [orgPrefix, cleanSlug] = lower.split('/', 2);
      }

      const match = certsList.find(c => {
        if (cleanSlug !== (c.slug || '').toLowerCase()) return false;
        if (orgPrefix && (c.organization_acronym || '').toLowerCase() !== orgPrefix) return false;
        return true;
      });
      if (match) {
        idSet.add(String(match.id));
      }
    });

    return idSet;
  }, [selectedHeaders, selectedSlugs, certsList]);

  // Filter and sort available certifications
  const filteredAndSortedCerts = useMemo(() => {
    const term = searchTerm.trim().toLowerCase();

    // 1. Filter
    const matched = certsList.filter(cert => {
      if (!cert) return false;
      const acronym = (cert.organization_acronym || '').toLowerCase();
      const orgName = (cert.organization_name || '').toLowerCase();
      const name = (cert.name || '').toLowerCase();
      const slug = (cert.slug || '').toLowerCase();
      const category = (cert.category || '').toLowerCase();
      const trackId = getTrackId(cert);

      // Agency filter
      if (selectedOrgFilter !== 'ALL' && cert.organization_acronym !== selectedOrgFilter) {
        return false;
      }

      // Track / Line section filter
      if (selectedTrackFilter !== 'all' && trackId !== selectedTrackFilter) {
        return false;
      }

      // Text search
      if (!term) return true;
      return (
        name.includes(term) ||
        slug.includes(term) ||
        acronym.includes(term) ||
        orgName.includes(term) ||
        category.includes(term)
      );
    });

    // 2. Sort
    return matched.sort((a, b) => {
      if (sortMode === 'ALPHABETICAL') {
        return (a.name || '').localeCompare(b.name || '');
      }

      // PROGRESSION Mode: sort by Metro Line Track order, then progression_order, then depth, then name
      const trackA = getTrackId(a);
      const trackB = getTrackId(b);
      const orderA = TRACK_ORDER_MAP[trackA] || 99;
      const orderB = TRACK_ORDER_MAP[trackB] || 99;

      if (orderA !== orderB) {
        return orderA - orderB;
      }

      const progOrderA = a.progression_order || 100;
      const progOrderB = b.progression_order || 100;
      if (progOrderA !== progOrderB) {
        return progOrderA - progOrderB;
      }

      const depthA = a.max_depth_meters || 0;
      const depthB = b.max_depth_meters || 0;
      if (depthA !== depthB) {
        return depthA - depthB;
      }

      return (a.name || '').localeCompare(b.name || '');
    });
  }, [certsList, searchTerm, selectedOrgFilter, selectedTrackFilter, sortMode]);

  const canAddMore = selectedSlugs.length < maxCerts;

  const handleSelectCert = cert => {
    if (!selectedIdSet.has(String(cert.id))) {
      // If another cert with this same slug exists in availableCerts across different agencies,
      // qualify with org acronym (e.g. ssi:open-water-diver-owd)
      const isSlugAmbiguous = certsList.some(
        c => c.id !== cert.id && (c.slug || '').toLowerCase() === (cert.slug || '').toLowerCase()
      );
      const token =
        isSlugAmbiguous && cert.organization_acronym
          ? `${cert.organization_acronym.toLowerCase()}:${cert.slug}`
          : cert.slug || String(cert.id);

      onAddCert(token);
      setIsOpen(false);
      setSearchTerm('');
    }
  };

  const renderTrackButton = (track, side) => {
    const Icon = track.icon;
    const isSelected = selectedTrackFilter === track.id;
    const count = trackCounts[track.id] || 0;

    return (
      <div key={track.id} className='relative group'>
        <button
          type='button'
          onClick={() => setSelectedTrackFilter(prev => (prev === track.id ? 'all' : track.id))}
          className={`w-7 h-7 sm:w-8 sm:h-8 rounded-xl flex items-center justify-center transition-all duration-200 relative ${
            isSelected
              ? 'shadow-sm ring-2 ring-offset-1 dark:ring-offset-slate-800 scale-105'
              : 'hover:scale-110 hover:shadow-xs'
          }`}
          style={{
            backgroundColor: isSelected ? track.color : `${track.color}18`,
            color: isSelected ? '#ffffff' : track.color,
            border: isSelected ? `1px solid ${track.color}` : `1px solid ${track.color}35`,
            boxShadow: isSelected ? `0 2px 8px ${track.color}40` : undefined,
          }}
          title={track.name}
          aria-label={track.name}
        >
          <Icon className='w-3.5 h-3.5 sm:w-4 sm:h-4 transition-transform group-hover:scale-110' />
        </button>

        {/* Interactive Sticker that Pops Out on Hover (Inward into the panel so it never clips viewport edges) */}
        <div
          className={`absolute top-1/2 -translate-y-1/2 px-2.5 py-1 rounded-xl shadow-xl whitespace-nowrap opacity-0 pointer-events-none group-hover:opacity-100 group-hover:pointer-events-auto transition-all duration-200 ease-out z-[10005] flex items-center gap-2 border text-white font-bold text-xs ${
            side === 'left'
              ? 'left-full ml-2 -translate-x-3 group-hover:translate-x-0'
              : 'right-full mr-2 translate-x-3 group-hover:translate-x-0'
          }`}
          style={{
            backgroundColor: track.color,
            borderColor: `${track.color}ee`,
          }}
        >
          <Icon className='w-3.5 h-3.5 shrink-0' />
          <span>{track.name}</span>
          {count > 0 && (
            <span className='px-1.5 py-0.2 rounded-full text-[10px] bg-black/25 font-normal'>
              {count}
            </span>
          )}
        </div>
      </div>
    );
  };

  return (
    <div
      data-testid='certification-selector'
      className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-5 shadow-sm space-y-3'
    >
      <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-2'>
        <div>
          <h2 className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 flex items-center gap-2'>
            <span>Compared Certifications</span>
            <span className='px-2 py-0.5 rounded-full text-xs font-semibold bg-gray-100 dark:bg-slate-700 text-gray-700 dark:text-slate-300'>
              {selectedSlugs.length} / {maxCerts}
            </span>
          </h2>
          <p className='text-xs text-gray-500 dark:text-slate-400 mt-0.5'>
            Select between 2 and {maxCerts} certifications from any agency to compare operational
            envelopes.
          </p>
        </div>

        {/* Add Certification Dropdown Trigger */}
        {canAddMore ? (
          <PopoverPrimitive.Root open={isOpen} onOpenChange={handleOpenChange}>
            <PopoverPrimitive.Trigger asChild>
              <button
                ref={triggerRef}
                type='button'
                className='inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs sm:text-sm font-semibold bg-blue-600 hover:bg-blue-700 text-white shadow-sm transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 dark:focus:ring-offset-slate-800 shrink-0'
              >
                <Plus className='w-4 h-4' />
                <span>Add Certification</span>
                <ChevronDown className='w-3.5 h-3.5 opacity-70' />
              </button>
            </PopoverPrimitive.Trigger>

            <PopoverPrimitive.Portal>
              <PopoverPrimitive.Content
                side='bottom'
                align='end'
                alignOffset={32}
                sideOffset={8}
                avoidCollisions={false}
                className='z-[10002] w-[95vw] sm:w-[620px] flex flex-row rounded-2xl border border-gray-200 dark:border-slate-700 bg-white dark:bg-slate-800 shadow-2xl overflow-visible text-gray-900 dark:text-slate-100 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 max-h-[300px]'
              >
                {/* Left Rail: 5 Tracks labeled Track */}
                <div className='w-10 sm:w-11 shrink-0 py-2 px-0.5 bg-gray-50/90 dark:bg-slate-750/90 border-r border-gray-100 dark:border-slate-700 flex flex-col items-center gap-1 select-none rounded-l-2xl'>
                  <span className='text-[9px] font-extrabold uppercase tracking-wider text-gray-400 dark:text-slate-500 pb-1 border-b border-gray-200 dark:border-slate-700 w-full text-center'>
                    Track
                  </span>
                  {LEFT_TRACKS.map(track => renderTrackButton(track, 'left'))}
                </div>

                {/* Center Main Panel: Search, Agency Filter, Sort Mode & Course List */}
                <div className='flex-1 flex flex-col min-w-0 overflow-hidden'>
                  {/* Top Header: Search & Controls */}
                  <div className='p-2 sm:p-2.5 border-b border-gray-100 dark:border-slate-700 bg-gray-50/60 dark:bg-slate-750/60 space-y-1.5'>
                    <div className='relative'>
                      <Search className='absolute left-2.5 top-2 h-3.5 w-3.5 text-gray-400' />
                      <input
                        id={searchInputId}
                        type='text'
                        placeholder='Search certification, agency, depth...'
                        value={searchTerm}
                        onChange={e => setSearchTerm(e.target.value)}
                        className='w-full pl-7 pr-7 py-1 text-xs sm:text-sm rounded-lg border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 placeholder-gray-400 dark:placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 shadow-xs'
                        autoFocus
                      />
                      {searchTerm && (
                        <button
                          type='button'
                          onClick={() => setSearchTerm('')}
                          className='absolute right-2 top-1.5 text-gray-400 hover:text-gray-600 dark:hover:text-slate-200 p-0.5'
                        >
                          <X className='w-3 h-3' />
                        </button>
                      )}
                    </div>

                    {/* Active Track Filter Pill (if selected) */}
                    {selectedTrackFilter !== 'all' && (
                      <div className='flex items-center justify-between gap-1.5 px-2 py-0.5 rounded-md bg-gray-100 dark:bg-slate-700 text-xs'>
                        <span className='text-[10px] sm:text-xs text-gray-500 dark:text-slate-400'>
                          Filtered by:
                        </span>
                        <button
                          type='button'
                          onClick={() => setSelectedTrackFilter('all')}
                          className='inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] sm:text-xs font-bold text-white shadow-xs'
                          style={{
                            backgroundColor: getTrackColor(selectedTrackFilter),
                          }}
                        >
                          <span>{getTrackDisplayName(selectedTrackFilter)}</span>
                          <X className='w-3 h-3 hover:opacity-80' />
                        </button>
                      </div>
                    )}

                    {/* Agency Filter Chips & Sort Mode Toggle in ONE compact row */}
                    <div className='flex items-center justify-between gap-1.5 pt-0.5'>
                      {/* Agency Filter Chips */}
                      <div className='flex items-center gap-1 overflow-x-auto pb-0.5 text-[10px] sm:text-[11px] no-scrollbar max-w-[65%]'>
                        <button
                          type='button'
                          onClick={() => setSelectedOrgFilter('ALL')}
                          className={`px-1.5 py-0.5 rounded font-medium shrink-0 transition-colors ${
                            selectedOrgFilter === 'ALL'
                              ? 'bg-blue-600 text-white'
                              : 'bg-gray-100 dark:bg-slate-700 text-gray-700 dark:text-slate-300 hover:bg-gray-200 dark:hover:bg-slate-600'
                          }`}
                        >
                          All
                        </button>
                        {organizations.map(org => (
                          <button
                            key={org.acronym}
                            type='button'
                            onClick={() => setSelectedOrgFilter(org.acronym)}
                            className={`px-1.5 py-0.5 rounded font-medium shrink-0 transition-colors ${
                              selectedOrgFilter === org.acronym
                                ? 'bg-blue-600 text-white'
                                : 'bg-gray-100 dark:bg-slate-700 text-gray-700 dark:text-slate-300 hover:bg-gray-200 dark:hover:bg-slate-600'
                            }`}
                          >
                            {org.acronym}
                          </button>
                        ))}
                      </div>

                      {/* Sort Toggle */}
                      <div className='flex items-center gap-0.5 rounded-lg bg-gray-200/80 dark:bg-slate-700 p-0.5 shrink-0'>
                        <button
                          type='button'
                          onClick={() => setSortMode('PROGRESSION')}
                          title='Sort by Diver Progression & Metro Line'
                          className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-semibold transition-colors ${
                            sortMode === 'PROGRESSION'
                              ? 'bg-white dark:bg-slate-800 text-blue-600 dark:text-sky-400 shadow-xs'
                              : 'text-gray-600 dark:text-slate-300 hover:text-gray-900'
                          }`}
                        >
                          <Layers className='w-2.5 h-2.5' />
                          <span>Line</span>
                        </button>
                        <button
                          type='button'
                          onClick={() => setSortMode('ALPHABETICAL')}
                          title='Sort Alphabetically (A to Z)'
                          className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-semibold transition-colors ${
                            sortMode === 'ALPHABETICAL'
                              ? 'bg-white dark:bg-slate-800 text-blue-600 dark:text-sky-400 shadow-xs'
                              : 'text-gray-600 dark:text-slate-300 hover:text-gray-900'
                          }`}
                        >
                          <ArrowDownAZ className='w-2.5 h-2.5' />
                          <span>A-Z</span>
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Certifications Option List (High-density, minimal whitespace) */}
                  <div className='overflow-y-auto flex-1 min-h-0 divide-y divide-gray-100/70 dark:divide-slate-700/40 p-1'>
                    {filteredAndSortedCerts.length === 0 ? (
                      <div className='p-6 text-center text-xs text-gray-500 dark:text-slate-400'>
                        No certifications matching "{searchTerm}"
                      </div>
                    ) : (
                      filteredAndSortedCerts.map((cert, index) => {
                        const isSelected = selectedIdSet.has(String(cert.id));
                        const trackId = getTrackId(cert);
                        const trackName = getTrackDisplayName(trackId);
                        const trackColor = getTrackColor(trackId);
                        const prevCert = index > 0 ? filteredAndSortedCerts[index - 1] : null;
                        const prevTrackId = prevCert ? getTrackId(prevCert) : null;
                        const showSectionHeader =
                          sortMode === 'PROGRESSION' &&
                          selectedTrackFilter === 'all' &&
                          !searchTerm &&
                          (!prevTrackId || prevTrackId !== trackId);

                        return (
                          <React.Fragment key={cert.id}>
                            {showSectionHeader && (
                              <div className='px-2 py-0.5 text-[9px] font-bold uppercase tracking-wider text-gray-700 dark:text-slate-300 bg-gray-100/70 dark:bg-slate-750/90 rounded my-0.5 flex items-center gap-1.5'>
                                <span
                                  className='w-1.5 h-1.5 rounded-full shrink-0'
                                  style={{ backgroundColor: trackColor }}
                                />
                                <span>{trackName}</span>
                              </div>
                            )}
                            <div
                              onClick={() => !isSelected && handleSelectCert(cert)}
                              className={`py-1 px-1.5 sm:px-2 rounded-lg flex items-center justify-between gap-1.5 text-xs transition-colors ${
                                isSelected
                                  ? 'bg-gray-50/70 dark:bg-slate-800/80 opacity-60 cursor-not-allowed'
                                  : 'hover:bg-blue-50/70 dark:hover:bg-slate-700/60 cursor-pointer text-gray-900 dark:text-slate-100'
                              }`}
                            >
                              <div className='flex items-center gap-1.5 min-w-0'>
                                <span className='px-1 py-0.2 rounded text-[9px] font-bold uppercase bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300 shrink-0'>
                                  {cert.organization_acronym || 'Agency'}
                                </span>
                                <div className='min-w-0 flex items-center gap-1 flex-wrap'>
                                  <span className='font-semibold truncate text-gray-900 dark:text-slate-100 text-xs'>
                                    {cert.name}
                                  </span>
                                  {formatDepthBadge(cert.max_depth, cert.max_depth_meters) && (
                                    <span className='text-[10px] font-medium text-gray-500 dark:text-slate-400'>
                                      • {formatDepthBadge(cert.max_depth, cert.max_depth_meters)}
                                    </span>
                                  )}
                                </div>
                              </div>

                              <div className='shrink-0'>
                                {isSelected ? (
                                  <span className='inline-flex items-center gap-0.5 text-[10px] font-medium text-emerald-600 dark:text-emerald-400'>
                                    <Check className='w-3 h-3' />
                                    <span>Added</span>
                                  </span>
                                ) : (
                                  <span className='text-[11px] font-semibold text-blue-600 dark:text-sky-400 hover:underline'>
                                    Add
                                  </span>
                                )}
                              </div>
                            </div>
                          </React.Fragment>
                        );
                      })
                    )}
                  </div>
                </div>

                {/* Right Rail: 5 Tracks labeled Track */}
                <div className='w-10 sm:w-11 shrink-0 py-2 px-0.5 bg-gray-50/90 dark:bg-slate-750/90 border-l border-gray-100 dark:border-slate-700 flex flex-col items-center gap-1 select-none rounded-r-2xl'>
                  <span className='text-[9px] font-extrabold uppercase tracking-wider text-gray-400 dark:text-slate-500 pb-1 border-b border-gray-200 dark:border-slate-700 w-full text-center'>
                    Track
                  </span>
                  {RIGHT_TRACKS.map(track => renderTrackButton(track, 'right'))}
                </div>
              </PopoverPrimitive.Content>
            </PopoverPrimitive.Portal>
          </PopoverPrimitive.Root>
        ) : (
          <span className='text-xs font-medium text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 px-3 py-1.5 rounded-xl'>
            Maximum 4 certifications compared
          </span>
        )}
      </div>

      {/* Selected Certification Badges / Chips */}
      <div className='flex flex-wrap items-center gap-2 pt-2 border-t border-gray-100 dark:border-slate-700'>
        {selectedHeaders.length > 0 ? (
          selectedHeaders.map(h => {
            const trackColor = getTrackColor(h.track || getTrackId(h));
            return (
              <div
                key={h.id || h.slug}
                className='inline-flex items-center gap-2 pl-2 pr-1.5 py-1 rounded-xl bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 text-xs text-gray-900 dark:text-slate-100 shadow-xs'
                style={{ borderLeft: `3.5px solid ${trackColor}` }}
              >
                <span
                  className='w-2 h-2 rounded-full shrink-0 ml-0.5'
                  style={{ backgroundColor: trackColor }}
                />
                <span className='px-1.5 py-0.5 rounded text-[10px] font-bold uppercase bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300'>
                  {h.organization_acronym || 'Agency'}
                </span>
                <span className='font-semibold'>{h.name}</span>
                <button
                  type='button'
                  onClick={() => onRemoveCert(h.id, h.slug, h.organization_acronym)}
                  className='p-1 rounded-md text-gray-400 hover:text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition-colors'
                  title={`Remove ${h.name}`}
                  aria-label={`Remove ${h.name}`}
                >
                  <X className='w-3.5 h-3.5' />
                </button>
              </div>
            );
          })
        ) : (
          <div className='text-xs text-gray-500 dark:text-slate-400 italic'>
            No certifications selected. Choose certifications above to begin.
          </div>
        )}
      </div>
    </div>
  );
}

CertificationSelector.propTypes = {
  availableCerts: PropTypes.arrayOf(PropTypes.object),
  selectedSlugs: PropTypes.arrayOf(PropTypes.string),
  selectedHeaders: PropTypes.arrayOf(PropTypes.object),
  onAddCert: PropTypes.func.isRequired,
  onRemoveCert: PropTypes.func.isRequired,
  maxCerts: PropTypes.number,
  isOpen: PropTypes.bool,
  onOpenChange: PropTypes.func,
};
