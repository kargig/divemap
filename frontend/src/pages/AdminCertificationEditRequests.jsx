import { format } from 'date-fns';
import { Check, X, Award, User, FileText, ExternalLink, Clock, Globe } from 'lucide-react';
import React, { useState } from 'react';
import { toast } from 'react-hot-toast';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { Link } from 'react-router-dom';

import api from '../api';
import PageTitle from '../components/PageTitle';
import SEO from '../components/SEO';
import { extractErrorMessage as getErrorMessage } from '../utils/apiErrors';

/**
 * Word-based diff implementation using Myers' algorithm (simplified)
 * Identifies additions and deletions at the word level for certification reviews.
 */
const diffWords = (oldStr, newStr) => {
  if (!oldStr) oldStr = '';
  if (!newStr) newStr = '';

  const oldWords = String(oldStr).split(/(\s+)/);
  const newWords = String(newStr).split(/(\s+)/);

  const matrix = Array(oldWords.length + 1)
    .fill(0)
    .map(() => Array(newWords.length + 1).fill(0));

  for (let i = 1; i <= oldWords.length; i++) {
    for (let j = 1; j <= newWords.length; j++) {
      if (oldWords[i - 1] === newWords[j - 1]) {
        matrix[i][j] = matrix[i - 1][j - 1] + 1;
      } else {
        matrix[i][j] = Math.max(matrix[i - 1][j], matrix[i][j - 1]);
      }
    }
  }

  const result = [];
  let i = oldWords.length;
  let j = newWords.length;

  while (i > 0 || j > 0) {
    if (i > 0 && j > 0 && oldWords[i - 1] === newWords[j - 1]) {
      result.unshift({ value: oldWords[i - 1], type: 'equal' });
      i--;
      j--;
    } else if (j > 0 && (i === 0 || matrix[i][j - 1] >= matrix[i - 1][j])) {
      result.unshift({ value: newWords[j - 1], type: 'add' });
      j--;
    } else if (i > 0 && (j === 0 || matrix[i][j - 1] < matrix[i - 1][j])) {
      result.unshift({ value: oldWords[i - 1], type: 'delete' });
      i--;
    }
  }

  return result;
};

const DiffViewer = ({ oldText, newText }) => {
  const diff = diffWords(oldText, newText);

  return (
    <div className='font-sans whitespace-pre-wrap break-words text-sm leading-relaxed p-2.5 rounded bg-gray-50 dark:bg-slate-900/60 border border-gray-100 dark:border-slate-700 max-h-60 overflow-y-auto text-gray-900 dark:text-slate-100'>
      {diff.map((part, index) => {
        if (part.type === 'add') {
          return (
            <span
              key={index}
              className='bg-green-100 dark:bg-green-900/50 text-green-800 dark:text-green-300 px-0.5 rounded font-medium'
            >
              {part.value}
            </span>
          );
        }
        if (part.type === 'delete') {
          return (
            <span
              key={index}
              className='bg-red-100 dark:bg-red-900/50 text-red-800 dark:text-red-300 line-through px-0.5 rounded'
            >
              {part.value}
            </span>
          );
        }
        return <span key={index}>{part.value}</span>;
      })}
    </div>
  );
};

const formatFieldName = field => {
  const map = {
    name: 'Certification Name',
    track: 'Progression Track',
    category: 'Category',
    max_depth: 'Max Depth',
    max_depth_meters: 'Depth (Meters)',
    deco_regime: 'Decompression Regime',
    bottom_gas_type: 'Bottom Gas Type',
    gases: 'Breathing Gases',
    tanks: 'Apparatus & Tanks',
    course_duration: 'Course Duration',
    min_training_dives: 'Training Dives',
    classroom_hours: 'Classroom Hours',
    min_age: 'Minimum Age',
    min_logged_dives: 'Logged Dives',
    prerequisites: 'Prerequisites',
    course_summary: 'Course Overview & Summary',
    dive_center_notes: 'Dive Center Notes',
    iso_standard: 'ISO Standard',
  };
  return map[field] || field.replace(/_/g, ' ');
};

const isLongTextField = field =>
  ['course_summary', 'dive_center_notes', 'prerequisites'].includes(field);

const AdminCertificationEditRequests = ({ isTab = false }) => {
  const queryClient = useQueryClient();
  const [selectedIds, setSelectedIds] = useState([]);

  // Fetch certification edit requests
  const {
    data: requests = [],
    isLoading,
    error,
  } = useQuery(
    ['admin-certification-edit-requests'],
    () => api.get('/api/v1/admin/certifications/edit-requests').then(res => res.data),
    { refetchOnWindowFocus: false }
  );

  // Mutations
  const approveMutation = useMutation(
    id => api.post(`/api/v1/admin/certifications/edit-requests/${id}/approve`),
    {
      onSuccess: (_data, id) => {
        toast.success('Edit request approved and applied!');
        queryClient.invalidateQueries(['admin-certification-edit-requests']);
        setSelectedIds(prev => prev.filter(reqId => reqId !== id));
      },
      onError: err => toast.error(getErrorMessage(err, 'Failed to approve request')),
    }
  );

  const rejectMutation = useMutation(
    id => api.post(`/api/v1/admin/certifications/edit-requests/${id}/reject`),
    {
      onSuccess: (_data, id) => {
        toast.success('Edit request rejected');
        queryClient.invalidateQueries(['admin-certification-edit-requests']);
        setSelectedIds(prev => prev.filter(reqId => reqId !== id));
      },
      onError: err => toast.error(getErrorMessage(err, 'Failed to reject request')),
    }
  );

  const bulkApproveMutation = useMutation(
    ids =>
      Promise.all(
        ids.map(reqId => api.post(`/api/v1/admin/certifications/edit-requests/${reqId}/approve`))
      ),
    {
      onSuccess: () => {
        toast.success('Selected edit requests approved and applied!');
        queryClient.invalidateQueries(['admin-certification-edit-requests']);
        setSelectedIds([]);
      },
      onError: err => toast.error(getErrorMessage(err, 'Failed to approve some requests')),
    }
  );

  const bulkRejectMutation = useMutation(
    ids =>
      Promise.all(
        ids.map(reqId => api.post(`/api/v1/admin/certifications/edit-requests/${reqId}/reject`))
      ),
    {
      onSuccess: () => {
        toast.success('Selected edit requests rejected');
        queryClient.invalidateQueries(['admin-certification-edit-requests']);
        setSelectedIds([]);
      },
      onError: err => toast.error(getErrorMessage(err, 'Failed to reject some requests')),
    }
  );

  // Handlers
  const handleSelectAll = e => {
    if (e.target.checked) setSelectedIds(requests.map(r => r.id));
    else setSelectedIds([]);
  };

  const handleSelectOne = (id, checked) => {
    if (checked) setSelectedIds(prev => [...prev, id]);
    else setSelectedIds(prev => prev.filter(selectedId => selectedId !== id));
  };

  const handleApprove = id => {
    if (
      window.confirm(
        'Are you sure you want to approve and apply these changes to the certification?'
      )
    ) {
      approveMutation.mutate(id);
    }
  };

  const handleReject = id => {
    if (window.confirm('Are you sure you want to reject this request?')) {
      rejectMutation.mutate(id);
    }
  };

  const handleBulkApprove = () => {
    if (
      window.confirm(`Are you sure you want to approve and apply ${selectedIds.length} requests?`)
    ) {
      bulkApproveMutation.mutate(selectedIds);
    }
  };

  const handleBulkReject = () => {
    if (window.confirm(`Are you sure you want to reject ${selectedIds.length} requests?`)) {
      bulkRejectMutation.mutate(selectedIds);
    }
  };

  const isProcessingBulk = bulkApproveMutation.isLoading || bulkRejectMutation.isLoading;

  if (isLoading) {
    return (
      <div className='flex justify-center items-center h-64'>
        <div className='animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600'></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className='bg-red-50 p-4 rounded-md text-red-700 my-4 max-w-4xl mx-auto'>
        <p>Error loading requests: {getErrorMessage(error)}</p>
      </div>
    );
  }

  return (
    <>
      {!isTab && (
        <>
          <SEO
            title='Divemap - Admin - Certification Edit Requests'
            description='Moderate community certification curriculum contributions'
          />
          <div className='mb-8'>
            <PageTitle>Pending Certification Edit Requests</PageTitle>
            <p className='text-gray-600 dark:text-slate-400 mt-2'>
              Review community suggested corrections for diving certifications. Approved edits are
              safely preserved across restarts.
            </p>
          </div>
        </>
      )}

      <div>
        {requests.length === 0 ? (
          <div className='bg-white dark:bg-slate-800 p-8 text-center rounded-lg border border-gray-200 dark:border-slate-700 shadow-sm'>
            <Check className='w-12 h-12 text-green-500 mx-auto mb-4' />
            <h3 className='text-lg font-medium text-gray-900 dark:text-slate-100'>
              All caught up!
            </h3>
            <p className='text-gray-500 dark:text-slate-400'>
              There are no pending certification edit requests to moderate.
            </p>
          </div>
        ) : (
          <>
            <div className='mb-4 flex flex-col sm:flex-row sm:items-center justify-between bg-white dark:bg-slate-800 p-4 rounded-lg border border-gray-200 dark:border-slate-700 shadow-sm'>
              <div className='flex items-center mb-4 sm:mb-0'>
                <input
                  type='checkbox'
                  checked={selectedIds.length === requests.length && requests.length > 0}
                  onChange={handleSelectAll}
                  className='w-4 h-4 text-blue-600 rounded border-gray-300 dark:border-slate-600 dark:bg-slate-700 focus:ring-blue-500 cursor-pointer'
                  id='selectAll'
                />
                <label
                  htmlFor='selectAll'
                  className='ml-2 text-sm font-medium text-gray-700 dark:text-slate-200 cursor-pointer'
                >
                  Select All ({selectedIds.length} selected)
                </label>
              </div>

              {selectedIds.length > 0 && (
                <div className='flex space-x-3'>
                  <button
                    onClick={handleBulkReject}
                    disabled={isProcessingBulk}
                    className='flex items-center px-4 py-2 text-sm bg-white dark:bg-slate-800 border border-red-200 dark:border-red-900/60 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/40 rounded-md transition-colors disabled:opacity-50'
                  >
                    <X className='w-4 h-4 mr-2' />
                    Reject Selected
                  </button>
                  <button
                    onClick={handleBulkApprove}
                    disabled={isProcessingBulk}
                    className='flex items-center px-4 py-2 text-sm bg-green-600 text-white hover:bg-green-700 rounded-md transition-colors disabled:opacity-50'
                  >
                    <Check className='w-4 h-4 mr-2' />
                    Approve Selected
                  </button>
                </div>
              )}
            </div>

            <div className='grid grid-cols-1 gap-6'>
              {requests.map(req => (
                <div
                  key={req.id}
                  className={`bg-white dark:bg-slate-800 rounded-lg border shadow-sm overflow-hidden flex flex-col md:flex-row transition-colors ${
                    selectedIds.includes(req.id)
                      ? 'border-blue-400 ring-1 ring-blue-400'
                      : 'border-gray-200 dark:border-slate-700'
                  }`}
                >
                  {/* Left Column: Metadata */}
                  <div className='bg-gray-50 dark:bg-slate-900/60 p-6 md:w-1/3 border-b md:border-b-0 md:border-r border-gray-200 dark:border-slate-700 relative'>
                    <div className='absolute top-4 right-4 flex flex-col items-end'>
                      <input
                        type='checkbox'
                        checked={selectedIds.includes(req.id)}
                        onChange={e => handleSelectOne(req.id, e.target.checked)}
                        className='w-5 h-5 text-blue-600 rounded border-gray-300 dark:border-slate-600 dark:bg-slate-700 focus:ring-blue-500 cursor-pointer'
                      />
                      <span className='text-xs text-gray-400 dark:text-slate-400 mt-2 font-mono'>
                        ID: {req.id}
                      </span>
                    </div>

                    <div className='inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium mb-4 bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-200'>
                      <Award className='w-3.5 h-3.5 mr-1' />
                      {req.organization_acronym || req.organization_name}
                    </div>

                    <div className='space-y-4'>
                      <div>
                        <span className='text-xs font-semibold text-gray-400 dark:text-slate-400 tracking-wider block mb-1'>
                          TARGET CERTIFICATION
                        </span>
                        <a
                          href={`/resources/diving-organizations/${(req.organization_slug || req.organization_acronym || '').toLowerCase()}/certifications/${req.certification_slug}`}
                          target='_blank'
                          rel='noopener noreferrer'
                          className='font-bold text-gray-900 dark:text-slate-100 hover:text-blue-600 dark:hover:text-blue-400 inline-flex items-center gap-1 group'
                        >
                          {req.certification_name}
                          <ExternalLink className='w-3.5 h-3.5 opacity-60 group-hover:opacity-100' />
                        </a>
                      </div>

                      <div>
                        <span className='text-xs font-semibold text-gray-400 dark:text-slate-400 tracking-wider block mb-1'>
                          PROPOSED BY
                        </span>
                        <div className='flex items-center text-sm font-medium text-gray-700 dark:text-slate-300'>
                          <User className='w-4 h-4 mr-1 text-gray-400' />
                          {req.requested_by ? (
                            <Link
                              to={`/users/${req.requested_by.username}`}
                              className='text-blue-600 dark:text-blue-400 hover:underline'
                            >
                              {req.requested_by.username}
                            </Link>
                          ) : (
                            'Anonymous'
                          )}
                        </div>
                      </div>

                      <div>
                        <span className='text-xs font-semibold text-gray-400 dark:text-slate-400 tracking-wider block mb-1'>
                          SUBMITTED AT
                        </span>
                        <div className='flex items-center text-sm text-gray-500 dark:text-slate-400'>
                          <Clock className='w-4 h-4 mr-1 text-gray-400' />
                          {req.created_at
                            ? format(new Date(req.created_at), 'MMM d, yyyy HH:mm')
                            : '-'}
                        </div>
                      </div>

                      {req.reference_url && (
                        <div>
                          <span className='text-xs font-semibold text-gray-400 dark:text-slate-400 tracking-wider block mb-1'>
                            REFERENCE / VERIFICATION LINK
                          </span>
                          <a
                            href={req.reference_url}
                            target='_blank'
                            rel='noopener noreferrer'
                            className='text-sm text-blue-600 dark:text-blue-400 hover:underline inline-flex items-center gap-1 break-all'
                          >
                            <Globe className='w-3.5 h-3.5 shrink-0' />
                            {req.reference_url}
                          </a>
                        </div>
                      )}

                      {req.notes && (
                        <div>
                          <span className='text-xs font-semibold text-gray-400 dark:text-slate-400 tracking-wider block mb-1'>
                            CONTRIBUTOR NOTES
                          </span>
                          <p className='text-sm text-gray-600 dark:text-slate-300 italic bg-white dark:bg-slate-800 p-2.5 rounded border border-gray-100 dark:border-slate-700'>
                            &ldquo;{req.notes}&rdquo;
                          </p>
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Right Column: Word-based Diff */}
                  <div className='p-6 md:w-2/3 flex flex-col justify-between'>
                    <div>
                      <div className='flex items-center justify-between border-b border-gray-100 dark:border-slate-700 pb-3 mb-4'>
                        <h4 className='text-xs font-bold text-gray-400 dark:text-slate-400 uppercase tracking-wider'>
                          PROPOSED CHANGES
                        </h4>
                        <span className='text-xs text-gray-400 dark:text-slate-400'>
                          Green = Additions, Red Strike = Deletions
                        </span>
                      </div>

                      <div className='space-y-4'>
                        {Object.entries(req.proposed_changes || {}).map(([field, proposedVal]) => {
                          const currentVal = req.current_values?.[field];

                          if (isLongTextField(field)) {
                            return (
                              <div key={field} className='space-y-1.5'>
                                <div className='flex items-center justify-between'>
                                  <span className='text-xs font-bold text-gray-700 dark:text-slate-200 capitalize'>
                                    {formatFieldName(field)}
                                  </span>
                                  <span className='text-[10px] px-1.5 py-0.5 rounded font-medium bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300'>
                                    Text Diff
                                  </span>
                                </div>
                                <DiffViewer
                                  oldText={currentVal || ''}
                                  newText={proposedVal || ''}
                                />
                              </div>
                            );
                          }

                          return (
                            <div
                              key={field}
                              className='border border-gray-100 dark:border-slate-700 rounded p-3 bg-gray-50/50 dark:bg-slate-900/30'
                            >
                              <div className='flex items-center justify-between mb-2'>
                                <span className='text-xs font-bold text-gray-700 dark:text-slate-200'>
                                  {formatFieldName(field)}
                                </span>
                                <span className='text-[10px] px-1.5 py-0.5 rounded font-medium bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300'>
                                  Modified
                                </span>
                              </div>
                              <div className='grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm'>
                                <div>
                                  <span className='text-[11px] font-semibold text-gray-400 block mb-0.5'>
                                    CURRENT VALUE
                                  </span>
                                  <div className='p-2 rounded bg-red-50/60 dark:bg-red-950/30 text-red-900 dark:text-red-200 font-mono text-xs'>
                                    {String(currentVal ?? '(empty)')}
                                  </div>
                                </div>
                                <div>
                                  <span className='text-[11px] font-semibold text-gray-400 block mb-0.5'>
                                    PROPOSED VALUE
                                  </span>
                                  <div className='p-2 rounded bg-green-50/60 dark:bg-green-950/30 text-green-900 dark:text-green-200 font-mono text-xs font-medium'>
                                    {String(proposedVal ?? '(empty)')}
                                  </div>
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>

                    <div className='flex justify-end space-x-3 pt-6 border-t border-gray-100 dark:border-slate-700 mt-6'>
                      <button
                        onClick={() => handleReject(req.id)}
                        disabled={approveMutation.isLoading || rejectMutation.isLoading}
                        className='px-4 py-2 text-sm text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/40 border border-red-200 dark:border-red-900/60 rounded-md transition-colors'
                      >
                        Reject
                      </button>
                      <button
                        onClick={() => handleApprove(req.id)}
                        disabled={approveMutation.isLoading || rejectMutation.isLoading}
                        className='px-4 py-2 text-sm bg-green-600 hover:bg-green-700 text-white rounded-md transition-colors font-medium flex items-center gap-1.5'
                      >
                        <Check className='w-4 h-4' />
                        Approve & Apply
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </>
  );
};

export default AdminCertificationEditRequests;
