/* global Notification */
import { Modal, Dropdown, Tooltip } from 'antd';
import {
  MoreVertical,
  User,
  Mail,
  Calendar,
  Shield,
  Award,
  Activity,
  Lock,
  Plus,
  Edit,
  Trash2,
  X,
  Camera,
  Building2,
  Key,
  Users,
  Bell,
  Settings,
  ExternalLink,
  Smartphone,
  Link as LinkIcon,
  MessageSquare,
  TrendingUp,
  Wind,
  Droplets,
  Notebook,
  MapPin,
  Map,
  Star,
  Gauge,
  Bookmark,
  Eye,
  Globe,
  FolderHeart,
  Loader2,
  Ticket,
  HeartPulse,
  HelpCircle,
} from 'lucide-react';
import { useState, useEffect, useMemo } from 'react';
import { useForm, FormProvider } from 'react-hook-form';
import toast from 'react-hot-toast';
import { useQuery, useMutation } from 'react-query';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';

import api, {
  getUserPublicProfile,
  getMyLists,
  createList,
  updateCollaboratorPreference,
} from '../api';
import Avatar from '../components/Avatar';
import AvatarEditor from '../components/AvatarEditor';
import { FormField } from '../components/forms/FormField';
import MaskedEmail from '../components/MaskedEmail';
import OrganizationLogo from '../components/OrganizationLogo';
import PageTitle from '../components/PageTitle';
import ProfileCompactHeader from '../components/profile/ProfileCompactHeader';
import ProfileStatsDashboard from '../components/profile/ProfileStatsDashboard';
import SEO from '../components/SEO';
import { getSocialMediaIcon } from '../components/SocialMediaIcons';
import ThemeToggle from '../components/ThemeToggle';
import Button from '../components/ui/Button';
import DepthIcon from '../components/ui/DepthIcon';
import { useAuth } from '../contexts/AuthContext';
import { useAuthConfig } from '../hooks/useAuthConfig';
import * as authService from '../services/auth';
import { getDivingCenters } from '../services/divingCenters';
import appleAuth from '../utils/appleAuth';
import { getFullAvatarUrl } from '../utils/avatarHelpers';
import { formatDate } from '../utils/dateHelpers';
import { confirmDestructiveAction } from '../utils/dialogUtils';
import { facebookAuth } from '../utils/facebookAuth';
import {
  profileSchema,
  certificationSchema,
  changePasswordSchema,
  socialLinkSchema,
  createResolver,
  getErrorMessage,
} from '../utils/formHelpers';
import { slugify } from '../utils/slugify';
import { formatGases } from '../utils/textHelpers';

const Profile = () => {
  const { user, updateUser, logout } = useAuth();
  const { data: authConfig } = useAuthConfig();
  const navigate = useNavigate();
  const { tab } = useParams();
  const [searchParams] = useSearchParams();

  useEffect(() => {
    if (searchParams.get('tab') === 'bookings') {
      navigate('/profile/bookings', { replace: true });
    }
  }, [searchParams, navigate]);

  const validTabs = useMemo(
    () => ['stats', 'account', 'credentials', 'operations', 'preferences'],
    []
  );
  const [activeTab, setActiveTab] = useState(() => {
    return validTabs.includes(tab) ? tab : 'stats';
  });

  useEffect(() => {
    if (tab && validTabs.includes(tab) && tab !== activeTab) {
      setActiveTab(tab);
    }
  }, [tab, validTabs]);

  useEffect(() => {
    const onPopState = () => {
      const parts = window.location.pathname.split('/');
      const currentTab = parts[2];
      if (validTabs.includes(currentTab)) {
        setActiveTab(currentTab);
      } else {
        setActiveTab('stats');
      }
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, [validTabs]);

  const handleTabChange = newTab => {
    if (newTab === activeTab) return;
    setActiveTab(newTab);
    window.history.pushState(null, '', `/profile/${newTab}`);
  };

  const isSyntheticEmail = Boolean(user?.email?.endsWith('.invalid'));
  const [isEditing, setIsEditing] = useState(false);
  const [isAvatarModalOpen, setIsAvatarModalOpen] = useState(false);
  const [facebookActionLoading, setFacebookActionLoading] = useState(false);
  const [appleActionLoading, setAppleActionLoading] = useState(false);
  const [isChangingPassword, setIsChangingPassword] = useState(false);

  const fbAppId = authConfig?.facebook?.app_id || import.meta.env.VITE_FACEBOOK_APP_ID;
  const isFacebookEnabled = Boolean(
    authConfig?.facebook?.enabled && fbAppId && fbAppId !== 'undefined'
  );
  const isAppleEnabled = appleAuth.isAvailable(authConfig);
  const [isAddingCertification, setIsAddingCertification] = useState(false);
  const [editingCertification, setEditingCertification] = useState(null);
  const [availableLevels, setAvailableLevels] = useState([]);
  const [isAddingSocialLink, setIsAddingSocialLink] = useState(false);

  const [lists, setLists] = useState([]);
  const [loadingLists, setLoadingLists] = useState(true);
  const [isAddingList, setIsAddingList] = useState(false);
  const [newListTitle, setNewListTitle] = useState('');
  const [newListDescription, setNewListDescription] = useState('');
  const [newListIsPublic, setNewListIsPublic] = useState(true);
  const [newListShowOnProfile, setNewListShowOnProfile] = useState(true);
  const [creatingList, setCreatingList] = useState(false);

  const fetchLists = async () => {
    try {
      setLoadingLists(true);
      const data = await getMyLists();
      setLists(data);
    } catch (err) {
      console.error('Failed to load lists:', err);
    } finally {
      setLoadingLists(false);
    }
  };

  useEffect(() => {
    if (user) {
      fetchLists();
    }
  }, [user]);

  const handleCreateList = async e => {
    e.preventDefault();
    if (!newListTitle.trim()) return;
    setCreatingList(true);
    try {
      await createList({
        title: newListTitle,
        description: newListDescription,
        is_public: newListIsPublic,
        show_on_profile: newListShowOnProfile,
      });
      toast.success('Curated list created successfully!');
      setNewListTitle('');
      setNewListDescription('');
      setNewListIsPublic(true);
      setNewListShowOnProfile(true);
      setIsAddingList(false);
      fetchLists();
    } catch (err) {
      toast.error(`Failed to create list: ${err.message || 'An error occurred'}`);
    } finally {
      setCreatingList(false);
    }
  };

  // Profile Form
  const profileMethods = useForm({
    resolver: createResolver(profileSchema),
    mode: 'onChange',
    defaultValues: {
      username: user?.username || '',
      name: user?.name || '',
      email: user?.email || '',
      number_of_dives: user?.number_of_dives || 0,
      buddy_visibility: user?.buddy_visibility || 'public',
    },
  });

  const {
    register: registerProfile,
    handleSubmit: handleSubmitProfile,
    formState: { errors: profileErrors },
    reset: resetProfile,
  } = profileMethods;

  // Sync profile form when user data loads/changes
  useEffect(() => {
    if (user) {
      resetProfile({
        username: user.username || '',
        name: user.name || '',
        email: user.email || '',
        number_of_dives: user.number_of_dives || 0,
        buddy_visibility: user.buddy_visibility || 'public',
      });
    }
  }, [user, resetProfile]);

  // Social Link Form
  const socialLinkMethods = useForm({
    resolver: createResolver(socialLinkSchema),
    mode: 'onChange',
    defaultValues: {
      platform: '',
      url: '',
    },
  });

  const {
    register: registerSocialLink,
    handleSubmit: handleSubmitSocialLink,
    reset: resetSocialLink,
    formState: { errors: socialLinkErrors },
  } = socialLinkMethods;

  // Certification Form
  const certMethods = useForm({
    resolver: createResolver(certificationSchema),
    mode: 'onChange',
  });

  const {
    register: registerCert,
    handleSubmit: handleSubmitCert,
    formState: { errors: certErrors },
    reset: resetCert,
    setValue: setValueCert,
    watch: watchCert,
  } = certMethods;

  const selectedOrgId = watchCert('diving_organization_id');

  useEffect(() => {
    if (selectedOrgId) {
      api
        .get(`/api/v1/diving-organizations/${selectedOrgId}/levels`)
        .then(res => setAvailableLevels(res.data))
        .catch(err => {
          console.error('Failed to fetch levels', err);
          setAvailableLevels([]);
        });
    } else {
      setAvailableLevels([]);
    }
  }, [selectedOrgId]);

  // Password Form
  const passwordMethods = useForm({
    resolver: createResolver(changePasswordSchema),
    mode: 'onChange',
  });

  const {
    register: registerPassword,
    handleSubmit: handleSubmitPassword,
    formState: { errors: passwordErrors },
    reset: resetPassword,
  } = passwordMethods;

  // Mutations
  const updateProfileMutation = useMutation(data => api.put('/api/v1/users/me', data), {
    onSuccess: (response, variables) => {
      // If the username was explicitly updated and changed, we must force a logout
      // because the JWT token's 'sub' claim contains the old username.
      if (variables.username && variables.username !== user.username) {
        logout();
        toast.success('Username successfully updated! Please log in again.');
        navigate('/login');
      } else {
        updateUser(response.data);
        if (variables.email) {
          toast.success(
            'Email updated! Please check your inbox to verify the new address before enabling email notifications.'
          );
        } else {
          toast.success('Profile updated successfully!');
        }
        setIsEditing(false);
      }
    },
    onError: error => {
      toast.error(error.response?.data?.detail || 'Failed to update profile');
    },
  });

  const addSocialLinkMutation = useMutation(
    data => api.post('/api/v1/users/me/social-links', data),
    {
      onSuccess: response => {
        // Optimistically update local user state or re-fetch user
        const updatedUser = { ...user };
        // Check if updating existing or adding new
        const existingIndex = updatedUser.social_links.findIndex(
          l => l.platform === response.data.platform
        );
        if (existingIndex >= 0) {
          updatedUser.social_links[existingIndex] = response.data;
        } else {
          updatedUser.social_links.push(response.data);
        }
        updateUser(updatedUser);
        toast.success('Social link saved!');
        setIsAddingSocialLink(false);
        resetSocialLink();
      },
      onError: error => {
        toast.error(error.response?.data?.detail || 'Failed to save social link');
      },
    }
  );

  const removeSocialLinkMutation = useMutation(
    platform => api.delete(`/api/v1/users/me/social-links/${platform}`),
    {
      onSuccess: (_, platform) => {
        const updatedUser = { ...user };
        updatedUser.social_links = updatedUser.social_links.filter(l => l.platform !== platform);
        updateUser(updatedUser);
        toast.success('Social link removed!');
      },
      onError: error => {
        toast.error(error.response?.data?.detail || 'Failed to remove social link');
      },
    }
  );

  const addCertMutation = useMutation(
    data => api.post('/api/v1/user-certifications/my-certifications', data),
    {
      onSuccess: () => {
        toast.success('Certification added successfully!');
        setIsAddingCertification(false);
        resetCert();
        refetchCertifications();
      },
      onError: error => {
        toast.error(error.response?.data?.detail || 'Failed to add certification');
      },
    }
  );

  const updateCertMutation = useMutation(
    ({ id, data }) => api.put(`/api/v1/user-certifications/my-certifications/${id}`, data),
    {
      onSuccess: () => {
        toast.success('Certification updated successfully!');
        setEditingCertification(null);
        resetCert();
        refetchCertifications();
      },
      onError: error => {
        toast.error(error.response?.data?.detail || 'Failed to update certification');
      },
    }
  );

  const changePasswordMutation = useMutation(
    data => api.post('/api/v1/users/me/change-password', data),
    {
      onSuccess: () => {
        toast.success('Password changed successfully!');
        setIsChangingPassword(false);
        resetPassword();
      },
      onError: error => {
        toast.error(error.response?.data?.detail || 'Failed to change password');
      },
    }
  );

  const deleteAccountMutation = useMutation(() => api.delete('/api/v1/users/me'), {
    onSuccess: () => {
      toast.success('Your account has been deleted and deactivated.');
      logout(); // Logs the user out and redirects to home
    },
    onError: error => {
      toast.error(error.response?.data?.detail || 'Failed to delete account');
    },
  });

  const handleDeleteAccount = async () => {
    const confirmed = await confirmDestructiveAction({
      title: 'Delete Account',
      message:
        'This will deactivate your profile, hide your personal logs, and log you out immediately. To restore your account in the future, you will need to contact an administrator.',
      destructiveText: 'Delete Account',
      cancelText: 'Cancel',
    });
    if (confirmed) {
      deleteAccountMutation.mutate();
    }
  };

  const handleLinkFacebook = async () => {
    setFacebookActionLoading(true);
    try {
      const token = await facebookAuth.signIn(fbAppId);
      const updatedUser = await authService.linkFacebook(token);
      updateUser(updatedUser);
      toast.success('Facebook account connected successfully!');
    } catch (error) {
      console.error('Failed to link Facebook:', error);
      toast.error(error.response?.data?.detail || 'Failed to connect Facebook account');
    } finally {
      setFacebookActionLoading(false);
    }
  };

  const handleUnlinkFacebook = async () => {
    setFacebookActionLoading(true);
    try {
      const updatedUser = await authService.unlinkFacebook();
      updateUser(updatedUser);
      toast.success('Facebook account disconnected.');
    } catch (error) {
      console.error('Failed to unlink Facebook:', error);
      toast.error(error.response?.data?.detail || 'Failed to disconnect Facebook account');
    } finally {
      setFacebookActionLoading(false);
    }
  };

  const handleLinkApple = async () => {
    setAppleActionLoading(true);
    try {
      const redirectURI = `${window.location.origin}/profile`;
      const { identityToken } = await appleAuth.signIn(authConfig?.apple?.client_id, redirectURI);
      const updatedUser = await authService.linkApple(identityToken);
      updateUser(updatedUser);
      toast.success('Apple account connected successfully!');
    } catch (error) {
      if (error?.message !== 'Canceled' && error?.error !== 'canceled') {
        console.error('Failed to link Apple:', error);
        toast.error(error.response?.data?.detail || 'Failed to connect Apple account');
      }
    } finally {
      setAppleActionLoading(false);
    }
  };

  const handleUnlinkApple = async () => {
    setAppleActionLoading(true);
    try {
      const updatedUser = await authService.unlinkApple();
      updateUser(updatedUser);
      toast.success('Apple account disconnected.');
    } catch (error) {
      console.error('Failed to unlink Apple:', error);
      toast.error(error.response?.data?.detail || 'Failed to disconnect Apple account');
    } finally {
      setAppleActionLoading(false);
    }
  };

  // Fetch certifications and organizations using react-query
  const { data: certifications = [], refetch: refetchCertifications } = useQuery(
    ['user-certifications'],
    () => api.get('/api/v1/user-certifications/my-certifications').then(res => res.data),
    {
      enabled: !!user,
    }
  );

  const { data: organizations = [] } = useQuery(
    ['diving-organizations'],
    () => api.get('/api/v1/diving-organizations/').then(res => res.data),
    {
      enabled: !!user,
    }
  );

  // Fetch user's owned diving centers (only approved owners)
  const { data: ownedDivingCenters = [] } = useQuery(
    ['user-owned-diving-centers', user?.id, user?.username],
    async () => {
      if (!user) return [];
      // Fetch all diving centers and filter by approved owner
      const centersRes = await getDivingCenters({ page_size: 1000 });
      const centers = centersRes.items || [];
      // Filter centers where the user is an approved owner
      // Check both owner_id and owner_username for matching
      return centers.filter(
        center =>
          center.ownership_status === 'approved' &&
          ((center.owner_id && parseInt(center.owner_id) === parseInt(user.id)) ||
            (center.owner_username && center.owner_username === user.username))
      );
    },
    {
      enabled: !!user,
    }
  );

  // Fetch user statistics
  const { data: userStats } = useQuery(
    ['user-stats', user?.username],
    async () => {
      if (!user?.username) return null;
      const profile = await getUserPublicProfile(user.username);
      return profile.stats;
    },
    {
      enabled: !!user?.username,
      staleTime: 5 * 60 * 1000, // 5 minutes
    }
  );

  const onProfileSubmit = data => {
    // Email is immutable except when upgrading from a synthetic social address
    // eslint-disable-next-line no-unused-vars
    const { email, ...rest } = data;
    if (isSyntheticEmail && email && email !== user.email) {
      rest.email = email;
    }

    // Check if username has changed
    if (data.username && data.username !== user.username) {
      if (
        !window.confirm(
          'Changing your username will log you out and require you to log back in. Any links to your current public profile will break. Are you sure you want to proceed?'
        )
      ) {
        return;
      }
    } else {
      // Don't send username if it hasn't changed to save processing
      delete rest.username;
    }

    updateProfileMutation.mutate(rest);
  };

  const onCertSubmit = data => {
    const normalized = {
      ...data,
      card_id: data.card_id === '' ? null : data.card_id,
      certification_date: data.certification_date === '' ? null : data.certification_date,
    };
    if (editingCertification) {
      updateCertMutation.mutate({ id: editingCertification.id, data: normalized });
    } else {
      addCertMutation.mutate(normalized);
    }
  };

  const onSocialLinkSubmit = data => {
    addSocialLinkMutation.mutate(data);
  };

  const onPasswordSubmit = data => {
    const { current_password, new_password } = data;
    changePasswordMutation.mutate({ current_password, new_password });
  };

  const handleDeleteCertification = async certificationId => {
    if (!window.confirm('Are you sure you want to delete this certification?')) {
      return;
    }
    try {
      await api.delete(`/api/v1/user-certifications/my-certifications/${certificationId}`);
      toast.success('Certification deleted successfully!');
      refetchCertifications();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to delete certification');
    }
  };

  const handleToggleCertification = async certificationId => {
    try {
      await api.patch(`/api/v1/user-certifications/my-certifications/${certificationId}/toggle`);
      toast.success('Certification status updated!');
      refetchCertifications();
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Failed to update certification status');
    }
  };

  const renderCertificationFeatures = cert => {
    if (!cert.certification_level_link) return null;

    const features = [];
    const { max_depth, gases, equipment, tanks, deco_time_limit } = cert.certification_level_link;

    if (max_depth) {
      // If it's just numbers, add 'm'. If it already has units, use as is.
      // But for label, try to keep it short (e.g. "18m (60ft)" -> "18m")
      let shortDepth = max_depth;
      const depthMatch = max_depth.match(/^(\d+)\s*m/i);
      if (depthMatch) {
        shortDepth = `${depthMatch[1]}m`;
      } else if (/^\d+$/.test(max_depth)) {
        shortDepth = `${max_depth}m`;
      }

      features.push({
        icon: <DepthIcon className='text-divemap-blue font-bold' size={14} />,
        label: shortDepth,
        title: `Max Depth: ${max_depth}`,
        color: 'bg-blue-50 text-divemap-blue border-blue-100',
      });
    }

    if (gases) {
      features.push({
        icon: <Wind className='h-3 w-3' />,
        label: formatGases(gases),
        title: `Gases: ${gases}`,
        color: 'bg-green-50 text-green-700 border-green-100',
      });
    }

    const tankInfo = tanks || equipment;
    if (tankInfo) {
      const isDoubles =
        tankInfo.toLowerCase().includes('double') || tankInfo.toLowerCase().includes('twin');
      features.push({
        icon: (
          <img
            src={isDoubles ? '/doubles.png' : '/single.png'}
            alt='tank'
            className='h-3.5 w-3.5 object-contain'
          />
        ),
        label: tankInfo,
        title: `Tanks/Equip: ${tankInfo}`,
        color: 'bg-purple-50 text-purple-700 border-purple-100',
      });
    }

    if (deco_time_limit) {
      features.push({
        icon: <Droplets className='h-3 w-3' />,
        label: `Deco: ${deco_time_limit}`,
        title: `Deco Limit: ${deco_time_limit}`,
        color: 'bg-red-50 text-red-700 border-red-100',
      });
    }

    if (features.length === 0) return null;

    return (
      <div className='flex flex-wrap gap-1.5 mt-3 sm:mt-2 w-full'>
        {features.map((f, i) => (
          <div
            key={i}
            className={`flex items-center gap-1.5 px-2.5 py-1 sm:px-2 sm:py-0.5 rounded-md sm:rounded border text-[11px] sm:text-xs font-bold ${f.color} max-w-full`}
            title={f.title}
          >
            {f.icon}
            <span className='whitespace-normal break-words leading-tight'>{f.label}</span>
          </div>
        ))}
      </div>
    );
  };

  const startEditCertification = certification => {
    setEditingCertification(certification);
    setValueCert('diving_organization_id', certification.diving_organization.id);
    setValueCert('is_active', certification.is_active);
    setValueCert('card_id', certification.card_id || '');
    setValueCert('certification_date', certification.certification_date || '');

    // We need to wait for availableLevels to be fetched before we can set certification_level_id
    // But since it is fetched via useEffect on diving_organization_id change, we can't do it here easily
    // unless we use a temporary variable or another useEffect.
    // Let's set it here, and also add a useEffect to catch it when levels load.
  };

  // Effect to sync certification level when levels are loaded during edit
  useEffect(() => {
    if (editingCertification && availableLevels.length > 0) {
      if (editingCertification.certification_level_link) {
        const found = availableLevels.find(
          l => l.id === editingCertification.certification_level_link.id
        );
        if (found) {
          setValueCert('certification_level_id', found.id);
        }
      }
    }
  }, [availableLevels, editingCertification, setValueCert]);

  const cancelCertificationEdit = () => {
    setEditingCertification(null);
    resetCert();
  };

  const startEditSocialLink = link => {
    setIsAddingSocialLink(true);
    resetSocialLink({
      platform: link.platform,
      url: link.url,
    });
  };

  const supportedPlatforms = [
    'Instagram',
    'TikTok',
    'Facebook',
    'X',
    'LinkedIn',
    'YouTube',
    'WhatsApp',
    'Telegram',
    'BlueSky',
    'Mastodon',
    'Discord',
    'Threads',
    'Signal',
  ];

  // --- Push Notification Logic ---
  const [pushStatus, setPushStatus] = useState('loading'); // 'loading', 'supported', 'unsupported', 'denied', 'granted'

  useEffect(() => {
    if (
      !('serviceWorker' in navigator) ||
      !('PushManager' in window) ||
      !('Notification' in window)
    ) {
      setPushStatus('unsupported');
      return;
    }

    if (Notification.permission === 'denied') {
      setPushStatus('denied');
      return;
    }

    if (Notification.permission === 'granted') {
      setPushStatus('granted');
      return;
    }

    setPushStatus('supported');
  }, []);

  const urlBase64ToUint8Array = base64String => {
    const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
      outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
  };

  const handleEnablePush = async () => {
    try {
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') {
        setPushStatus('denied');
        toast.error('Permission for notifications was denied');
        return;
      }

      const registration = await navigator.serviceWorker.ready;
      const vapidPublicKey = import.meta.env.VITE_VAPID_PUBLIC_KEY;

      if (!vapidPublicKey) {
        console.error('VITE_VAPID_PUBLIC_KEY is not set');
        toast.error('Push notification configuration is missing');
        return;
      }

      const subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(vapidPublicKey),
      });

      // Send to backend
      const { endpoint, keys } = subscription.toJSON();
      await api.post('/api/v1/notifications/push/subscribe', {
        endpoint,
        p256dh: keys.p256dh,
        auth: keys.auth,
      });

      setPushStatus('granted');
      toast.success('Push notifications enabled for this device!');
    } catch (error) {
      console.error('Failed to subscribe to push notifications', error);
      toast.error('Failed to enable push notifications');
    }
  };

  if (!user) {
    return (
      <div className='text-center py-12'>
        <p className='text-gray-600'>Please log in to view your profile.</p>
      </div>
    );
  }

  return (
    <>
      <SEO
        title='My Profile Settings | Divemap'
        description='Manage your Divemap account settings, certifications, and personal information.'
      />
      <div className='w-full lg:max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 pt-3 sm:pt-6 lg:pt-8 pb-24 sm:pb-8 overflow-x-hidden'>
        <div className='mb-6 sm:mb-8'>
          <PageTitle className='mb-2'>Profile</PageTitle>
          <p className='text-sm sm:text-base text-gray-600 dark:text-slate-400'>
            Manage your account settings and diving information
          </p>
        </div>

        {/* Compact Profile Identity Header */}
        <ProfileCompactHeader user={user} onOpenAvatarModal={() => setIsAvatarModalOpen(true)} />

        {/* 5 Account Hub Navigation Tabs */}
        <div
          className='grid grid-cols-5 gap-1 p-1 bg-gray-100 dark:bg-slate-800 rounded-xl mb-6 border border-gray-200/80 dark:border-slate-700'
          role='tablist'
        >
          <button
            type='button'
            role='tab'
            aria-selected={activeTab === 'stats'}
            onClick={() => handleTabChange('stats')}
            className={`flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-2 py-1.5 sm:py-2.5 px-0.5 sm:px-3 rounded-lg text-[9px] sm:text-xs font-bold transition-all ${
              activeTab === 'stats'
                ? 'bg-white dark:bg-slate-700 text-blue-600 dark:text-sky-400 shadow-sm'
                : 'text-gray-600 dark:text-slate-400 hover:text-gray-900 dark:hover:text-slate-200'
            }`}
          >
            <Activity size={14} className='shrink-0' />
            <span className='sm:hidden'>STATS</span>
            <span className='hidden sm:inline'>Overview &amp; Stats</span>
          </button>
          <button
            type='button'
            role='tab'
            aria-selected={activeTab === 'account'}
            onClick={() => handleTabChange('account')}
            className={`flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-2 py-1.5 sm:py-2.5 px-0.5 sm:px-3 rounded-lg text-[9px] sm:text-xs font-bold transition-all ${
              activeTab === 'account'
                ? 'bg-white dark:bg-slate-700 text-blue-600 dark:text-sky-400 shadow-sm'
                : 'text-gray-600 dark:text-slate-400 hover:text-gray-900 dark:hover:text-slate-200'
            }`}
          >
            <User size={14} className='shrink-0' />
            <span className='sm:hidden'>ACCOUNT</span>
            <span className='hidden sm:inline'>Account &amp; Security</span>
          </button>
          <button
            type='button'
            role='tab'
            aria-selected={activeTab === 'credentials'}
            onClick={() => handleTabChange('credentials')}
            className={`flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-2 py-1.5 sm:py-2.5 px-0.5 sm:px-3 rounded-lg text-[9px] sm:text-xs font-bold transition-all ${
              activeTab === 'credentials'
                ? 'bg-white dark:bg-slate-700 text-blue-600 dark:text-sky-400 shadow-sm'
                : 'text-gray-600 dark:text-slate-400 hover:text-gray-900 dark:hover:text-slate-200'
            }`}
          >
            <Award size={14} className='shrink-0' />
            <span className='sm:hidden'>CERTS</span>
            <span className='hidden sm:inline'>Certifications &amp; Lists</span>
          </button>
          <button
            type='button'
            role='tab'
            aria-selected={activeTab === 'operations'}
            onClick={() => handleTabChange('operations')}
            className={`flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-2 py-1.5 sm:py-2.5 px-0.5 sm:px-3 rounded-lg text-[9px] sm:text-xs font-bold transition-all ${
              activeTab === 'operations'
                ? 'bg-white dark:bg-slate-700 text-blue-600 dark:text-sky-400 shadow-sm'
                : 'text-gray-600 dark:text-slate-400 hover:text-gray-900 dark:hover:text-slate-200'
            }`}
          >
            <Gauge size={14} className='shrink-0' />
            <span className='sm:hidden'>GEAR</span>
            <span className='hidden sm:inline'>Gear, Bookings &amp; Medical</span>
          </button>
          <button
            type='button'
            role='tab'
            aria-selected={activeTab === 'preferences'}
            onClick={() => handleTabChange('preferences')}
            className={`flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-2 py-1.5 sm:py-2.5 px-0.5 sm:px-3 rounded-lg text-[9px] sm:text-xs font-bold transition-all ${
              activeTab === 'preferences'
                ? 'bg-white dark:bg-slate-700 text-blue-600 dark:text-sky-400 shadow-sm'
                : 'text-gray-600 dark:text-slate-400 hover:text-gray-900 dark:hover:text-slate-200'
            }`}
          >
            <Settings size={14} className='shrink-0' />
            <span className='sm:hidden'>PREFS</span>
            <span className='hidden sm:inline'>Preferences &amp; API</span>
          </button>
        </div>

        <div className='w-full space-y-6'>
          {/* TAB 1: OVERVIEW & STATS */}
          {activeTab === 'stats' && (
            <ProfileStatsDashboard
              user={user}
              userStats={userStats}
              certifications={certifications}
            />
          )}

          {/* TAB 2: ACCOUNT & SECURITY */}
          {activeTab === 'account' && (
            <>
              <div className='bg-white dark:bg-slate-800 p-3.5 sm:p-5 rounded-lg shadow-sm border border-gray-100 dark:border-slate-700'>
                <div className='flex items-center justify-between mb-3 sm:mb-4'>
                  <h2 className='text-base sm:text-lg font-semibold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                    Account Information
                  </h2>
                  <Button
                    onClick={() => {
                      if (isEditing) {
                        resetProfile();
                      }
                      setIsEditing(!isEditing);
                    }}
                    variant={isEditing ? 'secondary' : 'primary'}
                    size='sm'
                  >
                    {isEditing ? 'Cancel' : 'Edit Profile'}
                  </Button>
                </div>

                {isEditing ? (
                  <FormProvider {...profileMethods}>
                    <form onSubmit={handleSubmitProfile(onProfileSubmit)} className='space-y-4'>
                      <div className='grid grid-cols-1 sm:grid-cols-2 gap-4'>
                        <FormField name='username' label='Username'>
                          {({ register, name }) => (
                            <input
                              id='username'
                              type='text'
                              {...register(name)}
                              className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                profileErrors.username
                                  ? 'border-red-500'
                                  : 'border-gray-300 dark:border-slate-600'
                              }`}
                            />
                          )}
                        </FormField>

                        <FormField name='email' label='Email'>
                          {({ register, name }) => (
                            <>
                              <input
                                id='email'
                                type='email'
                                {...register(name)}
                                disabled={!isSyntheticEmail}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 ${
                                  isSyntheticEmail
                                    ? 'bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100'
                                    : 'bg-gray-100 dark:bg-slate-800 text-gray-500 dark:text-slate-400 cursor-not-allowed border-gray-200 dark:border-slate-700'
                                } ${profileErrors.email ? 'border-red-500' : 'border-gray-300 dark:border-slate-600'}`}
                              />
                              <p className='mt-1 text-[10px] text-gray-500 dark:text-slate-400'>
                                {isSyntheticEmail
                                  ? 'Add a real email address to enable notifications and account recovery.'
                                  : 'Email cannot be changed'}
                              </p>
                            </>
                          )}
                        </FormField>
                      </div>

                      <div className='grid grid-cols-1 sm:grid-cols-2 gap-4'>
                        <FormField name='name' label='Full Name'>
                          {({ register, name }) => (
                            <input
                              id='name'
                              type='text'
                              {...register(name)}
                              placeholder='Enter your full name'
                              className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 transition-shadow focus:ring-1'
                            />
                          )}
                        </FormField>

                        <FormField name='number_of_dives' label='Number of Dives'>
                          {({ register, name }) => (
                            <input
                              type='number'
                              {...register(name)}
                              min='0'
                              className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                profileErrors.number_of_dives
                                  ? 'border-red-500'
                                  : 'border-gray-300 dark:border-slate-600'
                              }`}
                            />
                          )}
                        </FormField>
                      </div>

                      <FormField name='buddy_visibility' label='Buddy Visibility'>
                        {({ register, name }) => (
                          <>
                            <select
                              {...register(name)}
                              className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500'
                            >
                              <option value='public'>
                                Public - Others can add me as a dive buddy
                              </option>
                              <option value='private'>Private - Hide me from buddy search</option>
                            </select>
                            <p className='mt-1 text-xs text-gray-500 dark:text-slate-400'>
                              Control whether other users can find and add you as a dive buddy
                            </p>
                          </>
                        )}
                      </FormField>

                      <div className='flex justify-end gap-3 pt-2'>
                        <button
                          type='button'
                          onClick={() => {
                            resetProfile();
                            setIsEditing(false);
                          }}
                          className='px-4 py-2 text-gray-600 dark:text-slate-300 hover:text-gray-900 dark:hover:text-white font-medium transition-colors'
                        >
                          Cancel
                        </button>
                        <button
                          type='submit'
                          disabled={updateProfileMutation.isLoading}
                          className='px-6 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 font-semibold shadow-sm transition-all duration-200'
                        >
                          {updateProfileMutation.isLoading ? 'Saving...' : 'Save Changes'}
                        </button>
                      </div>
                    </form>
                  </FormProvider>
                ) : (
                  <div className='grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 sm:gap-3'>
                    <div className='flex items-center gap-2.5 p-2.5 rounded-lg bg-gray-50/70 dark:bg-slate-700/40 border border-gray-100 dark:border-slate-700/60'>
                      <div className='bg-white dark:bg-slate-700 p-1.5 rounded-md shadow-2xs shrink-0 text-blue-600 dark:text-blue-400'>
                        <User className='h-3.5 w-3.5' />
                      </div>
                      <div className='min-w-0 flex-1'>
                        <span className='text-[10px] font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider block leading-tight'>
                          Username
                        </span>
                        <p className='text-gray-900 dark:text-slate-100 font-semibold text-xs sm:text-sm truncate'>
                          {user.username}
                        </p>
                      </div>
                    </div>

                    <div className='flex items-center gap-2.5 p-2.5 rounded-lg bg-gray-50/70 dark:bg-slate-700/40 border border-gray-100 dark:border-slate-700/60'>
                      <div className='bg-white dark:bg-slate-700 p-1.5 rounded-md shadow-2xs shrink-0 text-blue-600 dark:text-blue-400'>
                        <User className='h-3.5 w-3.5' />
                      </div>
                      <div className='min-w-0 flex-1'>
                        <span className='text-[10px] font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider block leading-tight'>
                          Full Name
                        </span>
                        <p className='text-gray-900 dark:text-slate-100 font-semibold text-xs sm:text-sm truncate'>
                          {user.name || 'Not set'}
                        </p>
                      </div>
                    </div>

                    <div className='flex items-center gap-2.5 p-2.5 rounded-lg bg-gray-50/70 dark:bg-slate-700/40 border border-gray-100 dark:border-slate-700/60'>
                      <div className='bg-white dark:bg-slate-700 p-1.5 rounded-md shadow-2xs shrink-0 text-blue-600 dark:text-blue-400'>
                        <Mail className='h-3.5 w-3.5' />
                      </div>
                      <div className='min-w-0 flex-1'>
                        <span className='text-[10px] font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider block leading-tight'>
                          Email
                        </span>
                        <p className='text-gray-900 dark:text-slate-100 font-semibold text-xs sm:text-sm truncate'>
                          <MaskedEmail email={user.email} />
                        </p>
                      </div>
                    </div>

                    <div className='flex items-center gap-2.5 p-2.5 rounded-lg bg-gray-50/70 dark:bg-slate-700/40 border border-gray-100 dark:border-slate-700/60'>
                      <div className='bg-white dark:bg-slate-700 p-1.5 rounded-md shadow-2xs shrink-0 text-blue-600 dark:text-blue-400'>
                        <Shield className='h-3.5 w-3.5' />
                      </div>
                      <div className='min-w-0 flex-1'>
                        <span className='text-[10px] font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider block leading-tight'>
                          Role
                        </span>
                        <p className='text-gray-900 dark:text-slate-100 font-semibold text-xs sm:text-sm truncate'>
                          {user.is_admin
                            ? 'Administrator'
                            : user.is_moderator
                              ? 'Moderator'
                              : 'User'}
                        </p>
                      </div>
                    </div>

                    <div className='flex items-center gap-2.5 p-2.5 rounded-lg bg-gray-50/70 dark:bg-slate-700/40 border border-gray-100 dark:border-slate-700/60'>
                      <div className='bg-white dark:bg-slate-700 p-1.5 rounded-md shadow-2xs shrink-0 text-blue-600 dark:text-blue-400'>
                        <Calendar className='h-3.5 w-3.5' />
                      </div>
                      <div className='min-w-0 flex-1'>
                        <span className='text-[10px] font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider block leading-tight'>
                          Member Since
                        </span>
                        <p className='text-gray-900 dark:text-slate-100 font-semibold text-xs sm:text-sm truncate'>
                          {formatDate(user.created_at)}
                        </p>
                      </div>
                    </div>

                    <div className='flex items-center gap-2.5 p-2.5 rounded-lg bg-gray-50/70 dark:bg-slate-700/40 border border-gray-100 dark:border-slate-700/60'>
                      <div className='bg-white dark:bg-slate-700 p-1.5 rounded-md shadow-2xs shrink-0 text-blue-600 dark:text-blue-400'>
                        <Eye className='h-3.5 w-3.5' />
                      </div>
                      <div className='min-w-0 flex-1'>
                        <span className='text-[10px] font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider block leading-tight'>
                          Buddy Visibility
                        </span>
                        <p className='text-gray-900 dark:text-slate-100 text-xs sm:text-sm font-semibold truncate'>
                          {(user.buddy_visibility || 'public') === 'public' ? (
                            <span className='text-green-600 dark:text-emerald-400 font-bold'>
                              Public
                            </span>
                          ) : (
                            <span className='text-gray-600 dark:text-slate-400 font-bold'>
                              Private
                            </span>
                          )}
                        </p>
                      </div>
                    </div>

                    {ownedDivingCenters && ownedDivingCenters.length > 0 && (
                      <div className='col-span-full flex items-center gap-2.5 p-2.5 rounded-lg bg-gray-50/70 dark:bg-slate-700/40 border border-gray-100 dark:border-slate-700/60'>
                        <div className='bg-white dark:bg-slate-700 p-1.5 rounded-md shadow-2xs shrink-0 text-blue-600 dark:text-blue-400'>
                          <Building2 className='h-3.5 w-3.5' />
                        </div>
                        <div className='flex-1 min-w-0'>
                          <span className='text-[10px] font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider block leading-tight'>
                            Owned Centers
                          </span>
                          <div className='flex flex-wrap gap-1.5 mt-0.5'>
                            {ownedDivingCenters.map(center => (
                              <Link
                                key={center.id}
                                to={`/diving-centers/${center.id}/${slugify(center.name)}`}
                                className='inline-block px-2 py-0.5 bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 hover:bg-blue-100 dark:hover:bg-blue-900/60 rounded text-xs font-medium transition-colors border border-blue-100 dark:border-blue-800'
                              >
                                {center.name}
                              </Link>
                            ))}
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Social Media Links Section */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700 mt-6'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6'>
                  <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                    Social Media Links
                  </h2>
                  <button
                    onClick={() => {
                      if (isAddingSocialLink) {
                        resetSocialLink();
                      }
                      setIsAddingSocialLink(!isAddingSocialLink);
                    }}
                    className='flex items-center justify-center px-4 py-2.5 bg-blue-600 text-white rounded-md hover:bg-blue-700 font-semibold shadow-sm transition-all w-full sm:w-auto'
                  >
                    <Plus className='h-4 w-4 mr-2' />
                    Add Link
                  </button>
                </div>

                {isAddingSocialLink && (
                  <FormProvider {...socialLinkMethods}>
                    <form
                      onSubmit={handleSubmitSocialLink(onSocialLinkSubmit)}
                      className='mb-6 p-4 border border-gray-200 dark:border-slate-700 bg-gray-50/50 dark:bg-slate-900/40 rounded-lg'
                    >
                      <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
                        <div>
                          <FormField name='platform' label='Platform'>
                            {({ register, name }) => (
                              <select
                                {...register(name)}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  socialLinkErrors.platform
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              >
                                <option value=''>Select Platform</option>
                                {supportedPlatforms.map(p => (
                                  <option key={p} value={p.toLowerCase()}>
                                    {p}
                                  </option>
                                ))}
                              </select>
                            )}
                          </FormField>
                        </div>

                        <div>
                          <FormField name='url' label='Profile URL'>
                            {({ register, name }) => (
                              <input
                                type='url'
                                {...register(name)}
                                placeholder='https://...'
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  socialLinkErrors.url
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              />
                            )}
                          </FormField>
                        </div>
                      </div>

                      <div className='flex justify-end space-x-3 mt-4'>
                        <button
                          type='button'
                          onClick={() => {
                            setIsAddingSocialLink(false);
                            resetSocialLink();
                          }}
                          className='px-4 py-2 text-gray-600 dark:text-slate-300 hover:text-gray-900 dark:hover:text-white transition-colors'
                        >
                          Cancel
                        </button>
                        <button
                          type='submit'
                          disabled={addSocialLinkMutation.isLoading}
                          className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50'
                        >
                          {addSocialLinkMutation.isLoading ? 'Saving...' : 'Save Link'}
                        </button>
                      </div>
                    </form>
                  </FormProvider>
                )}

                {!user.social_links || user.social_links.length === 0 ? (
                  <div className='text-center py-8'>
                    <LinkIcon className='h-12 w-12 text-gray-400 mx-auto mb-4' />
                    <p className='text-gray-500'>No social media links added yet.</p>
                    <p className='text-[10px] text-gray-400'>
                      Connect your social profiles to your dive profile.
                    </p>
                  </div>
                ) : (
                  <div className='flex flex-wrap gap-3'>
                    {user.social_links.map(link => (
                      <div
                        key={link.platform}
                        className='group relative flex items-center bg-gray-50 dark:bg-slate-700/60 hover:bg-white dark:hover:bg-slate-700 border border-gray-200 dark:border-slate-600 rounded-full pl-1.5 pr-2 py-1.5 transition-all shadow-sm hover:shadow-md'
                      >
                        <a
                          href={link.url}
                          target='_blank'
                          rel='noopener noreferrer'
                          className='flex items-center space-x-2'
                          title={link.url}
                        >
                          <div className='bg-white dark:bg-slate-800 p-1.5 rounded-full shadow-sm border border-gray-100 dark:border-slate-600 group-hover:scale-110 transition-transform'>
                            {getSocialMediaIcon(link.platform, {
                              className: 'w-4 h-4',
                            })}
                          </div>
                          <span className='font-bold text-xs text-gray-700 dark:text-slate-200 capitalize pr-1'>
                            {link.platform}
                          </span>
                        </a>
                        <div className='flex items-center border-l border-gray-200 dark:border-slate-600 ml-2 pl-2 space-x-1'>
                          <button
                            onClick={() => startEditSocialLink(link)}
                            className='p-1 text-gray-400 hover:text-blue-600 transition-colors'
                            title='Edit link'
                          >
                            <Edit className='h-3.5 w-3.5' />
                          </button>
                          <button
                            onClick={() => {
                              if (
                                window.confirm(
                                  `Are you sure you want to remove your ${link.platform} link?`
                                )
                              ) {
                                removeSocialLinkMutation.mutate(link.platform);
                              }
                            }}
                            className='p-1 text-gray-400 hover:text-red-600 transition-colors'
                            title='Remove link'
                          >
                            <Trash2 className='h-3.5 w-3.5' />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Security & Password Section */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700 mt-6'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
                  <div className='flex items-start gap-3'>
                    <div className='p-2.5 bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 rounded-xl mt-0.5 shrink-0'>
                      <Lock className='h-6 w-6' />
                    </div>
                    <div>
                      <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                        Security &amp; Password
                      </h2>
                      <p className='text-sm text-gray-500 dark:text-slate-400 mt-1 max-w-xl'>
                        Update your password to keep your dive logs, account credentials, and
                        certifications secure.
                      </p>
                    </div>
                  </div>

                  <Button
                    variant='primary'
                    size='sm'
                    onClick={() => setIsChangingPassword(true)}
                    className='flex items-center shrink-0'
                  >
                    <Lock className='h-4 w-4 mr-2' />
                    Change Password
                  </Button>
                </div>
              </div>

              {/* Connected Accounts Card */}
              {(user?.facebook_id || isFacebookEnabled || user?.apple_id || isAppleEnabled) && (
                <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700 mt-6'>
                  <div className='flex items-center gap-3 mb-4'>
                    <div className='p-2 rounded-lg bg-blue-50 dark:bg-blue-900/40 text-blue-600 dark:text-blue-400'>
                      <Users className='h-5 w-5' />
                    </div>
                    <div>
                      <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                        Connected Accounts
                      </h2>
                      <p className='text-sm text-gray-500 dark:text-slate-400 mt-0.5'>
                        Manage external identity providers linked to your Divemap profile.
                      </p>
                    </div>
                  </div>

                  <div className='space-y-3 pt-1'>
                    {/* Facebook Account */}
                    {!user?.google_id && (user?.facebook_id || isFacebookEnabled) && (
                      <div>
                        {user?.facebook_id ? (
                          <div className='flex items-center justify-between w-full p-3 text-sm border rounded-lg border-gray-200 dark:border-slate-700 bg-gray-50 dark:bg-slate-750'>
                            <div className='flex items-center min-w-0 mr-2'>
                              <svg
                                className='w-4 h-4 mr-2.5 fill-[#1877F2] shrink-0'
                                viewBox='0 0 24 24'
                              >
                                <path d='M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z' />
                              </svg>
                              <span className='truncate font-semibold text-gray-800 dark:text-slate-200'>
                                Facebook Connected
                              </span>
                            </div>
                            <button
                              type='button'
                              onClick={handleUnlinkFacebook}
                              disabled={facebookActionLoading}
                              className='text-xs font-bold text-red-600 hover:text-red-700 disabled:opacity-50 shrink-0'
                            >
                              Disconnect
                            </button>
                          </div>
                        ) : (
                          <button
                            type='button'
                            onClick={handleLinkFacebook}
                            disabled={facebookActionLoading}
                            className='flex items-center justify-center sm:justify-start w-full sm:w-auto px-4 py-2.5 text-sm font-semibold border rounded-lg border-gray-200 dark:border-slate-700 hover:bg-blue-50/50 dark:hover:bg-blue-900/20 text-gray-700 dark:text-slate-300 transition-colors disabled:opacity-50'
                          >
                            <svg
                              className='w-4 h-4 mr-2.5 fill-[#1877F2] shrink-0'
                              viewBox='0 0 24 24'
                            >
                              <path d='M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z' />
                            </svg>
                            <span>
                              {facebookActionLoading ? 'Connecting...' : 'Connect Facebook Account'}
                            </span>
                          </button>
                        )}
                      </div>
                    )}

                    {/* Apple Account */}
                    {(user?.apple_id || isAppleEnabled) && (
                      <div>
                        {user?.apple_id ? (
                          <div className='flex items-center justify-between w-full p-3 text-sm border rounded-lg border-gray-200 dark:border-slate-700 bg-gray-50 dark:bg-slate-750'>
                            <div className='flex items-center min-w-0 mr-2'>
                              <svg
                                className='w-4 h-4 mr-2.5 fill-black dark:fill-white shrink-0'
                                viewBox='0 0 170 170'
                              >
                                <path d='M150.37 130.25c-2.45 5.66-5.35 10.87-8.71 15.66-4.58 6.53-8.33 11.05-11.22 13.56-4.48 4.12-9.28 6.23-14.42 6.35-3.69 0-8.14-1.05-13.32-3.18-5.19-2.12-9.97-3.17-14.34-3.17-4.58 0-9.49 1.05-14.75 3.17-5.26 2.13-9.5 3.24-12.74 3.35-4.35.13-9.16-1.9-14.42-6.08-3.7-3.05-7.62-7.85-11.77-14.42-6-9.5-10.75-20.37-14.26-32.61-3.51-12.24-5.27-23.77-5.27-34.6 0-14.36 3.6-26.33 10.8-35.91 7.2-9.58 16.32-14.45 27.36-14.61 5.35 0 11.23 1.45 17.65 4.35 6.42 2.9 10.42 4.41 12.01 4.54 1.45 0 5.65-1.57 12.61-4.71 6.96-3.14 12.87-4.58 17.73-4.33 13.36.63 24.16 5.56 32.4 14.79-11.66 7.08-17.37 16.85-17.13 29.31.25 9.75 4.16 17.89 11.73 24.42 7.57 6.53 16.38 10.23 26.43 11.1-2.45 7.42-5.35 14.77-8.71 22.04zM119.22 31.84c0-7.39 2.66-14.34 7.98-20.85 5.32-6.51 11.83-10.49 19.53-11.95 1.09 7.74-1.42 14.93-7.53 21.57-6.11 6.64-12.75 10.38-19.98 11.23z' />
                              </svg>
                              <span className='truncate font-semibold text-gray-800 dark:text-slate-200'>
                                Apple Connected
                              </span>
                            </div>
                            <button
                              type='button'
                              onClick={handleUnlinkApple}
                              disabled={appleActionLoading}
                              className='text-xs font-bold text-red-600 hover:text-red-700 disabled:opacity-50 shrink-0'
                            >
                              Disconnect
                            </button>
                          </div>
                        ) : (
                          <button
                            type='button'
                            onClick={handleLinkApple}
                            disabled={appleActionLoading}
                            className='flex items-center justify-center sm:justify-start w-full sm:w-auto px-4 py-2.5 text-sm font-semibold border rounded-lg border-gray-200 dark:border-slate-700 hover:bg-gray-100/50 dark:hover:bg-slate-700/50 text-gray-700 dark:text-slate-300 transition-colors disabled:opacity-50'
                          >
                            <svg
                              className='w-4 h-4 mr-2.5 fill-black dark:fill-white shrink-0'
                              viewBox='0 0 170 170'
                            >
                              <path d='M150.37 130.25c-2.45 5.66-5.35 10.87-8.71 15.66-4.58 6.53-8.33 11.05-11.22 13.56-4.48 4.12-9.28 6.23-14.42 6.35-3.69 0-8.14-1.05-13.32-3.18-5.19-2.12-9.97-3.17-14.34-3.17-4.58 0-9.49 1.05-14.75 3.17-5.26 2.13-9.5 3.24-12.74 3.35-4.35.13-9.16-1.9-14.42-6.08-3.7-3.05-7.62-7.85-11.77-14.42-6-9.5-10.75-20.37-14.26-32.61-3.51-12.24-5.27-23.77-5.27-34.6 0-14.36 3.6-26.33 10.8-35.91 7.2-9.58 16.32-14.45 27.36-14.61 5.35 0 11.23 1.45 17.65 4.35 6.42 2.9 10.42 4.41 12.01 4.54 1.45 0 5.65-1.57 12.61-4.71 6.96-3.14 12.87-4.58 17.73-4.33 13.36.63 24.16 5.56 32.4 14.79-11.66 7.08-17.37 16.85-17.13 29.31.25 9.75 4.16 17.89 11.73 24.42 7.57 6.53 16.38 10.23 26.43 11.1-2.45 7.42-5.35 14.77-8.71 22.04zM119.22 31.84c0-7.39 2.66-14.34 7.98-20.85 5.32-6.51 11.83-10.49 19.53-11.95 1.09 7.74-1.42 14.93-7.53 21.57-6.11 6.64-12.75 10.38-19.98 11.23z' />
                            </svg>
                            <span>
                              {appleActionLoading ? 'Connecting...' : 'Connect Apple Account'}
                            </span>
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Danger Zone Card */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-red-200 dark:border-red-900/60 mt-6'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
                  <div>
                    <h2 className='text-lg sm:text-xl font-bold text-red-600 dark:text-red-400 uppercase tracking-tight flex items-center gap-2'>
                      <Trash2 className='h-5 w-5 text-red-600 dark:text-red-400' />
                      Danger Zone
                    </h2>
                    <p className='text-sm text-gray-600 dark:text-slate-400 mt-1 max-w-xl'>
                      Delete your account. This deactivates your profile and hides your personal
                      logs. An administrator can restore the account if needed.
                    </p>
                  </div>
                  <button
                    type='button'
                    onClick={handleDeleteAccount}
                    disabled={deleteAccountMutation.isLoading}
                    className='inline-flex items-center justify-center px-4 py-2.5 bg-red-600 hover:bg-red-700 text-white rounded-md transition-colors disabled:opacity-50 text-sm font-bold uppercase tracking-tight shrink-0 shadow-sm'
                  >
                    <Trash2 size={16} className='mr-2' />
                    {deleteAccountMutation.isLoading ? 'Deleting...' : 'Delete Account'}
                  </button>
                </div>
              </div>
            </>
          )}

          {/* TAB 3: CERTIFICATIONS & LISTS */}
          {activeTab === 'credentials' && (
            <>
              {/* My Curated Lists Section */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6'>
                  <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight flex items-center gap-2'>
                    <Bookmark className='h-5 w-5 text-blue-600' />
                    My Curated Lists
                  </h2>
                  <button
                    onClick={() => setIsAddingList(!isAddingList)}
                    className='flex items-center justify-center px-4 py-2.5 bg-blue-600 text-white rounded-md hover:bg-blue-700 font-semibold shadow-sm transition-all w-full sm:w-auto text-sm'
                  >
                    <Plus className='h-4 w-4 mr-2' />
                    Create List
                  </button>
                </div>

                {isAddingList && (
                  <form
                    onSubmit={handleCreateList}
                    className='mb-6 p-4 border border-gray-200 dark:border-slate-700 rounded-lg space-y-4 bg-gray-50/50 dark:bg-slate-900/40'
                  >
                    <div>
                      <label className='block text-xs font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider mb-1'>
                        List Title
                      </label>
                      <input
                        type='text'
                        placeholder='e.g., Summer 2026 Trip, Shipwrecks I Love...'
                        value={newListTitle}
                        onChange={e => setNewListTitle(e.target.value)}
                        className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-sm'
                        maxLength={100}
                        required
                        disabled={creatingList}
                      />
                    </div>
                    <div>
                      <label className='block text-xs font-bold text-gray-500 dark:text-slate-400 uppercase tracking-wider mb-1'>
                        Description (Optional)
                      </label>
                      <textarea
                        placeholder='What is this collection about?'
                        value={newListDescription}
                        onChange={e => setNewListDescription(e.target.value)}
                        className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 text-sm'
                        disabled={creatingList}
                      />
                    </div>
                    <div className='flex flex-wrap gap-4 sm:gap-8'>
                      <label className='flex items-center gap-2 text-sm text-gray-700 dark:text-gray-300 cursor-pointer'>
                        <input
                          type='checkbox'
                          checked={newListIsPublic}
                          onChange={e => {
                            const checked = e.target.checked;
                            setNewListIsPublic(checked);
                            if (!checked) {
                              setNewListShowOnProfile(false);
                            }
                          }}
                          className='rounded border-gray-300 dark:border-slate-600 text-blue-600 focus:ring-blue-500'
                          disabled={creatingList}
                        />
                        <span>Publicly viewable</span>
                      </label>
                      <label
                        className={`flex items-center gap-2 text-sm font-semibold ${
                          !newListIsPublic
                            ? 'text-gray-400 dark:text-gray-600 cursor-not-allowed'
                            : 'text-gray-700 dark:text-gray-300 cursor-pointer'
                        }`}
                      >
                        <input
                          type='checkbox'
                          checked={newListIsPublic && newListShowOnProfile}
                          onChange={e => setNewListShowOnProfile(e.target.checked)}
                          className='rounded border-gray-300 dark:border-slate-600 text-blue-600 focus:ring-blue-500'
                          disabled={creatingList || !newListIsPublic}
                        />
                        <span>Show on Public Profile</span>
                      </label>
                    </div>
                    <div className='flex justify-end gap-2 pt-2 border-t border-gray-100 dark:border-slate-700'>
                      <button
                        type='button'
                        onClick={() => setIsAddingList(false)}
                        className='px-4 py-2 border border-gray-300 dark:border-slate-600 rounded-md text-gray-700 dark:text-slate-300 hover:bg-gray-50 dark:hover:bg-slate-700 font-semibold text-sm transition-colors'
                        disabled={creatingList}
                      >
                        Cancel
                      </button>
                      <button
                        type='submit'
                        className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 font-semibold text-sm flex items-center gap-1 shadow-sm'
                        disabled={creatingList || !newListTitle.trim()}
                      >
                        {creatingList ? (
                          <Loader2 className='animate-spin h-4 w-4' />
                        ) : (
                          'Create List'
                        )}
                      </button>
                    </div>
                  </form>
                )}

                {loadingLists ? (
                  <div className='flex justify-center py-8'>
                    <Loader2 className='animate-spin text-blue-600 h-8 w-8' />
                  </div>
                ) : lists.length === 0 ? (
                  <div className='text-center py-8 border border-dashed border-gray-200 rounded-lg'>
                    <p className='text-gray-500 text-sm italic mb-2'>
                      You haven't created any collections yet.
                    </p>
                    <p className='text-gray-400 text-xs'>
                      Your standard system favorites and wishlist folders are automatically
                      initialized when you bookmark your first dive site!
                    </p>
                  </div>
                ) : (
                  <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
                    {lists.map(lst => (
                      <Link
                        key={lst.id}
                        to={`/users/${user?.username}/lists/${lst.id}/${lst.slug}`}
                        className='block p-4 border border-gray-200 dark:border-slate-700 rounded-lg hover:border-blue-300 dark:hover:border-blue-500 hover:shadow-sm transition-all group bg-gray-50/10 dark:bg-slate-700/30'
                      >
                        <div className='flex justify-between items-start gap-2 mb-1'>
                          <span className='font-bold text-gray-900 dark:text-slate-100 group-hover:text-blue-600 dark:group-hover:text-blue-400 transition-colors text-sm sm:text-base'>
                            {lst.title}
                          </span>
                          <div className='flex gap-1 flex-shrink-0'>
                            {lst.system_type && (
                              <span className='inline-flex items-center px-1.5 py-0.5 rounded text-[8px] font-bold bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-100 dark:border-blue-800 uppercase tracking-tighter'>
                                SYSTEM
                              </span>
                            )}
                            {!lst.is_public && (
                              <span className='inline-flex items-center px-1.5 py-0.5 rounded text-[8px] font-bold bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 border border-amber-100 dark:border-amber-800 uppercase tracking-tighter gap-0.5'>
                                <Lock size={8} /> PRIVATE
                              </span>
                            )}
                            {lst.is_collaborator && (
                              <span className='inline-flex items-center px-1.5 py-0.5 rounded text-[8px] font-bold bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-100 dark:border-blue-800 uppercase tracking-tighter gap-0.5'>
                                <Users size={8} /> SHARED
                              </span>
                            )}
                          </div>
                        </div>
                        {lst.description && (
                          <p className='text-xs text-gray-500 dark:text-slate-400 line-clamp-2 mb-3'>
                            {lst.description}
                          </p>
                        )}
                        <div className='flex items-center justify-between mt-2.5 pt-2 border-t border-gray-100 dark:border-slate-700'>
                          <div className='flex items-center gap-4 text-[11px] text-gray-400 dark:text-slate-400 font-medium'>
                            <span className='flex items-center gap-0.5'>
                              <FolderHeart className='h-3.5 w-3.5 text-blue-500' />
                              {lst.items?.length || 0} sites
                            </span>
                            <span className='flex items-center gap-0.5'>
                              <Eye className='h-3.5 w-3.5 text-gray-400' />
                              {lst.view_count || 0} views
                            </span>
                          </div>
                          {lst.is_collaborator && (
                            <label
                              className='flex items-center gap-1.5 text-[10px] font-bold text-gray-500 dark:text-gray-400 uppercase tracking-wider bg-white dark:bg-slate-800 border border-gray-200 dark:border-slate-700 rounded px-2 py-0.5 cursor-pointer hover:bg-gray-50 dark:hover:bg-slate-700'
                              onClick={e => {
                                e.stopPropagation();
                              }}
                            >
                              <input
                                type='checkbox'
                                checked={lst.show_on_profile}
                                onChange={async e => {
                                  e.stopPropagation();
                                  try {
                                    await updateCollaboratorPreference(lst.id, e.target.checked);
                                    toast.success('Profile preference updated!');
                                    fetchLists();
                                  } catch (err) {
                                    toast.error('Failed to update preference');
                                  }
                                }}
                                className='rounded border-gray-300 dark:border-gray-600 text-blue-600 focus:ring-blue-500 h-3 w-3'
                              />
                              Show on Profile
                            </label>
                          )}
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </div>
              {/* Certifications Section */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700 mt-6'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6'>
                  <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                    Diving Certifications
                  </h2>
                  <button
                    onClick={() => {
                      if (isAddingCertification) {
                        resetCert();
                      }
                      setIsAddingCertification(!isAddingCertification);
                    }}
                    className='flex items-center justify-center px-4 py-2.5 bg-blue-600 text-white rounded-md hover:bg-blue-700 font-semibold shadow-sm transition-all w-full sm:w-auto'
                  >
                    <Plus className='h-4 w-4 mr-2' />
                    Add Certification
                  </button>
                </div>

                {isAddingCertification && (
                  <FormProvider {...certMethods}>
                    <form
                      onSubmit={handleSubmitCert(onCertSubmit)}
                      className='mb-6 p-4 border border-gray-200 dark:border-slate-700 bg-gray-50/50 dark:bg-slate-900/40 rounded-lg'
                    >
                      <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
                        <div>
                          <FormField name='diving_organization_id' label='Diving Organization'>
                            {({ register, name }) => (
                              <select
                                id='add_diving_organization_id'
                                {...register(name)}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  certErrors.diving_organization_id
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              >
                                <option value=''>Select Organization</option>
                                {organizations.map(org => (
                                  <option key={org.id} value={org.id}>
                                    {org.acronym} - {org.name}
                                  </option>
                                ))}
                              </select>
                            )}
                          </FormField>
                        </div>

                        <div>
                          <FormField name='certification_level_id' label='Certification Level'>
                            {({ register, name }) => {
                              // Group levels by category
                              const groupedLevels = availableLevels.reduce((acc, level) => {
                                const category = level.category || 'General';
                                if (!acc[category]) acc[category] = [];
                                acc[category].push(level);
                                return acc;
                              }, {});

                              return (
                                <select
                                  id='add_certification_level_id'
                                  {...register(name)}
                                  className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                    certErrors.certification_level_id
                                      ? 'border-red-500'
                                      : 'border-gray-300 dark:border-slate-600'
                                  }`}
                                  disabled={!selectedOrgId}
                                >
                                  <option value=''>Select Level</option>
                                  {Object.entries(groupedLevels).map(([category, levels]) => (
                                    <optgroup key={category} label={category}>
                                      {levels.map(level => (
                                        <option key={level.id} value={level.id}>
                                          {level.name}
                                        </option>
                                      ))}
                                    </optgroup>
                                  ))}
                                </select>
                              );
                            }}
                          </FormField>
                        </div>

                        <div>
                          <FormField name='card_id' label='Card ID / Certification Number'>
                            {({ register, name }) => (
                              <input
                                id={name}
                                type='text'
                                placeholder='e.g. 12345678 or Digital Card ID (optional)'
                                {...register(name)}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  certErrors.card_id
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              />
                            )}
                          </FormField>
                        </div>

                        <div>
                          <FormField name='certification_date' label='Certification / Issue Date'>
                            {({ register, name }) => (
                              <input
                                id={name}
                                type='date'
                                max={new Date().toISOString().split('T')[0]}
                                {...register(name)}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  certErrors.certification_date
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              />
                            )}
                          </FormField>
                        </div>
                      </div>

                      <div className='mt-2'>
                        <FormField name='is_active'>
                          {({ register, name }) => (
                            <div className='flex items-center'>
                              <input
                                id='add_is_active'
                                type='checkbox'
                                {...register(name)}
                                className='h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 dark:border-slate-600 rounded'
                              />
                              <label
                                htmlFor='add_is_active'
                                className='ml-2 block text-sm text-gray-900 dark:text-slate-100 font-medium'
                              >
                                Active Certification
                              </label>
                            </div>
                          )}
                        </FormField>
                      </div>
                      <div className='flex justify-end space-x-3 mt-4'>
                        <button
                          type='button'
                          onClick={() => {
                            setIsAddingCertification(false);
                            resetCert();
                          }}
                          className='px-4 py-2 text-gray-600 dark:text-slate-300 hover:text-gray-900 dark:hover:text-white transition-colors'
                        >
                          Cancel
                        </button>
                        <button
                          type='submit'
                          disabled={addCertMutation.isLoading}
                          className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50'
                        >
                          {addCertMutation.isLoading ? 'Adding...' : 'Add Certification'}
                        </button>
                      </div>
                    </form>
                  </FormProvider>
                )}

                {editingCertification && (
                  <FormProvider {...certMethods}>
                    <form
                      onSubmit={handleSubmitCert(onCertSubmit)}
                      className='mb-6 p-4 border border-blue-200 dark:border-slate-700 bg-blue-50/20 dark:bg-slate-900/40 rounded-lg'
                    >
                      <div className='flex items-center justify-between mb-4'>
                        <h3 className='text-lg font-medium text-gray-900 dark:text-slate-100'>
                          Edit Certification
                        </h3>
                        <button
                          type='button'
                          onClick={cancelCertificationEdit}
                          className='text-gray-500 hover:text-gray-700 dark:text-slate-400 dark:hover:text-slate-200'
                        >
                          <X className='h-5 w-5' />
                        </button>
                      </div>

                      <div className='grid grid-cols-1 md:grid-cols-2 gap-4'>
                        <div>
                          <FormField name='diving_organization_id' label='Diving Organization'>
                            {({ register, name }) => (
                              <select
                                id='edit_diving_organization_id'
                                {...register(name)}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  certErrors.diving_organization_id
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              >
                                <option value=''>Select Organization</option>
                                {organizations.map(org => (
                                  <option key={org.id} value={org.id}>
                                    {org.acronym} - {org.name}
                                  </option>
                                ))}
                              </select>
                            )}
                          </FormField>
                        </div>

                        <div>
                          <FormField name='certification_level_id' label='Certification Level'>
                            {({ register, name }) => {
                              // Group levels by category
                              const groupedLevels = availableLevels.reduce((acc, level) => {
                                const category = level.category || 'General';
                                if (!acc[category]) acc[category] = [];
                                acc[category].push(level);
                                return acc;
                              }, {});

                              return (
                                <select
                                  id='edit_certification_level_id'
                                  {...register(name)}
                                  className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                    certErrors.certification_level_id
                                      ? 'border-red-500'
                                      : 'border-gray-300 dark:border-slate-600'
                                  }`}
                                  disabled={!selectedOrgId}
                                >
                                  <option value=''>Select Level</option>
                                  {Object.entries(groupedLevels).map(([category, levels]) => (
                                    <optgroup key={category} label={category}>
                                      {levels.map(level => (
                                        <option key={level.id} value={level.id}>
                                          {level.name}
                                        </option>
                                      ))}
                                    </optgroup>
                                  ))}
                                </select>
                              );
                            }}
                          </FormField>
                        </div>

                        <div>
                          <FormField name='card_id' label='Card ID / Certification Number'>
                            {({ register, name }) => (
                              <input
                                id={name}
                                type='text'
                                placeholder='e.g. 12345678 or Digital Card ID (optional)'
                                {...register(name)}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  certErrors.card_id
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              />
                            )}
                          </FormField>
                        </div>

                        <div>
                          <FormField name='certification_date' label='Certification / Issue Date'>
                            {({ register, name }) => (
                              <input
                                id={name}
                                type='date'
                                max={new Date().toISOString().split('T')[0]}
                                {...register(name)}
                                className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                                  certErrors.certification_date
                                    ? 'border-red-500'
                                    : 'border-gray-300 dark:border-slate-600'
                                }`}
                              />
                            )}
                          </FormField>
                        </div>
                      </div>

                      <div className='mt-2'>
                        <FormField name='is_active'>
                          {({ register, name }) => (
                            <div className='flex items-center'>
                              <input
                                id='edit_is_active'
                                type='checkbox'
                                {...register(name)}
                                className='h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 dark:border-slate-600 rounded'
                              />
                              <label
                                htmlFor='edit_is_active'
                                className='ml-2 block text-sm text-gray-900 dark:text-slate-100 font-medium'
                              >
                                Active Certification
                              </label>
                            </div>
                          )}
                        </FormField>
                      </div>
                      <div className='flex justify-end space-x-3 mt-4'>
                        <button
                          type='button'
                          onClick={cancelCertificationEdit}
                          className='px-4 py-2 text-gray-600 dark:text-slate-300 hover:text-gray-900 dark:hover:text-white transition-colors'
                        >
                          Cancel
                        </button>
                        <button
                          type='submit'
                          disabled={updateCertMutation.isLoading}
                          className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50'
                        >
                          {updateCertMutation.isLoading ? 'Updating...' : 'Update Certification'}
                        </button>
                      </div>
                    </form>
                  </FormProvider>
                )}

                {certifications.length === 0 ? (
                  <div className='text-center py-8'>
                    <Award className='h-12 w-12 text-gray-400 mx-auto mb-4' />
                    <p className='text-gray-500'>No certifications added yet.</p>
                    <p className='text-sm text-gray-400'>
                      Add your first diving certification to get started.
                    </p>
                  </div>
                ) : (
                  <div className='space-y-4'>
                    {certifications.map(cert => (
                      <div
                        key={cert.id}
                        className={`relative p-3 sm:p-4 border rounded-lg ${
                          cert.is_active
                            ? 'border-green-200 bg-green-50'
                            : 'border-gray-200 bg-gray-50'
                        }`}
                      >
                        <div className='flex flex-col'>
                          {/* Top Header: Logo + Info */}
                          <div className='flex items-start gap-3 sm:gap-4 pr-10'>
                            <Link
                              to={`/resources/diving-organizations/${(cert.certification_level_link?.organization_slug || cert.diving_organization.acronym || cert.diving_organization.name).toLowerCase()}`}
                              className='transition-transform hover:scale-105 shrink-0'
                              title={`View ${cert.diving_organization.acronym || cert.diving_organization.name} details`}
                            >
                              <OrganizationLogo
                                org={cert.diving_organization}
                                size='h-10 w-10 sm:h-12 sm:w-12'
                                textSize='text-xs sm:text-sm'
                              />
                            </Link>

                            {/* Info */}
                            <div className='flex-1 min-w-0'>
                              <Link
                                to={`/resources/diving-organizations/${(cert.certification_level_link?.organization_slug || cert.diving_organization.acronym || cert.diving_organization.name).toLowerCase()}/certifications/${cert.certification_level_link?.slug || slugify(cert.certification_level)}`}
                                className='block group'
                                title={`View ${cert.certification_level} details`}
                              >
                                <div className='flex items-start sm:items-center space-x-2'>
                                  <div
                                    className={`h-2 w-2 sm:h-2.5 sm:w-2.5 rounded-full shrink-0 mt-1 sm:mt-0 ${
                                      cert.is_active
                                        ? 'bg-green-500 shadow-[0_0_5px_rgba(34,197,94,0.5)]'
                                        : 'bg-gray-400'
                                    }`}
                                    title={cert.is_active ? 'Active' : 'Inactive'}
                                  />
                                  <span className='font-bold text-gray-900 leading-tight group-hover:text-blue-600 transition-colors block text-sm sm:text-base whitespace-normal break-words'>
                                    {cert.diving_organization.acronym} - {cert.certification_level}
                                  </span>
                                </div>
                              </Link>
                              {(cert.card_id || cert.certification_date) && (
                                <div className='mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-gray-500 dark:text-slate-400'>
                                  {cert.card_id && (
                                    <span className='font-mono'>
                                      Card ID:{' '}
                                      <span className='font-semibold text-gray-700 dark:text-slate-200'>
                                        {cert.card_id}
                                      </span>
                                    </span>
                                  )}
                                  {cert.card_id && cert.certification_date && <span>•</span>}
                                  {cert.certification_date && (
                                    <span>
                                      Issued:{' '}
                                      <span className='font-semibold text-gray-700 dark:text-slate-200'>
                                        {formatDate(cert.certification_date)}
                                      </span>
                                    </span>
                                  )}
                                </div>
                              )}
                            </div>
                          </div>

                          {/* Bottom Row: Full Width Badges */}
                          {renderCertificationFeatures(cert)}
                        </div>

                        {/* Absolute Top-Right Dropdown (Kebab Menu) */}
                        <div className='absolute top-2 right-2 sm:top-3 sm:right-3'>
                          <Dropdown
                            menu={{
                              items: [
                                {
                                  key: 'edit',
                                  icon: <Edit size={14} />,
                                  label: 'Edit Certification',
                                  onClick: () => startEditCertification(cert),
                                },
                                {
                                  type: 'divider',
                                },
                                {
                                  key: 'delete',
                                  icon: <Trash2 size={14} className='text-red-500' />,
                                  label: <span className='text-red-500 font-medium'>Delete</span>,
                                  onClick: () => handleDeleteCertification(cert.id),
                                },
                              ],
                            }}
                            trigger={['click']}
                            placement='bottomRight'
                          >
                            <button
                              className='p-1.5 text-gray-400 hover:text-gray-800 hover:bg-gray-200 rounded-full transition-colors flex items-center justify-center'
                              title='More Actions'
                            >
                              <MoreVertical className='h-5 w-5' />
                            </button>
                          </Dropdown>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}

          {/* TAB 3: GEAR, BOOKINGS & MEDICAL */}
          {activeTab === 'operations' && (
            <>
              {/* Diving Gear & Equipment Configurations Section */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
                  <div className='flex items-start gap-3'>
                    <div className='p-2.5 bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 rounded-xl mt-0.5 shrink-0'>
                      <Gauge className='h-6 w-6' />
                    </div>
                    <div>
                      <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                        Diving Gear Configurations
                      </h2>
                      <p className='text-sm text-gray-500 dark:text-slate-400 mt-1 max-w-xl'>
                        Manage tailored equipment profiles, cylinder preferences, wetsuit sizing,
                        and lead weights for tropical, cold water, or technical dives.
                      </p>
                    </div>
                  </div>

                  <Link
                    to='/profile/gear'
                    className='inline-flex items-center justify-center px-4 py-2.5 bg-blue-600 text-white rounded-md hover:bg-blue-700 font-semibold shadow-sm transition-all text-sm shrink-0'
                  >
                    Manage Gear Profiles
                  </Link>
                </div>
              </div>

              {/* My Dive Bookings Section */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700 mt-6'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
                  <div className='flex items-start gap-3'>
                    <div className='p-2.5 bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 rounded-xl mt-0.5 shrink-0'>
                      <Ticket className='h-6 w-6' />
                    </div>
                    <div>
                      <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                        My Dive Bookings
                      </h2>
                      <p className='text-sm text-gray-500 dark:text-slate-400 mt-1 max-w-xl'>
                        View upcoming reservations, access digital vouchers with QR check-in, and
                        download pre-dive safety briefings.
                      </p>
                    </div>
                  </div>

                  <Link
                    to='/profile/bookings'
                    className='inline-flex items-center justify-center px-4 py-2.5 bg-indigo-600 text-white rounded-md hover:bg-indigo-700 font-semibold shadow-sm transition-all text-sm shrink-0'
                  >
                    View Bookings
                  </Link>
                </div>
              </div>

              {/* Annual Medical Declaration Section */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700 mt-6'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
                  <div className='flex items-start gap-3'>
                    <div className='p-2.5 bg-red-50 dark:bg-rose-950/60 text-red-600 dark:text-rose-400 rounded-xl mt-0.5 shrink-0'>
                      <HeartPulse className='h-6 w-6' />
                    </div>
                    <div>
                      <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                        Medical Self-Declaration (DMSC 2020)
                      </h2>
                      <p className='text-sm text-gray-500 dark:text-slate-400 mt-1 max-w-xl'>
                        Manage your 1-year annual medical screening, upload physician certificates,
                        and review diving center approvals. Protected by GDPR Article 9 encryption.
                      </p>
                    </div>
                  </div>

                  <Link
                    to='/profile/medical'
                    className='inline-flex items-center justify-center px-4 py-2.5 bg-red-600 text-white rounded-md hover:bg-red-700 font-semibold shadow-sm transition-all text-sm shrink-0'
                  >
                    Manage Medical
                  </Link>
                </div>
              </div>
            </>
          )}

          {/* TAB 4: PREFERENCES & API */}
          {activeTab === 'preferences' && (
            <>
              {/* Notification Channels & Preferences */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
                  <div className='flex items-start gap-3'>
                    <div className='p-2.5 bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 rounded-xl mt-0.5 shrink-0'>
                      <Bell className='h-6 w-6' />
                    </div>
                    <div>
                      <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                        Notification Channels &amp; Preferences
                      </h2>
                      <p className='text-sm text-gray-500 dark:text-slate-400 mt-1 max-w-xl'>
                        Manage email digests, dive buddy alerts, message notifications, and platform
                        updates.
                      </p>
                    </div>
                  </div>

                  <div className='flex flex-wrap gap-2.5 shrink-0'>
                    <Link
                      to='/notifications/preferences'
                      className='inline-flex items-center justify-center px-4 py-2.5 bg-blue-600 text-white rounded-md hover:bg-blue-700 font-semibold shadow-sm transition-all text-sm'
                    >
                      <Settings className='h-4 w-4 mr-2' />
                      Preferences
                    </Link>
                    <Link
                      to='/notifications'
                      className='inline-flex items-center justify-center px-4 py-2.5 bg-gray-100 dark:bg-slate-700 hover:bg-gray-200 dark:hover:bg-slate-600 text-gray-800 dark:text-slate-200 rounded-md font-semibold text-sm transition-all'
                    >
                      View All
                    </Link>
                  </div>
                </div>
              </div>

              {/* Device Push Notifications Status & Setup */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700'>
                <div className='flex items-start gap-3 mb-4'>
                  <div className='p-2.5 bg-sky-50 dark:bg-sky-950/60 text-sky-600 dark:text-sky-400 rounded-xl mt-0.5 shrink-0'>
                    <Smartphone className='h-6 w-6' />
                  </div>
                  <div>
                    <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                      Device Push Notifications
                    </h2>
                    <p className='text-sm text-gray-500 dark:text-slate-400 mt-1'>
                      Get real-time alerts on your phone or desktop browser when a dive buddy
                      messages you or coordinates a dive trip.
                    </p>
                  </div>
                </div>

                <div className='mt-2'>
                  {pushStatus === 'supported' && (
                    <button
                      type='button'
                      onClick={handleEnablePush}
                      className='inline-flex items-center px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-md transition-colors text-sm shadow-sm'
                    >
                      <Smartphone size={16} className='mr-2' />
                      Enable Device Push Notifications
                    </button>
                  )}
                  {pushStatus === 'granted' && (
                    <div className='inline-flex items-center px-3.5 py-2 text-green-700 dark:text-emerald-300 bg-green-50 dark:bg-emerald-950/40 rounded-md border border-green-200 dark:border-emerald-800/60 text-sm font-semibold'>
                      <Smartphone size={16} className='mr-2' />
                      Device Notifications Active
                    </div>
                  )}
                  {pushStatus === 'denied' && (
                    <div className='inline-flex items-center px-3.5 py-2 text-red-700 dark:text-rose-300 bg-red-50 dark:bg-rose-950/40 rounded-md border border-red-200 dark:border-rose-800/60 text-sm font-semibold'>
                      <Smartphone size={16} className='mr-2' />
                      Push Notifications Blocked in Browser Settings
                    </div>
                  )}
                  {pushStatus === 'unsupported' && (
                    <div className='text-xs text-gray-500 dark:text-slate-400 italic'>
                      Web Push notifications require a secure connection (HTTPS).
                    </div>
                  )}
                </div>
              </div>

              {/* Developer Personal Access Tokens (PATs) */}
              <div className='bg-white dark:bg-slate-800 p-4 sm:p-6 rounded-lg shadow-md border border-gray-100 dark:border-slate-700'>
                <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
                  <div className='flex items-start gap-3'>
                    <div className='p-2.5 bg-purple-50 dark:bg-purple-950/60 text-purple-600 dark:text-purple-400 rounded-xl mt-0.5 shrink-0'>
                      <Key className='h-6 w-6' />
                    </div>
                    <div>
                      <h2 className='text-lg sm:text-xl font-bold text-gray-900 dark:text-slate-100 uppercase tracking-tight'>
                        Personal Access Tokens (PATs)
                      </h2>
                      <p className='text-sm text-gray-500 dark:text-slate-400 mt-1 max-w-xl'>
                        Create and manage API keys for automated logbook uploads, dive computer
                        integrations, and CLI tools.
                      </p>
                    </div>
                  </div>

                  <Link
                    to='/personal-access-tokens'
                    className='inline-flex items-center justify-center px-4 py-2.5 bg-purple-600 text-white rounded-md hover:bg-purple-700 font-semibold shadow-sm transition-all text-sm shrink-0'
                  >
                    <Key className='h-4 w-4 mr-2' />
                    Manage API Tokens
                  </Link>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Change Password Modal */}
        <Modal
          title='Change Your Password'
          open={isChangingPassword}
          onCancel={() => {
            setIsChangingPassword(false);
            resetPassword();
          }}
          footer={null}
          destroyOnHidden
        >
          <FormProvider {...passwordMethods}>
            <form onSubmit={handleSubmitPassword(onPasswordSubmit)} className='space-y-4 mt-4'>
              <div>
                <FormField name='current_password' label='Current Password'>
                  {({ register, name }) => (
                    <input
                      type='password'
                      {...register(name)}
                      className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                        passwordErrors.current_password
                          ? 'border-red-500'
                          : 'border-gray-300 dark:border-slate-600'
                      }`}
                    />
                  )}
                </FormField>
              </div>

              <div>
                <FormField name='new_password' label='New Password'>
                  {({ register, name }) => (
                    <input
                      type='password'
                      {...register(name)}
                      className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                        passwordErrors.new_password
                          ? 'border-red-500'
                          : 'border-gray-300 dark:border-slate-600'
                      }`}
                    />
                  )}
                </FormField>
              </div>

              <div>
                <FormField name='confirm_password' label='Confirm New Password'>
                  {({ register, name }) => (
                    <input
                      type='password'
                      {...register(name)}
                      className={`w-full px-3 py-2 border rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 ${
                        passwordErrors.confirm_password
                          ? 'border-red-500'
                          : 'border-gray-300 dark:border-slate-600'
                      }`}
                    />
                  )}
                </FormField>
              </div>

              <div className='flex justify-end space-x-3 pt-4 border-t border-gray-100 dark:border-slate-700 mt-6'>
                <button
                  type='button'
                  onClick={() => {
                    setIsChangingPassword(false);
                    resetPassword();
                  }}
                  className='px-4 py-2 text-gray-600 dark:text-slate-300 hover:text-gray-900 dark:hover:text-white transition-colors'
                >
                  Cancel
                </button>
                <button
                  type='submit'
                  disabled={changePasswordMutation.isLoading}
                  className='px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50'
                >
                  {changePasswordMutation.isLoading ? 'Changing...' : 'Change Password'}
                </button>
              </div>
            </form>
          </FormProvider>
        </Modal>

        <AvatarEditor
          isOpen={isAvatarModalOpen}
          onClose={() => setIsAvatarModalOpen(false)}
          currentAvatarUrl={user.avatar_url}
          currentAvatarFullUrl={user.avatar_full_url}
          currentType={user.avatar_type}
          username={user.username}
          googleAvatarUrl={user.google_avatar_url}
          facebookAvatarUrl={user.facebook_avatar_url}
          onAvatarUpdated={updatedUser => updateUser(updatedUser)}
        />
      </div>
    </>
  );
};

export default Profile;
