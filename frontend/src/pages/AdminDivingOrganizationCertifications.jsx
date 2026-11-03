import { Trash2, Edit, Plus, Search, Loader, Save, ArrowLeft, MoreHorizontal } from 'lucide-react';
import { useState } from 'react';
import toast from 'react-hot-toast';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { useParams, useNavigate } from 'react-router-dom';

import api from '../api';
import PageTitle from '../components/PageTitle';
import SEO from '../components/SEO';
import Modal from '../components/ui/Modal';
import { useAuth } from '../contexts/AuthContext';

const CertificationFormFields = ({ certForm, setCertForm, isEdit = false }) => (
  <div className='space-y-4'>
    <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-name`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Name *
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-name`}
          type='text'
          value={certForm.name}
          onChange={e => setCertForm({ ...certForm, name: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='Open Water Diver'
        />
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-slug`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Slug
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-slug`}
          type='text'
          value={certForm.slug}
          onChange={e => setCertForm({ ...certForm, slug: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='open-water-diver'
        />
      </div>
    </div>

    <div className='grid grid-cols-1 md:grid-cols-3 gap-4'>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-category`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Category
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-category`}
          type='text'
          value={certForm.category}
          onChange={e => setCertForm({ ...certForm, category: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='Recreational, Technical, etc.'
        />
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-status`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Lifecycle Status
        </label>
        <select
          id={`${isEdit ? 'edit-' : ''}cert-status`}
          value={certForm.status}
          onChange={e => setCertForm({ ...certForm, status: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
        >
          <option value='active'>Active</option>
          <option value='superseded'>Superseded</option>
          <option value='legacy'>Legacy</option>
        </select>
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-version-year`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Version Year
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-version-year`}
          type='number'
          value={certForm.version_year}
          onChange={e =>
            setCertForm({
              ...certForm,
              version_year: e.target.value ? parseInt(e.target.value) : '',
            })
          }
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='2024'
        />
      </div>
    </div>

    <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-apparatus`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Apparatus Type
        </label>
        <select
          id={`${isEdit ? 'edit-' : ''}cert-apparatus`}
          value={certForm.apparatus_type}
          onChange={e => setCertForm({ ...certForm, apparatus_type: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
        >
          <option value='open_circuit'>Open Circuit</option>
          <option value='closed_circuit_rebreather'>CCR Rebreather</option>
          <option value='semi_closed'>Semi-Closed Rebreather</option>
        </select>
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-overhead`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Environment
        </label>
        <select
          id={`${isEdit ? 'edit-' : ''}cert-overhead`}
          value={certForm.overhead_environment}
          onChange={e => setCertForm({ ...certForm, overhead_environment: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
        >
          <option value='open_water'>Open Water</option>
          <option value='cavern'>Cavern (Daylight)</option>
          <option value='cave'>Full Cave</option>
          <option value='advanced_cave'>Advanced Cave</option>
          <option value='wreck_penetration'>Wreck Penetration</option>
        </select>
      </div>
    </div>

    <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-max-depth`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Max Depth (Display)
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-max-depth`}
          type='text'
          value={certForm.max_depth}
          onChange={e => setCertForm({ ...certForm, max_depth: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='18m (60ft)'
        />
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-max-depth-meters`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Max Depth (Numeric Meters)
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-max-depth-meters`}
          type='number'
          value={certForm.max_depth_meters}
          onChange={e =>
            setCertForm({
              ...certForm,
              max_depth_meters: e.target.value ? parseInt(e.target.value) : '',
            })
          }
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='18'
        />
      </div>
    </div>

    <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-deco-regime`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Decompression Regime
        </label>
        <select
          id={`${isEdit ? 'edit-' : ''}cert-deco-regime`}
          value={certForm.deco_regime}
          onChange={e => setCertForm({ ...certForm, deco_regime: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
        >
          <option value='no_decompression'>No Decompression</option>
          <option value='limited_decompression'>Limited Decompression</option>
          <option value='unlimited_decompression'>Unlimited Accelerated Deco</option>
        </select>
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-bottom-gas`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Bottom Gas Type
        </label>
        <select
          id={`${isEdit ? 'edit-' : ''}cert-bottom-gas`}
          value={certForm.bottom_gas_type}
          onChange={e => setCertForm({ ...certForm, bottom_gas_type: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
        >
          <option value='air'>Air</option>
          <option value='nitrox'>Enriched Air Nitrox</option>
          <option value='triox'>Triox</option>
          <option value='normoxic_trimix'>Normoxic Trimix</option>
          <option value='hypoxic_trimix'>Hypoxic Trimix</option>
        </select>
      </div>
    </div>

    <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-gases`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Gases (Display)
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-gases`}
          type='text'
          value={certForm.gases}
          onChange={e => setCertForm({ ...certForm, gases: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='Air, Nitrox, Trimix'
        />
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-tanks`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Tanks / Rig
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-tanks`}
          type='text'
          value={certForm.tanks}
          onChange={e => setCertForm({ ...certForm, tanks: e.target.value })}
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='Single, Double, Sidemount'
        />
      </div>
    </div>

    <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-min-age`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Minimum Age
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-min-age`}
          type='number'
          value={certForm.min_age}
          onChange={e =>
            setCertForm({ ...certForm, min_age: e.target.value ? parseInt(e.target.value) : '' })
          }
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='15'
        />
      </div>
      <div>
        <label
          htmlFor={`${isEdit ? 'edit-' : ''}cert-min-dives`}
          className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
        >
          Logged Dives Required
        </label>
        <input
          id={`${isEdit ? 'edit-' : ''}cert-min-dives`}
          type='number'
          value={certForm.min_logged_dives}
          onChange={e =>
            setCertForm({
              ...certForm,
              min_logged_dives: e.target.value ? parseInt(e.target.value) : '',
            })
          }
          className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
          placeholder='0'
        />
      </div>
    </div>

    <div>
      <label
        htmlFor={`${isEdit ? 'edit-' : ''}cert-prerequisites`}
        className='block text-sm font-medium text-gray-700 dark:text-slate-200 mb-1'
      >
        Prerequisites Description
      </label>
      <textarea
        id={`${isEdit ? 'edit-' : ''}cert-prerequisites`}
        value={certForm.prerequisites}
        onChange={e => setCertForm({ ...certForm, prerequisites: e.target.value })}
        rows='3'
        className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 rounded-md bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 focus:ring-blue-500'
        placeholder='Prerequisites for this certification...'
      />
    </div>
  </div>
);

const AdminDivingOrganizationCertifications = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const { identifier } = useParams();
  const navigate = useNavigate();

  // Certification management state
  const [showCreateCertModal, setShowCreateCertModal] = useState(false);
  const [showEditCertModal, setShowEditCertModal] = useState(false);
  const [editingCert, setEditingCert] = useState(null);
  const [certForm, setCertForm] = useState({
    name: '',
    slug: '',
    category: '',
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
    equivalency_tier: '',
    prerequisites: '',
  });
  const [searchTerm, setSearchTerm] = useState('');

  // Fetch organization data to verify it exists and get ID/Details
  const { data: organization, isLoading: isOrgLoading } = useQuery(
    ['admin-diving-organization', identifier],
    () => api.get(`/api/v1/diving-organizations/${identifier}`),
    {
      select: response => response.data,
      onError: () => {
        toast.error('Organization not found');
        navigate('/admin/diving-organizations');
      },
    }
  );

  // Fetch certifications data
  const { data: certifications, isLoading: isCertsLoading } = useQuery(
    ['admin-organization-certifications', identifier],
    () => api.get(`/api/v1/diving-organizations/${identifier}/levels`),
    {
      select: response => response.data,
      enabled: !!organization,
    }
  );

  // Certification mutations
  const createCertMutation = useMutation(
    certData =>
      api.post(`/api/v1/diving-organizations/${identifier}/levels`, {
        ...certData,
        diving_organization_id: organization?.id,
      }),
    {
      onSuccess: () => {
        queryClient.invalidateQueries(['admin-organization-certifications', identifier]);
        toast.success('Certification created successfully!');
        setShowCreateCertModal(false);
        resetCertForm();
      },
      onError: _error => {
        toast.error('Failed to create certification');
      },
    }
  );

  const updateCertMutation = useMutation(
    ({ id, data }) => api.put(`/api/v1/diving-organizations/${identifier}/levels/${id}`, data),
    {
      onSuccess: () => {
        queryClient.invalidateQueries(['admin-organization-certifications', identifier]);
        toast.success('Certification updated successfully!');
        setShowEditCertModal(false);
        setEditingCert(null);
        resetCertForm();
      },
      onError: _error => {
        toast.error('Failed to update certification');
      },
    }
  );

  const deleteCertMutation = useMutation(
    id => api.delete(`/api/v1/diving-organizations/${identifier}/levels/${id}`),
    {
      onSuccess: () => {
        queryClient.invalidateQueries(['admin-organization-certifications', identifier]);
        toast.success('Certification deleted successfully!');
      },
      onError: _error => {
        toast.error('Failed to delete certification');
      },
    }
  );

  // Form handlers
  const handleCreateCert = () => {
    createCertMutation.mutate(certForm);
  };

  const handleEditCert = cert => {
    setEditingCert(cert);
    setCertForm({
      name: cert.name || '',
      slug: cert.slug || '',
      category: cert.category || '',
      status: cert.status || 'active',
      version_year: cert.version_year || '',
      apparatus_type: cert.apparatus_type || 'open_circuit',
      is_unit_specific: cert.is_unit_specific || false,
      overhead_environment: cert.overhead_environment || 'open_water',
      max_depth: cert.max_depth || '',
      max_depth_meters: cert.max_depth_meters || '',
      deco_regime: cert.deco_regime || 'no_decompression',
      max_deco_time_minutes: cert.max_deco_time_minutes || '',
      bottom_gas_type: cert.bottom_gas_type || 'air',
      gases: cert.gases || '',
      tanks: cert.tanks || '',
      deco_time_limit: cert.deco_time_limit || '',
      min_age: cert.min_age ?? 15,
      min_logged_dives: cert.min_logged_dives ?? 0,
      iso_standard: cert.iso_standard || '',
      equivalency_tier: cert.equivalency_tier || '',
      prerequisites: cert.prerequisites || '',
    });
    setShowEditCertModal(true);
  };

  const handleUpdateCert = () => {
    updateCertMutation.mutate({ id: editingCert.id, data: certForm });
  };

  const handleDeleteCert = cert => {
    if (window.confirm(`Are you sure you want to delete certification "${cert.name}"?`)) {
      deleteCertMutation.mutate(cert.id);
    }
  };

  const resetCertForm = () => {
    setCertForm({
      name: '',
      slug: '',
      category: '',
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
      equivalency_tier: '',
      prerequisites: '',
    });
  };

  // Filter certifications based on search term
  const filteredCertifications =
    certifications?.filter(
      cert =>
        cert.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        (cert.category && cert.category.toLowerCase().includes(searchTerm.toLowerCase()))
    ) || [];

  if (!user?.is_admin) {
    return (
      <div className='text-center py-12'>
        <p className='text-red-600'>Access denied. Admin privileges required.</p>
      </div>
    );
  }

  if (isOrgLoading) {
    return (
      <div className='flex justify-center items-center h-screen'>
        <Loader className='h-8 w-8 animate-spin text-blue-600' />
      </div>
    );
  }

  return (
    <>
      <SEO
        title='Divemap - Admin - Organization Certifications'
        description='Divemap Admin Dashboard'
      />
      <div className='w-full max-w-full py-4 sm:py-6 pr-4 sm:pr-6 pl-2 sm:pl-4'>
        <div className='mb-8'>
          <button
            onClick={() => navigate('/admin/diving-organizations')}
            className='flex items-center text-gray-600 hover:text-gray-900 mb-4'
          >
            <ArrowLeft className='h-4 w-4 mr-1' />
            Back to Organizations
          </button>
          <div className='flex items-center gap-6'>
            {organization?.logo_url && (
              <div className='flex-shrink-0 h-16 w-32 flex items-center justify-center bg-white rounded-md border border-gray-200 dark:border-slate-700 overflow-hidden p-2 shadow-sm'>
                <img
                  src={organization.logo_url}
                  alt={organization.name}
                  className='max-h-full max-w-full object-contain'
                />
              </div>
            )}
            <div>
              <PageTitle>{organization?.name} Certifications</PageTitle>
              <p className='text-gray-600 mt-2'>
                Manage certification levels for {organization?.name} ({organization?.acronym})
              </p>
            </div>
          </div>
        </div>

        {/* Search and Actions Bar */}
        <div className='flex flex-col sm:flex-row gap-4 mb-6'>
          <div className='flex-1 relative'>
            <Search className='absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 h-4 w-4' />
            <input
              type='text'
              placeholder='Search certifications...'
              value={searchTerm}
              onChange={e => setSearchTerm(e.target.value)}
              className='w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent'
            />
          </div>
          <div className='flex gap-2'>
            <button
              onClick={() => setShowCreateCertModal(true)}
              className='flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors'
            >
              <Plus className='h-4 w-4' />
              Add Certification
            </button>
          </div>
        </div>

        {/* Certifications Table */}
        <div className='bg-white rounded-lg shadow overflow-hidden'>
          <div className='overflow-x-auto'>
            <table className='min-w-full divide-y divide-gray-200'>
              <thead className='bg-gray-50 dark:bg-slate-900/60'>
                <tr>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Name
                  </th>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Category
                  </th>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Max Depth
                  </th>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Gases
                  </th>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Tanks
                  </th>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Deco Limit
                  </th>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Prerequisites
                  </th>
                  <th className='px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider'>
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className='bg-white dark:bg-slate-800 divide-y divide-gray-200 dark:divide-slate-700'>
                {isCertsLoading ? (
                  <tr>
                    <td colSpan='7' className='px-6 py-4 text-center'>
                      <Loader className='h-6 w-6 animate-spin mx-auto text-gray-400' />
                    </td>
                  </tr>
                ) : filteredCertifications.length === 0 ? (
                  <tr>
                    <td colSpan='7' className='px-6 py-4 text-center text-gray-500'>
                      No certifications found
                    </td>
                  </tr>
                ) : (
                  filteredCertifications.map((cert, index) => (
                    <tr
                      key={cert.id}
                      className={`${index % 2 === 0 ? 'bg-white' : 'bg-gray-50 dark:bg-slate-900/60'} hover:bg-gray-100`}
                    >
                      <td className='px-6 py-4 whitespace-nowrap'>
                        <div className='text-sm font-medium text-gray-900 dark:text-slate-100'>
                          {cert.name}
                        </div>
                      </td>
                      <td className='px-6 py-4 whitespace-nowrap text-sm text-gray-900'>
                        {cert.category || '-'}
                      </td>
                      <td className='px-6 py-4 whitespace-nowrap text-sm text-gray-900'>
                        {cert.max_depth || '-'}
                      </td>
                      <td className='px-6 py-4 whitespace-nowrap text-sm text-gray-900'>
                        {cert.gases || '-'}
                      </td>
                      <td className='px-6 py-4 whitespace-nowrap text-sm text-gray-900'>
                        {cert.tanks || '-'}
                      </td>
                      <td className='px-6 py-4 whitespace-nowrap text-sm text-gray-900'>
                        {cert.deco_time_limit || '-'}
                      </td>
                      <td
                        className='px-6 py-4 text-sm text-gray-900 max-w-xs truncate'
                        title={cert.prerequisites}
                      >
                        {cert.prerequisites || '-'}
                      </td>
                      <td className='px-6 py-4 whitespace-nowrap text-sm font-medium'>
                        <div className='flex items-center gap-2'>
                          <button
                            onClick={() => handleEditCert(cert)}
                            className='text-blue-600 hover:text-blue-900 p-1 rounded'
                          >
                            <Edit className='h-4 w-4' />
                          </button>
                          <button
                            onClick={() => handleDeleteCert(cert)}
                            className='text-red-600 hover:text-red-900 p-1 rounded'
                          >
                            <Trash2 className='h-4 w-4' />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Create Certification Modal */}
        <Modal
          isOpen={showCreateCertModal}
          onClose={() => {
            setShowCreateCertModal(false);
            resetCertForm();
          }}
          title='Create New Certification'
          className='max-w-3xl max-h-[90vh] overflow-y-auto'
        >
          <CertificationFormFields certForm={certForm} setCertForm={setCertForm} />

          <div className='flex justify-end gap-3 mt-6'>
            <button
              onClick={() => {
                setShowCreateCertModal(false);
                resetCertForm();
              }}
              className='px-4 py-2 text-gray-700 bg-gray-200 rounded-md hover:bg-gray-300'
            >
              Cancel
            </button>
            <button
              onClick={handleCreateCert}
              disabled={!certForm.name || createCertMutation.isLoading}
              className='flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50'
            >
              {createCertMutation.isLoading ? (
                <Loader className='h-4 w-4 animate-spin' />
              ) : (
                <Save className='h-4 w-4' />
              )}
              Create Certification
            </button>
          </div>
        </Modal>

        {/* Edit Certification Modal */}
        <Modal
          isOpen={showEditCertModal && !!editingCert}
          onClose={() => setShowEditCertModal(false)}
          title='Edit Certification'
          className='max-w-3xl max-h-[90vh] overflow-y-auto'
        >
          <CertificationFormFields certForm={certForm} setCertForm={setCertForm} isEdit />

          <div className='flex justify-end gap-3 mt-6'>
            <button
              onClick={() => {
                setShowEditCertModal(false);
                resetCertForm();
              }}
              className='px-4 py-2 text-gray-700 bg-gray-200 rounded-md hover:bg-gray-300'
            >
              Cancel
            </button>
            <button
              onClick={handleUpdateCert}
              disabled={!certForm.name || updateCertMutation.isLoading}
              className='flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50'
            >
              {updateCertMutation.isLoading ? (
                <Loader className='h-4 w-4 animate-spin' />
              ) : (
                <Save className='h-4 w-4' />
              )}
              Update Certification
            </button>
          </div>
        </Modal>
      </div>
    </>
  );
};

export default AdminDivingOrganizationCertifications;
