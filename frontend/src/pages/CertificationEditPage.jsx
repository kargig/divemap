import {
  ArrowLeft,
  Save,
  Send,
  Shield,
  ExternalLink,
  CheckCircle,
  HelpCircle,
  RotateCcw,
} from 'lucide-react';
import React, { useState, useEffect } from 'react';
import { Helmet } from 'react-helmet-async';
import toast from 'react-hot-toast';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { Link, useParams, useNavigate } from 'react-router-dom';

import api from '../api';
import PageTitle from '../components/PageTitle';
import SEO from '../components/SEO';
import { AuthContext } from '../contexts/AuthContext';
import { extractErrorMessage as getErrorMessage } from '../utils/apiErrors';

export default function CertificationEditPage() {
  const { orgSlug, certSlug } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const auth = React.useContext(AuthContext);
  const user = auth?.user || null;

  const isAdmin = user && (user.is_admin || user.role === 'admin' || user.is_moderator);

  // Fetch current certification data
  const {
    data: cert,
    isLoading,
    error,
  } = useQuery({
    queryKey: ['certification-edit-detail', orgSlug, certSlug],
    queryFn: async () => {
      const response = await api.get(
        `/api/v1/diving-organizations/${orgSlug}/certifications/${certSlug}`
      );
      return response.data;
    },
    enabled: !!orgSlug && !!certSlug,
  });

  const [form, setForm] = useState({
    name: '',
    slug: '',
    category: '',
    track: 'recreational',
    status: 'active',
    version_year: '',
    apparatus_type: 'open_circuit',
    is_unit_specific: false,
    overhead_environment: 'open_water',
    max_depth: '',
    max_depth_meters: '',
    deco_regime: 'no_decompression',
    max_deco_time_minutes: '',
    bottom_gas_type: 'air',
    gases: '',
    tanks: '',
    deco_time_limit: '',
    min_age: 15,
    min_logged_dives: 0,
    iso_standard: '',
    official_reference_url: '',
    equivalency_tier: '',
    prerequisites: '',
    course_duration: '',
    min_training_dives: 0,
    classroom_hours: '',
    course_summary: '',
    dive_center_notes: '',
    contributor_notes: '',
  });

  // Populate form once cert data loads
  useEffect(() => {
    if (cert) {
      setForm({
        name: cert.name || '',
        slug: cert.slug || '',
        category: cert.category || '',
        track: cert.track || 'recreational',
        status: cert.status || 'active',
        version_year: cert.version_year || '',
        apparatus_type: cert.apparatus_type || 'open_circuit',
        is_unit_specific: cert.is_unit_specific || false,
        overhead_environment: cert.overhead_environment || 'open_water',
        max_depth: cert.max_depth || '',
        max_depth_meters: cert.max_depth_meters ?? '',
        deco_regime: cert.deco_regime || 'no_decompression',
        max_deco_time_minutes: cert.max_deco_time_minutes ?? '',
        bottom_gas_type: cert.bottom_gas_type || 'air',
        gases: cert.gases || '',
        tanks: cert.tanks || '',
        deco_time_limit: cert.deco_time_limit || '',
        min_age: cert.min_age ?? 15,
        min_logged_dives: cert.min_logged_dives ?? 0,
        iso_standard: cert.iso_standard || '',
        official_reference_url: cert.official_reference_url || '',
        equivalency_tier: cert.equivalency_tier || '',
        prerequisites: cert.prerequisites || '',
        course_duration: cert.course_duration || '',
        min_training_dives: cert.min_training_dives ?? 0,
        classroom_hours: cert.classroom_hours ?? '',
        course_summary: cert.course_summary || '',
        dive_center_notes: cert.dive_center_notes || '',
        contributor_notes: '',
      });
    }
  }, [cert]);

  // Sanitize integer inputs for API submission
  const sanitizePayload = payload => {
    const clean = { ...payload };
    [
      'version_year',
      'max_depth_meters',
      'max_deco_time_minutes',
      'classroom_hours',
      'min_age',
      'min_logged_dives',
      'min_training_dives',
    ].forEach(k => {
      if (clean[k] === '' || clean[k] === null || clean[k] === undefined) {
        clean[k] = null;
      } else {
        const parsed = parseInt(clean[k], 10);
        clean[k] = Number.isNaN(parsed) ? null : parsed;
      }
    });
    return clean;
  };

  // Admin Direct Update Mutation
  const adminUpdateMutation = useMutation({
    mutationFn: async data => {
      return api.put(`/api/v1/diving-organizations/${orgSlug}/levels/${cert.id}`, data);
    },
    onSuccess: () => {
      toast.success('Certification updated in database and marked locally modified!');
      queryClient.invalidateQueries(['certification-detail', orgSlug, certSlug]);
      queryClient.invalidateQueries(['admin-organization-certifications']);
      navigate(
        `/resources/diving-organizations/${orgSlug}/certifications/${form.slug || certSlug}`
      );
    },
    onError: err => {
      toast.error(getErrorMessage(err, 'Failed to update certification'));
    },
  });

  // User Suggestion Mutation
  const suggestMutation = useMutation({
    mutationFn: async payload => {
      return api.post(
        `/api/v1/diving-organizations/${orgSlug}/certifications/${certSlug}/suggest-edit`,
        payload
      );
    },
    onSuccess: () => {
      toast.success('Thank you! Your proposed corrections were submitted for admin review.');
      navigate(`/resources/diving-organizations/${orgSlug}/certifications/${certSlug}`);
    },
    onError: err => {
      toast.error(getErrorMessage(err, 'Failed to submit suggestion'));
    },
  });

  // Reset to Seed Mutation (Admin only)
  const resetToSeedMutation = useMutation({
    mutationFn: async () => {
      return api.post(
        `/api/v1/diving-organizations/${orgSlug}/levels/${cert.id}/reset-custom?revert_to_seed=true`
      );
    },
    onSuccess: () => {
      toast.success('Certification reset to official seed and marked future overwritable!');
      queryClient.invalidateQueries(['certification-edit-detail', orgSlug, certSlug]);
      queryClient.invalidateQueries(['certification-detail', orgSlug, certSlug]);
    },
    onError: err => {
      toast.error(getErrorMessage(err, 'Failed to reset certification'));
    },
  });

  const handleResetToSeed = () => {
    if (
      window.confirm(
        `Reset "${cert.name}" to official seed?\n\nThis will re-synchronize all attributes from git assets and allow future backend startup scripts to update it.`
      )
    ) {
      resetToSeedMutation.mutate();
    }
  };

  const handleSubmit = e => {
    e.preventDefault();

    if (!user) {
      toast.error('You must be logged in to edit or suggest corrections');
      return;
    }

    const cleanForm = sanitizePayload(form);

    if (isAdmin) {
      // Direct Admin Update
      const { contributor_notes: _cn, ...updateData } = cleanForm;
      adminUpdateMutation.mutate(updateData);
    } else {
      // Calculate diff for User Suggestion
      const proposed_changes = {};
      const editableFields = [
        'name',
        'track',
        'category',
        'version_year',
        'max_depth',
        'max_depth_meters',
        'deco_regime',
        'bottom_gas_type',
        'gases',
        'tanks',
        'course_duration',
        'min_training_dives',
        'classroom_hours',
        'min_age',
        'min_logged_dives',
        'prerequisites',
        'course_summary',
        'dive_center_notes',
        'iso_standard',
        'official_reference_url',
      ];

      editableFields.forEach(field => {
        const originalVal = cert[field] ?? (typeof cleanForm[field] === 'number' ? null : '');
        const newVal = cleanForm[field] ?? (typeof originalVal === 'number' ? null : '');
        if (newVal !== originalVal && newVal !== '') {
          proposed_changes[field] = cleanForm[field];
        }
      });

      if (Object.keys(proposed_changes).length === 0) {
        toast.error('No changes were made to submit');
        return;
      }

      suggestMutation.mutate({
        proposed_changes,
        reference_url: cleanForm.official_reference_url || null,
        notes: form.contributor_notes || null,
      });
    }
  };

  if (!user) {
    return (
      <div className='max-w-3xl mx-auto px-4 py-16 text-center'>
        <HelpCircle className='w-16 h-16 text-blue-500 mx-auto mb-4' />
        <h2 className='text-2xl font-bold text-gray-900 dark:text-slate-100'>
          Authentication Required
        </h2>
        <p className='text-gray-600 dark:text-slate-400 mt-2 mb-6'>
          Please log in to your Divemap account to propose corrections or edit certification
          standards.
        </p>
        <Link
          to='/login'
          className='inline-flex items-center px-5 py-2.5 bg-blue-600 text-white rounded-xl font-medium hover:bg-blue-700'
        >
          Log In
        </Link>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className='max-w-5xl mx-auto px-4 py-12'>
        <div className='animate-pulse space-y-4'>
          <div className='h-8 w-48 bg-gray-200 dark:bg-slate-700 rounded'></div>
          <div className='h-64 bg-gray-100 dark:bg-slate-800 rounded-2xl'></div>
        </div>
      </div>
    );
  }

  if (error || !cert) {
    return (
      <div className='max-w-3xl mx-auto px-4 py-16 text-center text-red-600'>
        Failed to load certification details.
      </div>
    );
  }

  return (
    <>
      <SEO
        title={`${isAdmin ? 'Edit' : 'Suggest Edit'}: ${cert.name} | Divemap`}
        description={`Contribute and refine technical specifications for ${cert.name}`}
      />
      <div className='max-w-5xl mx-auto px-4 sm:px-6 py-6'>
        {/* Navigation Breadcrumb */}
        <div className='mb-4'>
          <Link
            to={`/resources/diving-organizations/${orgSlug}/certifications/${certSlug}`}
            className='inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-gray-500 dark:text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 transition-colors'
          >
            <ArrowLeft className='w-4 h-4' />
            <span>Back to {cert.name}</span>
          </Link>
        </div>

        {/* Header Block */}
        <div className='bg-white dark:bg-slate-800 rounded-2xl border border-gray-200 dark:border-slate-700 p-5 sm:p-6 mb-6 shadow-sm'>
          <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
            <div>
              <div className='flex items-center gap-2 mb-2'>
                <span className='px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300'>
                  {orgSlug.toUpperCase()}
                </span>
                {isAdmin ? (
                  <span className='inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'>
                    <Shield className='w-3 h-3' />
                    Admin Direct Edit Mode
                  </span>
                ) : (
                  <span className='inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'>
                    <CheckCircle className='w-3 h-3' />
                    Community Contributor Mode
                  </span>
                )}
              </div>
              <h1 className='text-2xl sm:text-3xl font-extrabold text-gray-900 dark:text-slate-100'>
                {isAdmin ? `Edit Certification: ${cert.name}` : `Suggest Corrections: ${cert.name}`}
              </h1>
              <p className='text-xs sm:text-sm text-gray-600 dark:text-slate-300 mt-1 max-w-3xl leading-relaxed'>
                {isAdmin
                  ? 'Changes will be saved directly to the database and flagged as locally modified, preventing them from being overwritten by seed data upon container restarts.'
                  : 'Propose updates to operational envelope, depth, prerequisites, or descriptions. Your changes will be reviewed by an administrator before being applied.'}
              </p>
            </div>

            <div className='flex items-center gap-2 shrink-0 self-start sm:self-auto flex-wrap'>
              {isAdmin && cert.has_custom_edits && (
                <button
                  type='button'
                  onClick={handleResetToSeed}
                  disabled={resetToSeedMutation.isLoading}
                  className='inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800 rounded-xl hover:bg-amber-100 dark:hover:bg-amber-900/60 transition-colors disabled:opacity-50'
                  title='Reset to official git curriculum data and mark as future overwritable'
                >
                  <RotateCcw className='w-3.5 h-3.5' />
                  <span>Reset to Official Seed</span>
                </button>
              )}
              <a
                href={`/resources/diving-organizations/${orgSlug}/certifications/${certSlug}`}
                target='_blank'
                rel='noopener noreferrer'
                className='inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold text-gray-700 dark:text-slate-200 border border-gray-300 dark:border-slate-600 rounded-xl hover:bg-gray-50 dark:hover:bg-slate-700'
              >
                <span>View Live Spec</span>
                <ExternalLink className='w-3.5 h-3.5' />
              </a>
            </div>
          </div>
        </div>

        {/* Unified Full Edit Form */}
        <form onSubmit={handleSubmit} className='space-y-6'>
          {/* Section 1: Identification & Core Taxonomy */}
          <div className='bg-white dark:bg-slate-800 rounded-2xl border border-gray-200 dark:border-slate-700 p-5 sm:p-6 shadow-sm'>
            <h2 className='text-sm font-bold uppercase tracking-wider text-gray-400 dark:text-slate-400 mb-4'>
              1. General &amp; Progression Taxonomy
            </h2>
            <div className='grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4'>
              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Certification Name *
                </label>
                <input
                  type='text'
                  value={form.name}
                  onChange={e => setForm({ ...form, name: e.target.value })}
                  required
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-2 focus:ring-blue-500'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Progression Track *
                </label>
                <select
                  value={form.track}
                  onChange={e => setForm({ ...form, track: e.target.value })}
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-2 focus:ring-blue-500 font-medium'
                >
                  <option value='recreational'>Recreational Core</option>
                  <option value='technical'>Technical Open Circuit</option>
                  <option value='ccr'>Rebreathers (CCR & SCR)</option>
                  <option value='overhead'>Overhead Environments</option>
                  <option value='sidemount'>Sidemount Diving</option>
                  <option value='foundations'>Foundations & Primers</option>
                  <option value='first_aid'>Emergency First Response</option>
                  <option value='gas_blending'>Gas Blending & Service</option>
                  <option value='specialty'>Specialties & Skills</option>
                  <option value='professional'>Professional Leadership</option>
                </select>
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Curriculum Category
                </label>
                <input
                  type='text'
                  value={form.category}
                  onChange={e => setForm({ ...form, category: e.target.value })}
                  placeholder='e.g. Recreational, Technical, Specialties'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-2 focus:ring-blue-500'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Status
                </label>
                <select
                  value={form.status}
                  onChange={e => setForm({ ...form, status: e.target.value })}
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                >
                  <option value='active'>Active</option>
                  <option value='superseded'>Superseded</option>
                  <option value='legacy'>Legacy</option>
                </select>
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Version Year
                </label>
                <input
                  type='number'
                  value={form.version_year}
                  onChange={e => setForm({ ...form, version_year: e.target.value })}
                  placeholder='2024'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Slug
                </label>
                <input
                  type='text'
                  value={form.slug}
                  onChange={e => setForm({ ...form, slug: e.target.value })}
                  disabled={!isAdmin}
                  className={`w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg ${
                    isAdmin
                      ? 'bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                      : 'bg-gray-100 dark:bg-slate-800 text-gray-500 cursor-not-allowed'
                  }`}
                />
              </div>
            </div>
          </div>

          {/* Section 2: Operational Envelope & Depth */}
          <div className='bg-white dark:bg-slate-800 rounded-2xl border border-gray-200 dark:border-slate-700 p-5 sm:p-6 shadow-sm'>
            <h2 className='text-sm font-bold uppercase tracking-wider text-gray-400 dark:text-slate-400 mb-4'>
              2. Operational Envelope &amp; Decompression
            </h2>
            <div className='grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4'>
              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Max Depth (Display Format) *
                </label>
                <input
                  type='text'
                  value={form.max_depth}
                  onChange={e => setForm({ ...form, max_depth: e.target.value })}
                  placeholder='e.g. 18m (60ft) or N/A (Dry Workshop)'
                  required
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Numeric Max Depth (Meters)
                </label>
                <input
                  type='number'
                  value={form.max_depth_meters}
                  onChange={e => setForm({ ...form, max_depth_meters: e.target.value })}
                  placeholder='e.g. 18 or 0'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Decompression Regime
                </label>
                <select
                  value={form.deco_regime}
                  onChange={e => setForm({ ...form, deco_regime: e.target.value })}
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                >
                  <option value='no_decompression'>No Decompression</option>
                  <option value='limited_decompression'>Limited Decompression</option>
                  <option value='unlimited_decompression'>Unlimited Accelerated Deco</option>
                </select>
              </div>

              <div className='sm:col-span-2 lg:col-span-3'>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Decompression Time Limit / Safety Stop Description
                </label>
                <input
                  type='text'
                  value={form.deco_time_limit}
                  onChange={e => setForm({ ...form, deco_time_limit: e.target.value })}
                  placeholder='e.g. No decompression or Max 15 minutes staged deco'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>
            </div>
          </div>

          {/* Section 3: Breathing Gases & Apparatus */}
          <div className='bg-white dark:bg-slate-800 rounded-2xl border border-gray-200 dark:border-slate-700 p-5 sm:p-6 shadow-sm'>
            <h2 className='text-sm font-bold uppercase tracking-wider text-gray-400 dark:text-slate-400 mb-4'>
              3. Breathing Gases &amp; Apparatus Rig
            </h2>
            <div className='grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4'>
              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Bottom Gas Type
                </label>
                <select
                  value={form.bottom_gas_type}
                  onChange={e => setForm({ ...form, bottom_gas_type: e.target.value })}
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                >
                  <option value='air'>Air (21% O2)</option>
                  <option value='nitrox'>Enriched Air Nitrox (up to 40%)</option>
                  <option value='triox'>Triox / Helitrox</option>
                  <option value='normoxic_trimix'>Normoxic Trimix (&gt;=18% O2)</option>
                  <option value='hypoxic_trimix'>Hypoxic Trimix (&lt;18% O2)</option>
                  <option value='medical_oxygen'>Medical Oxygen (100% O2)</option>
                </select>
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Gases Description (Display)
                </label>
                <input
                  type='text'
                  value={form.gases}
                  onChange={e => setForm({ ...form, gases: e.target.value })}
                  placeholder='e.g. Air, EAN32, or 100% Medical O2'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Apparatus Type
                </label>
                <select
                  value={form.apparatus_type}
                  onChange={e => setForm({ ...form, apparatus_type: e.target.value })}
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                >
                  <option value='open_circuit'>Open Circuit</option>
                  <option value='closed_circuit_rebreather'>Type T Technical eCCR</option>
                  <option value='recreational_ccr'>Type R Recreational eCCR</option>
                  <option value='semi_closed_rebreather'>Semi-Closed Rebreather (SCR)</option>
                </select>
              </div>

              <div className='sm:col-span-2'>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Tanks &amp; Configuration Rig
                </label>
                <input
                  type='text'
                  value={form.tanks}
                  onChange={e => setForm({ ...form, tanks: e.target.value })}
                  placeholder='e.g. Single cylinder, Twinset + 1 deco stage, Sidemount'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Overhead Environment
                </label>
                <select
                  value={form.overhead_environment}
                  onChange={e => setForm({ ...form, overhead_environment: e.target.value })}
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                >
                  <option value='open_water'>Open Water</option>
                  <option value='cavern'>Cavern (Daylight)</option>
                  <option value='cave'>Full Cave</option>
                  <option value='wreck_penetration'>Wreck Penetration</option>
                </select>
              </div>
            </div>
          </div>

          {/* Section 4: Training Requirements & Prerequisites */}
          <div className='bg-white dark:bg-slate-800 rounded-2xl border border-gray-200 dark:border-slate-700 p-5 sm:p-6 shadow-sm'>
            <h2 className='text-sm font-bold uppercase tracking-wider text-gray-400 dark:text-slate-400 mb-4'>
              4. Training Syllabus &amp; Entry Gates
            </h2>
            <div className='grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-4'>
              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Course Duration
                </label>
                <input
                  type='text'
                  value={form.course_duration}
                  onChange={e => setForm({ ...form, course_duration: e.target.value })}
                  placeholder='e.g. 3 to 4 Days'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Required Training Dives
                </label>
                <input
                  type='number'
                  value={form.min_training_dives}
                  onChange={e => setForm({ ...form, min_training_dives: e.target.value })}
                  placeholder='e.g. 4'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Classroom / Theory Hours
                </label>
                <input
                  type='number'
                  value={form.classroom_hours}
                  onChange={e => setForm({ ...form, classroom_hours: e.target.value })}
                  placeholder='e.g. 14'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Minimum Age
                </label>
                <input
                  type='number'
                  value={form.min_age}
                  onChange={e => setForm({ ...form, min_age: e.target.value })}
                  placeholder='10, 15, 18'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>
            </div>

            <div>
              <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                Prerequisites Description
              </label>
              <textarea
                rows='3'
                value={form.prerequisites}
                onChange={e => setForm({ ...form, prerequisites: e.target.value })}
                placeholder='Detailed prerequisite qualifications, medical clearance, prior certifications...'
                className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 leading-relaxed'
              />
            </div>
          </div>

          {/* Section 5: Course Overview & Delivery Notes */}
          <div className='bg-white dark:bg-slate-800 rounded-2xl border border-gray-200 dark:border-slate-700 p-5 sm:p-6 shadow-sm space-y-4'>
            <h2 className='text-sm font-bold uppercase tracking-wider text-gray-400 dark:text-slate-400'>
              5. Course Descriptions &amp; Standards
            </h2>

            <div>
              <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                Course Overview &amp; Learning Objectives
              </label>
              <textarea
                rows='4'
                value={form.course_summary}
                onChange={e => setForm({ ...form, course_summary: e.target.value })}
                placeholder='Factual overview of knowledge modules, skills acquired, and student outcomes...'
                className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 leading-relaxed'
              />
            </div>

            <div>
              <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                Dive Center Notes &amp; Practical Delivery
              </label>
              <textarea
                rows='4'
                value={form.dive_center_notes}
                onChange={e => setForm({ ...form, dive_center_notes: e.target.value })}
                placeholder='Operational logistics, ratios, mandatory drills, realistic scenario guidelines...'
                className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 leading-relaxed'
              />
            </div>

            <div className='grid grid-cols-1 sm:grid-cols-2 gap-4'>
              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  ISO / EN Standard
                </label>
                <input
                  type='text'
                  value={form.iso_standard}
                  onChange={e => setForm({ ...form, iso_standard: e.target.value })}
                  placeholder='e.g. ISO 24801-2 / EN 14153-2'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>

              <div>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Official Reference / Verification URL *
                </label>
                <input
                  type='url'
                  value={form.official_reference_url}
                  onChange={e => setForm({ ...form, official_reference_url: e.target.value })}
                  placeholder='https://agency.com/standards/course-guide.pdf'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>
            </div>

            {!isAdmin && (
              <div className='pt-2'>
                <label className='block text-xs font-semibold text-gray-700 dark:text-slate-300 mb-1'>
                  Contributor Notes / Justification
                </label>
                <input
                  type='text'
                  value={form.contributor_notes}
                  onChange={e => setForm({ ...form, contributor_notes: e.target.value })}
                  placeholder='Briefly describe why this correction is being proposed (e.g. 2026 standard update)...'
                  className='w-full px-3 py-2 text-sm border border-gray-300 dark:border-slate-600 rounded-lg bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                />
              </div>
            )}
          </div>

          {/* Action Bar */}
          <div className='flex items-center justify-end gap-3 pt-4'>
            <Link
              to={`/resources/diving-organizations/${orgSlug}/certifications/${certSlug}`}
              className='px-5 py-2.5 text-sm font-medium text-gray-600 dark:text-slate-300 hover:bg-gray-100 dark:hover:bg-slate-800 rounded-xl transition-colors'
            >
              Cancel
            </Link>

            <button
              type='submit'
              disabled={adminUpdateMutation.isLoading || suggestMutation.isLoading}
              className={`flex items-center gap-2 px-6 py-2.5 text-sm font-bold text-white rounded-xl shadow-sm transition-all disabled:opacity-50 ${
                isAdmin
                  ? 'bg-blue-600 hover:bg-blue-700 active:bg-blue-800'
                  : 'bg-emerald-600 hover:bg-emerald-700 active:bg-emerald-800'
              }`}
            >
              {isAdmin ? <Save className='w-4 h-4' /> : <Send className='w-4 h-4' />}
              <span>
                {adminUpdateMutation.isLoading || suggestMutation.isLoading
                  ? 'Saving...'
                  : isAdmin
                    ? 'Save Changes to Database'
                    : 'Submit Suggestion for Review'}
              </span>
            </button>
          </div>
        </form>
      </div>
    </>
  );
}
