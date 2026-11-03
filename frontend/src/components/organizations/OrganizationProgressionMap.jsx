import {
  Compass,
  Filter,
  Layers,
  ZoomIn,
  ZoomOut,
  ArrowRight,
  ShieldAlert,
  ChevronDown,
} from 'lucide-react';
import React, { useState, useMemo, Fragment } from 'react';
import { Link } from 'react-router-dom';

const TRACK_COLORS = {
  recreational: {
    line: '#0284c7',
    bg: 'bg-sky-50 dark:bg-sky-950/40',
    text: 'text-sky-700 dark:text-sky-300',
    border: 'border-sky-300 dark:border-sky-700',
  },
  technical: {
    line: '#dc2626',
    bg: 'bg-rose-50 dark:bg-rose-950/40',
    text: 'text-rose-700 dark:text-rose-300',
    border: 'border-rose-300 dark:border-rose-700',
  },
  ccr: {
    line: '#8b5cf6',
    bg: 'bg-purple-50 dark:bg-purple-950/40',
    text: 'text-purple-700 dark:text-purple-300',
    border: 'border-purple-300 dark:border-purple-700',
  },
  overhead: {
    line: '#d97706',
    bg: 'bg-amber-50 dark:bg-amber-950/40',
    text: 'text-amber-700 dark:text-amber-300',
    border: 'border-amber-300 dark:border-amber-700',
  },
  professional: {
    line: '#059669',
    bg: 'bg-emerald-50 dark:bg-emerald-950/40',
    text: 'text-emerald-700 dark:text-emerald-300',
    border: 'border-emerald-300 dark:border-emerald-700',
  },
  specialty: {
    line: '#64748b',
    bg: 'bg-slate-50 dark:bg-slate-900/40',
    text: 'text-slate-700 dark:text-slate-300',
    border: 'border-slate-300 dark:border-slate-700',
  },
  foundations: {
    line: '#06b6d4',
    bg: 'bg-cyan-50 dark:bg-cyan-950/40',
    text: 'text-cyan-700 dark:text-cyan-300',
    border: 'border-cyan-300 dark:border-cyan-700',
  },
};

const TRACK_ORDER = [
  'recreational',
  'foundations',
  'specialty',
  'technical',
  'professional',
  'overhead',
  'ccr',
];

function chunkTrackNodes(nodes, maxPerRow = 5) {
  if (!nodes || nodes.length <= maxPerRow) {
    return [nodes || []];
  }
  const numRows = Math.ceil(nodes.length / maxPerRow);
  const perRow = Math.ceil(nodes.length / numRows);
  const rows = [];
  for (let i = 0; i < nodes.length; i += perRow) {
    rows.push(nodes.slice(i, i + perRow));
  }
  return rows;
}

export default function OrganizationProgressionMap({ orgSlug, progressionTree, isLoading }) {
  const [selectedTrack, setSelectedTrack] = useState('all');
  const [showLegacy, setShowLegacy] = useState(false);
  const [hoveredNode, setHoveredNode] = useState(null);
  // Accordion state: by default only 'recreational' is expanded
  const [expandedTracks, setExpandedTracks] = useState(() => new Set(['recreational']));

  const toggleTrack = trackId => {
    setExpandedTracks(prev => {
      const next = new Set(prev);
      if (next.has(trackId)) {
        next.delete(trackId);
      } else {
        next.add(trackId);
      }
      return next;
    });
  };

  const toggleAllTracks = () => {
    if (expandedTracks.size >= sortedGroupedEntries.length) {
      setExpandedTracks(new Set());
    } else {
      setExpandedTracks(new Set(sortedGroupedEntries.map(([k]) => k)));
    }
  };

  const nodes = progressionTree?.nodes || [];
  const edges = progressionTree?.edges || [];
  const tracks = progressionTree?.tracks || [];

  const sortedTracks = useMemo(() => {
    return [...tracks].sort((a, b) => {
      const idxA = TRACK_ORDER.indexOf(a.id);
      const idxB = TRACK_ORDER.indexOf(b.id);
      return (idxA !== -1 ? idxA : 99) - (idxB !== -1 ? idxB : 99);
    });
  }, [tracks]);

  // Group nodes by track
  const groupedNodes = useMemo(() => {
    const groups = {};
    nodes.forEach(node => {
      if (!showLegacy && node.status !== 'active') return;
      if (selectedTrack !== 'all' && node.track !== selectedTrack) return;
      if (!groups[node.track]) groups[node.track] = [];
      groups[node.track].push(node);
    });

    // Sort nodes within each group by progression_order ascending, then depth
    Object.keys(groups).forEach(t => {
      groups[t].sort((a, b) => {
        const orderA = a.progression_order ?? 100;
        const orderB = b.progression_order ?? 100;
        if (orderA !== orderB) {
          return orderA - orderB;
        }
        return (a.max_depth_meters || 0) - (b.max_depth_meters || 0);
      });
    });

    return groups;
  }, [nodes, selectedTrack, showLegacy]);

  const sortedGroupedEntries = useMemo(() => {
    return Object.entries(groupedNodes).sort(([a], [b]) => {
      const idxA = TRACK_ORDER.indexOf(a);
      const idxB = TRACK_ORDER.indexOf(b);
      return (idxA !== -1 ? idxA : 99) - (idxB !== -1 ? idxB : 99);
    });
  }, [groupedNodes]);

  // Find predecessor and successor IDs of hovered node
  const highlightedIds = useMemo(() => {
    if (!hoveredNode) return new Set();
    const ids = new Set([hoveredNode.id]);
    edges.forEach(e => {
      if (e.target === hoveredNode.id) ids.add(e.source);
      if (e.source === hoveredNode.id) ids.add(e.target);
    });
    return ids;
  }, [hoveredNode, edges]);

  if (isLoading) {
    return (
      <div className='p-8 rounded-2xl bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 animate-pulse'>
        <div className='h-6 w-64 bg-gray-200 dark:bg-slate-700 rounded mb-4'></div>
        <div className='h-48 bg-gray-100 dark:bg-slate-750 rounded-xl'></div>
      </div>
    );
  }

  if (nodes.length === 0) {
    return null;
  }

  return (
    <div
      data-testid='progression-map'
      className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 p-4 sm:p-6 shadow-sm overflow-hidden'
    >
      {/* Top Controls & Filter Bar */}
      <div className='flex flex-col lg:flex-row lg:items-center justify-between gap-4 pb-4 border-b border-gray-100 dark:border-slate-700'>
        <div>
          <div className='flex items-center gap-2'>
            <Compass className='w-5 h-5 text-blue-600 dark:text-sky-400' />
            <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100'>
              Certification Progression Roadmap
            </h2>
          </div>
          <p className='text-xs sm:text-sm text-gray-500 dark:text-slate-400 mt-0.5'>
            Metro transit map showing certification prerequisites, transfer hubs, and discipline
            pathways.
          </p>
        </div>

        {/* Filter Pills */}
        <div className='flex items-center flex-wrap gap-1.5 sm:gap-2'>
          <button
            onClick={() => setSelectedTrack('all')}
            className={`px-3 py-1 rounded-full text-xs font-medium transition-colors ${
              selectedTrack === 'all'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-gray-100 dark:bg-slate-700 text-gray-700 dark:text-slate-200 hover:bg-gray-200 dark:hover:bg-slate-600'
            }`}
          >
            All Tracks
          </button>
          {sortedTracks.map(t => {
            const colors = TRACK_COLORS[t.id] || TRACK_COLORS.recreational;
            return (
              <button
                key={t.id}
                onClick={() => setSelectedTrack(t.id)}
                className={`flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium transition-colors ${
                  selectedTrack === t.id
                    ? 'text-white shadow-sm'
                    : 'bg-gray-100 dark:bg-slate-700 text-gray-700 dark:text-slate-200 hover:bg-gray-200 dark:hover:bg-slate-600'
                }`}
                style={selectedTrack === t.id ? { backgroundColor: colors.line } : {}}
              >
                <span
                  className='w-2 h-2 rounded-full'
                  style={{ backgroundColor: colors.line }}
                ></span>
                {t.name}
              </button>
            );
          })}

          <label className='flex items-center gap-1.5 ml-2 cursor-pointer text-xs text-gray-600 dark:text-slate-300'>
            <input
              type='checkbox'
              checked={showLegacy}
              onChange={e => setShowLegacy(e.target.checked)}
              className='rounded border-gray-300 dark:border-slate-600 text-blue-600 focus:ring-blue-500 h-3.5 w-3.5'
            />
            <span>Show Legacy</span>
          </label>

          <button
            type='button'
            onClick={toggleAllTracks}
            className='ml-auto text-xs text-blue-600 dark:text-sky-400 hover:text-blue-700 dark:hover:text-sky-300 font-semibold transition-colors'
          >
            {expandedTracks.size >= sortedGroupedEntries.length
              ? 'Collapse All Lines'
              : 'Expand All Lines'}
          </button>
        </div>
      </div>

      {/* Metro Lines Visual Grid */}
      <div className='mt-6 space-y-4 pb-4'>
        {sortedGroupedEntries.map(([trackKey, trackNodes]) => {
          const colors = TRACK_COLORS[trackKey] || TRACK_COLORS.recreational;
          const trackMeta = tracks.find(t => t.id === trackKey) || { name: trackKey.toUpperCase() };
          // Chunk lines with more than 5 stations into balanced rows (e.g. 8 -> 4+4, 9 -> 5+4, 19 -> 5+5+5+4)
          const nodeRows = chunkTrackNodes(trackNodes, 5);
          const isExpanded =
            selectedTrack !== 'all' ? selectedTrack === trackKey : expandedTracks.has(trackKey);

          return (
            <div
              key={trackKey}
              className='relative rounded-xl border border-gray-200 dark:border-slate-700 overflow-hidden bg-white dark:bg-slate-800 transition-all'
            >
              {/* Accordion Line Header */}
              <button
                type='button'
                onClick={() => toggleTrack(trackKey)}
                className='w-full flex items-center justify-between p-3 sm:px-4 bg-gray-50/80 dark:bg-slate-750/70 hover:bg-gray-100 dark:hover:bg-slate-700/80 transition-all text-left group'
                aria-expanded={isExpanded}
              >
                <div className='flex items-center gap-2.5'>
                  <span
                    className='w-3.5 h-3.5 rounded-full shadow-xs'
                    style={{ backgroundColor: colors.line }}
                  ></span>
                  <span className='text-xs sm:text-sm font-bold uppercase tracking-wider text-gray-800 dark:text-slate-100 group-hover:text-blue-600 dark:group-hover:text-sky-400 transition-colors'>
                    {trackMeta.name}
                  </span>
                  <span className='text-xs text-gray-400 dark:text-slate-400 font-medium'>
                    ({trackNodes.length} {trackNodes.length === 1 ? 'course' : 'courses'})
                  </span>
                </div>
                <div className='flex items-center gap-2 text-xs text-gray-400 dark:text-slate-400'>
                  <span className='text-[11px] font-medium hidden sm:inline'>
                    {isExpanded ? 'Collapse' : 'Expand'}
                  </span>
                  <ChevronDown
                    className={`w-4 h-4 text-gray-500 dark:text-slate-400 group-hover:text-gray-700 dark:group-hover:text-slate-200 transition-transform duration-200 ${
                      isExpanded ? 'rotate-180' : ''
                    }`}
                  />
                </div>
              </button>

              {/* Rows of Stations (Collapsed / Expanded) */}
              {isExpanded && (
                <div className='p-4 pt-2 space-y-0'>
                  {nodeRows.map((rowNodes, rowIdx) => {
                    const isNotLastRow = rowIdx < nodeRows.length - 1;
                    const isNotFirstRow = rowIdx > 0;
                    const k = rowNodes.length;
                    const firstPct = (0.5 / k) * 100;
                    const lastPct = ((k - 0.5) / k) * 100;

                    // Next row station percentage for connector alignment
                    const nextK = isNotLastRow ? nodeRows[rowIdx + 1].length : 1;
                    const nextFirstPct = (0.5 / nextK) * 100;

                    return (
                      <Fragment key={rowIdx}>
                        {/* Stations Row */}
                        <div className='relative'>
                          {/* Left vertical entry track segment from previous row connector */}
                          {isNotFirstRow && (
                            <div
                              className='absolute top-0 h-[12px] w-1.5 -translate-x-1/2 z-0 pointer-events-none'
                              style={{ left: `${firstPct}%`, backgroundColor: colors.line }}
                            ></div>
                          )}

                          {/* Horizontal Subway Track Line behind this row (from station 1 to station k) */}
                          <div
                            className={`absolute top-[9px] h-1.5 z-0 pointer-events-none ${
                              isNotFirstRow ? 'rounded-l-none' : 'rounded-l-full'
                            } ${isNotLastRow ? 'rounded-r-none' : 'rounded-r-full'}`}
                            style={{
                              left: `${firstPct}%`,
                              right: `${100 - lastPct}%`,
                              backgroundColor: colors.line,
                              opacity: 0.85,
                            }}
                          ></div>

                          {/* Right vertical exit track drop segment to next row connector */}
                          {isNotLastRow && (
                            <div
                              className='absolute top-[9px] bottom-0 w-1.5 -translate-x-1/2 z-0 pointer-events-none'
                              style={{ left: `${lastPct}%`, backgroundColor: colors.line }}
                            ></div>
                          )}

                          {/* Stations Container */}
                          <div className='flex items-start w-full z-10'>
                            {rowNodes.map(node => {
                              const isHighlighted = highlightedIds.has(node.id);
                              const isCurrentHover = hoveredNode?.id === node.id;
                              const isTransfer = node.is_transfer_hub;

                              return (
                                <Link
                                  key={node.id}
                                  to={`/resources/diving-organizations/${orgSlug}/certifications/${node.slug || node.id}`}
                                  onMouseEnter={() => setHoveredNode(node)}
                                  onMouseLeave={() => setHoveredNode(null)}
                                  className={`group relative flex flex-col items-center flex-1 px-1.5 transition-all duration-200 transform ${
                                    isHighlighted
                                      ? 'scale-105'
                                      : hoveredNode
                                        ? 'opacity-50'
                                        : 'opacity-100'
                                  }`}
                                >
                                  {/* Station Node Badge */}
                                  <div
                                    className={`w-6 h-6 rounded-full flex items-center justify-center border-2 transition-all shadow-sm z-10 ${
                                      isTransfer
                                        ? 'ring-4 ring-blue-400/30 dark:ring-sky-500/30 bg-white dark:bg-slate-900'
                                        : 'bg-white dark:bg-slate-900'
                                    } ${isCurrentHover ? 'ring-2 ring-offset-2 ring-blue-500' : ''}`}
                                    style={{ borderColor: colors.line }}
                                  >
                                    <span
                                      className='w-2 h-2 rounded-full'
                                      style={{ backgroundColor: colors.line }}
                                    ></span>
                                  </div>

                                  {/* Station Name & Metrics Card */}
                                  <div
                                    className={`mt-2 p-2.5 rounded-lg text-center w-full max-w-[160px] transition-all border ${
                                      isHighlighted
                                        ? 'bg-blue-50 dark:bg-slate-750 border-blue-400 dark:border-sky-500 shadow-md'
                                        : 'bg-gray-50 dark:bg-slate-750 border-gray-200 dark:border-slate-700 group-hover:border-blue-300 dark:group-hover:border-sky-600'
                                    }`}
                                  >
                                    {isTransfer && (
                                      <span className='inline-block mb-1 px-1.5 py-0.2 text-[9px] font-bold uppercase rounded bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300'>
                                        Hub
                                      </span>
                                    )}
                                    <div className='text-xs font-semibold text-gray-900 dark:text-slate-100 leading-snug break-words group-hover:text-blue-600 dark:group-hover:text-sky-400'>
                                      {node.name}
                                    </div>
                                    <div className='mt-1.5 flex items-center justify-center gap-1.5 text-[10px] text-gray-500 dark:text-slate-400'>
                                      {node.max_depth && (
                                        <span>{node.max_depth.split(' ')[0]}</span>
                                      )}
                                      {node.apparatus_type === 'closed_circuit_rebreather' && (
                                        <span className='text-purple-600 dark:text-purple-400 font-bold'>
                                          CCR
                                        </span>
                                      )}
                                      {node.apparatus_type === 'semi_closed' && (
                                        <span className='text-purple-600 dark:text-purple-400 font-bold'>
                                          SCR
                                        </span>
                                      )}
                                    </div>
                                  </div>
                                </Link>
                              );
                            })}
                          </div>
                        </div>

                        {/* Inter-Row Subway Track Continuation Connector (SVG Vector Rail) */}
                        {isNotLastRow && (
                          <div
                            className='relative h-8 my-0 select-none pointer-events-none'
                            aria-hidden='true'
                          >
                            <svg
                              className='w-full h-8 overflow-visible pointer-events-none'
                              viewBox='0 0 1000 32'
                              preserveAspectRatio='none'
                            >
                              <path
                                d={`M ${Math.round(lastPct * 10)} -10 V 4 Q ${Math.round(lastPct * 10)} 12 ${Math.round(lastPct * 10) - 10} 12 L ${Math.round(nextFirstPct * 10) + 10} 12 Q ${Math.round(nextFirstPct * 10)} 12 ${Math.round(nextFirstPct * 10)} 20 V 42`}
                                fill='none'
                                stroke={colors.line}
                                strokeWidth='6'
                                strokeLinecap='butt'
                                strokeLinejoin='round'
                                vectorEffect='non-scaling-stroke'
                              />
                            </svg>

                            {/* Directional badge centered on return line */}
                            <div
                              className='absolute top-1 z-10 pointer-events-none -translate-x-1/2'
                              style={{ left: `${(lastPct + nextFirstPct) / 2}%` }}
                            >
                              <span
                                className='px-2.5 py-0.5 rounded-full text-[10px] font-bold text-white shadow-xs flex items-center gap-1 tracking-wider uppercase'
                                style={{ backgroundColor: colors.line }}
                              >
                                <span>Track continuation</span>
                                <span className='text-xs'>↓</span>
                              </span>
                            </div>
                          </div>
                        )}
                      </Fragment>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Legend & Subway Instruction Footer */}
      <div className='mt-4 pt-3 border-t border-gray-100 dark:border-slate-700 flex flex-wrap items-center justify-between text-xs text-gray-500 dark:text-slate-400 gap-2'>
        <div className='flex items-center gap-4 flex-wrap'>
          <span className='flex items-center gap-1.5'>
            <span className='w-3 h-3 rounded-full border-2 border-blue-500 ring-2 ring-blue-300/40 bg-white dark:bg-slate-900'></span>
            <span>Transfer Hub (Opens multiple tracks)</span>
          </span>
          <span className='flex items-center gap-1.5'>
            <span className='w-3 h-3 rounded-full border-2 border-gray-400 bg-white dark:bg-slate-900'></span>
            <span>Regular Station</span>
          </span>
        </div>
        <div>Click any station to view entry gates, capabilities, and unlocked next steps.</div>
      </div>
    </div>
  );
}
