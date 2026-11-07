import { Check, Info, Plus, X } from 'lucide-react';
import React from 'react';
import { Link } from 'react-router-dom';

const TRACK_CONFIG = {
  recreational: { name: 'Recreational Core', color: '#0284c7' },
  technical: { name: 'Technical Open Circuit', color: '#dc2626' },
  ccr: { name: 'Rebreathers (CCR & SCR)', color: '#8b5cf6' },
  overhead: { name: 'Overhead Environments', color: '#d97706' },
  sidemount: { name: 'Sidemount Diving', color: '#b45309' },
  foundations: { name: 'Foundations & Primers', color: '#06b6d4' },
  first_aid: { name: 'Emergency First Response (EFR)', color: '#e11d48' },
  gas_blending: { name: 'Gas Blending & Service', color: '#eab308' },
  specialty: { name: 'Specialties & Skills', color: '#64748b' },
  professional: { name: 'Professional Leadership', color: '#059669' },
};

function getTrackColor(trackId) {
  return TRACK_CONFIG[trackId]?.color || '#0284c7';
}

function getTrackName(trackId) {
  return TRACK_CONFIG[trackId]?.name || 'Recreational Core';
}

export default function ComparisonMatrixTable({ specMatrix, onRemoveCert, onAddCertClick }) {
  if (!specMatrix || !specMatrix.headers || specMatrix.headers.length === 0) {
    return null;
  }

  const { headers, rows } = specMatrix;

  return (
    <div
      data-testid='comparison-matrix-table'
      className='bg-white dark:bg-slate-800 rounded-none sm:rounded-2xl border-y sm:border border-gray-200 dark:border-slate-700 shadow-sm overflow-hidden'
    >
      <div className='p-4 sm:p-5 border-b border-gray-100 dark:border-slate-700'>
        <h2 className='text-base sm:text-lg font-bold text-gray-900 dark:text-slate-100'>
          Technical Specification Matrix
        </h2>
        <p className='text-xs text-gray-500 dark:text-slate-400 mt-0.5'>
          Side-by-side operational comparison. Highlighted rows indicate operational differences.
        </p>
      </div>

      <div className='overflow-x-auto'>
        <table className='w-full text-left border-collapse text-xs sm:text-sm min-w-[600px]'>
          <thead>
            <tr className='bg-gray-50 dark:bg-slate-750 border-b border-gray-200 dark:border-slate-700'>
              <th className='p-3 sm:p-4 text-xs font-bold uppercase text-gray-500 dark:text-slate-400 w-1/4'>
                Attribute
              </th>
              {headers.map(h => {
                const trackColor = getTrackColor(h.track);
                const trackName = getTrackName(h.track);

                return (
                  <th
                    key={h.id}
                    className='p-3 sm:p-4 align-top transition-colors'
                    style={{ borderTop: `4px solid ${trackColor}` }}
                  >
                    <div className='flex items-start justify-between gap-2'>
                      <div>
                        {/* Agency Badge + Metro Line Track Badge */}
                        <div className='flex items-center gap-1.5 mb-1.5 flex-wrap'>
                          <span className='inline-block px-1.5 py-0.5 rounded text-[10px] font-bold uppercase bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300'>
                            {h.organization_acronym || 'Agency'}
                          </span>
                          <span
                            className='inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] font-bold'
                            style={{
                              backgroundColor: `${trackColor}18`,
                              color: trackColor,
                              border: `1px solid ${trackColor}40`,
                            }}
                          >
                            <span
                              className='w-1.5 h-1.5 rounded-full shrink-0'
                              style={{ backgroundColor: trackColor }}
                            />
                            <span>{trackName}</span>
                          </span>
                        </div>

                        <Link
                          to={`/resources/diving-organizations/${h.organization_acronym?.toLowerCase() || 'padi'}/certifications/${h.slug || h.id}`}
                          className='text-sm sm:text-base font-bold text-gray-900 dark:text-slate-100 hover:text-blue-600 dark:hover:text-sky-400 block'
                        >
                          {h.name}
                        </Link>
                        <span className='text-[11px] text-gray-500 dark:text-slate-400 block mt-0.5'>
                          {h.category}
                        </span>
                      </div>

                      {onRemoveCert && (
                        <button
                          type='button'
                          onClick={() => onRemoveCert(h.id, h.slug, h.organization_acronym)}
                          title='Remove course'
                          className='text-gray-400 hover:text-rose-500 transition-colors p-1'
                        >
                          <X className='w-4 h-4' />
                        </button>
                      )}
                    </div>
                  </th>
                );
              })}
              {headers.length < 4 && onAddCertClick && (
                <th className='p-3 sm:p-4 align-top w-40 min-w-[140px]'>
                  <button
                    type='button'
                    onClick={onAddCertClick}
                    className='w-full h-full min-h-[72px] flex flex-col items-center justify-center gap-1.5 p-3 rounded-xl border-2 border-dashed border-gray-300 dark:border-slate-600 hover:border-blue-500 dark:hover:border-blue-400 text-gray-500 dark:text-slate-400 hover:text-blue-600 dark:hover:text-sky-400 hover:bg-blue-50/50 dark:hover:bg-slate-700/50 transition-all text-xs font-semibold'
                  >
                    <Plus className='w-4 h-4' />
                    <span>Add Course</span>
                  </button>
                </th>
              )}
            </tr>
          </thead>
          <tbody className='divide-y divide-gray-100 dark:divide-slate-700'>
            {rows.map(row => (
              <tr
                key={row.key}
                className={
                  row.highlight_diff
                    ? 'bg-amber-50/40 dark:bg-amber-950/20'
                    : 'hover:bg-gray-50/50 dark:hover:bg-slate-750/50'
                }
              >
                <td className='p-3 sm:p-4 font-semibold text-gray-700 dark:text-slate-300 text-xs sm:text-sm flex items-center gap-1.5'>
                  <span>{row.label}</span>
                  {row.highlight_diff && (
                    <span
                      className='w-1.5 h-1.5 rounded-full bg-amber-500 shrink-0'
                      title='Values differ'
                    ></span>
                  )}
                </td>
                {row.values.map((val, idx) => {
                  const trackId = headers[idx]?.track;
                  const trackColor = getTrackColor(trackId);

                  if (row.key === 'progression_track') {
                    return (
                      <td key={idx} className='p-3 sm:p-4 text-xs sm:text-sm'>
                        <span
                          className='inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-xs font-semibold'
                          style={{
                            backgroundColor: `${trackColor}18`,
                            color: trackColor,
                            border: `1px solid ${trackColor}40`,
                          }}
                        >
                          <span
                            className='w-2 h-2 rounded-full shrink-0'
                            style={{ backgroundColor: trackColor }}
                          />
                          <span>{val}</span>
                        </span>
                      </td>
                    );
                  }

                  return (
                    <td
                      key={idx}
                      className={`p-3 sm:p-4 text-xs sm:text-sm text-gray-900 dark:text-slate-100 ${
                        row.highlight_diff ? 'font-medium' : ''
                      }`}
                    >
                      {val}
                    </td>
                  );
                })}
                {headers.length < 4 && onAddCertClick && (
                  <td className='p-3 sm:p-4 text-xs text-gray-400 dark:text-slate-600 text-center'>
                    —
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
