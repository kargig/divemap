import {
  Star,
  MapPin,
  Phone,
  Mail,
  Globe,
  Edit,
  Award,
  Crown,
  AlertCircle,
  X,
  ArrowLeft,
  ExternalLink,
  Navigation,
  Calendar,
  ChevronLeft,
  ChevronRight,
  LogIn,
  MessageSquare,
  Bell,
  Plus,
  Users,
  UserPlus,
  Trash2,
  Coins,
} from 'lucide-react';
import { useState, useEffect } from 'react';
import toast from 'react-hot-toast';
import { useQuery, useMutation, useQueryClient } from 'react-query';
import { useParams, Link, useNavigate, useLocation, useSearchParams } from 'react-router-dom';
import Captions from 'yet-another-react-lightbox/plugins/captions';
import Download from 'yet-another-react-lightbox/plugins/download';
import Fullscreen from 'yet-another-react-lightbox/plugins/fullscreen';
import Inline from 'yet-another-react-lightbox/plugins/inline';
import Slideshow from 'yet-another-react-lightbox/plugins/slideshow';
import Thumbnails from 'yet-another-react-lightbox/plugins/thumbnails';

import api, { createChatRoom } from '../api';
import Avatar from '../components/Avatar';
import Breadcrumbs from '../components/Breadcrumbs';
import DivingCenterSummaryCard from '../components/DivingCenterSummaryCard';
import Lightbox from '../components/Lightbox/Lightbox';
import ReactImage from '../components/Lightbox/ReactImage';
import MaskedEmail from '../components/MaskedEmail';
import RateLimitError from '../components/RateLimitError';
import SEO from '../components/SEO';
import ShareButton from '../components/ShareButton';
import TripCard from '../components/TripCard';
import TripFormModal from '../components/TripFormModal';
import Button from '../components/ui/Button';
import Modal from '../components/ui/Modal';
import StarfishRating from '../components/ui/StarfishRating';
import YouTubePreview from '../components/YouTubePreview';
import { useAuth } from '../contexts/AuthContext';
import { useSetting } from '../hooks/useSettings';
import { getDiveSites, getDiveSite } from '../services/diveSites';
import {
  claimDivingCenterOwnership,
  followDivingCenter,
  unfollowDivingCenter,
  getFollowStatus,
  broadcastTextMessage,
  getDivingCenters,
  getManagedDivingCenters,
  broadcastTrip,
  getCenterManagers,
  addCenterManager,
  removeCenterManager,
} from '../services/divingCenters';
import { getParsedTrips, deleteParsedTrip, updateParsedTrip } from '../services/newsletters';
import { extractErrorMessage } from '../utils/apiErrors';
import { formatCost, DEFAULT_CURRENCY } from '../utils/currency';
import { formatDate } from '../utils/dateHelpers';
import { decodeHtmlEntities } from '../utils/htmlDecode';
import { handleRateLimitError } from '../utils/rateLimitHandler';
import { slugify, getDivingCenterSlug } from '../utils/slugify';
import { renderTextWithLinks } from '../utils/textHelpers';

import NotFound from './NotFound';
import UnprocessableEntity from './UnprocessableEntity';

// Use extractErrorMessage from api.js
const getErrorMessage = error => extractErrorMessage(error, 'An error occurred');

const DivingCenterDetail = () => {
  const { id, slug } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [rating, setRating] = useState(0);
  const [newComment, setNewComment] = useState('');
  const [editingComment, setEditingComment] = useState(null);
  const [editCommentText, setEditCommentText] = useState('');
  const [showOwnershipClaim, setShowOwnershipClaim] = useState(false);
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = searchParams.get('tab') || (user ? 'trips' : 'overview');

  const setActiveTab = tab => {
    setSearchParams(
      prev => {
        prev.set('tab', tab);
        return prev;
      },
      { replace: true }
    );
  };
  const [lightboxIndex, setLightboxIndex] = useState(0);
  const [isLightboxOpen, setIsLightboxOpen] = useState(false);
  const [broadcastMessage, setBroadcastMessage] = useState('');
  const [ownershipReason, setOwnershipReason] = useState('');
  const [editingTrip, setEditingTrip] = useState(null);
  const [managerUsername, setManagerUsername] = useState('');
  const [isEditTripModalOpen, setIsEditTripModalOpen] = useState(false);
  const [tripsDateRange, setTripsDateRange] = useState(() => {
    // Start with current date, going forward 3 months
    const startDate = new Date();
    const endDate = new Date();
    endDate.setMonth(endDate.getMonth() + 3);
    return { startDate, endDate };
  });

  // Fetch diving center details
  const {
    data: center,
    isLoading,
    error,
  } = useQuery(
    ['diving-center', id],
    () => api.get(`/api/v1/diving-centers/${id}`).then(response => response.data),
    {
      enabled: !!id,
      retry: (failureCount, error) => {
        if (error.response?.status === 404 || error.response?.status === 422) return false;
        return failureCount < 3;
      },
      retryDelay: 1000,
      staleTime: 5 * 60 * 1000, // 5 minutes
      cacheTime: 10 * 60 * 1000, // 10 minutes,
      keepPreviousData: true, // Keep previous data while refetching
    }
  );

  // Fetch centers managed by current user
  const { data: managedCenters = [] } = useQuery(
    ['my-managed-diving-centers', user?.id],
    getManagedDivingCenters,
    {
      enabled: !!user,
      staleTime: 10 * 60 * 1000,
    }
  );
  const isMyDivingCenter = (managedCenters ?? []).some(mc => mc.id === parseInt(id, 10));

  // Query for dive sites (for dropdown)
  const { data: diveSites = [] } = useQuery(
    'dive-sites',
    () => getDiveSites({ page_size: 100 }).then(res => res.items || []),
    {
      enabled: !!id && isEditTripModalOpen,
      staleTime: 5 * 60 * 1000,
    }
  );

  // Query for diving centers (for dropdown)
  const { data: divingCenters = [] } = useQuery(
    'diving-centers',
    () => getDivingCenters({ page_size: 100 }).then(res => res.items || []),
    {
      enabled: !!id && isEditTripModalOpen,
      staleTime: 5 * 60 * 1000,
    }
  );

  // Function to get dive site by ID if not in the list
  const getDiveSiteById = async siteId => {
    try {
      const site = await getDiveSite(siteId);
      return site;
    } catch (error) {
      console.error('Error fetching dive site by ID:', error);
    }
    return null;
  };

  // State to store additional dive sites that are not in the main list
  const [additionalDiveSites, setAdditionalDiveSites] = useState([]);

  // Function to ensure dive site is available in dropdown
  const ensureDiveSiteAvailable = async siteId => {
    if (!siteId) return;

    const existingSite =
      diveSites.find(s => s.id === siteId) || additionalDiveSites.find(s => s.id === siteId);

    if (!existingSite) {
      const site = await getDiveSiteById(siteId);
      if (site) {
        setAdditionalDiveSites(prev => {
          // Avoid duplicates
          if (prev.find(s => s.id === siteId)) return prev;
          return [...prev, site];
        });
      }
    }
  };

  // Redirect to canonical URL with slug and appropriate default view
  useEffect(() => {
    if (center && center.name) {
      const expectedSlug = getDivingCenterSlug(center);

      // 1. If user is owner/manager of THIS center and no specific tab was requested, go directly to Management Portal
      if (isMyDivingCenter && !searchParams.get('tab')) {
        navigate(`/diving-centers/${id}/${expectedSlug}/manage`, { replace: true });
        return;
      }

      if (searchParams.get('tab') === 'manage' || slug === 'manage') {
        navigate(`/diving-centers/${id}/${expectedSlug}/manage`, { replace: true });
        return;
      }

      // 2. If user is logged in (not manager of this center) and no specific tab was requested, default to Upcoming Trips tab
      if (user && !isMyDivingCenter && !searchParams.get('tab')) {
        navigate(`/diving-centers/${id}/${expectedSlug}?tab=trips`, { replace: true });
        return;
      }

      // 3. Otherwise maintain canonical slug
      if (!slug || slug !== expectedSlug) {
        navigate(`/diving-centers/${id}/${expectedSlug}${location.search}`, { replace: true });
      }
    }
  }, [center, id, slug, navigate, location.search, searchParams, user, isMyDivingCenter]);

  // Show toast notifications for rate limiting errors
  useEffect(() => {
    handleRateLimitError(error, 'diving center details', () => window.location.reload());
  }, [error]);

  // Check if user has edit privileges
  const canEdit =
    user &&
    center &&
    (user.is_admin ||
      user.is_moderator ||
      (center.owner_username === user.username && center.ownership_status === 'approved'));

  // Fetch center organizations
  const { data: organizations = [], isLoading: orgLoading } = useQuery(
    ['diving-center-organizations', id],
    () => api.get(`/api/v1/diving-centers/${id}/organizations`).then(res => res.data),
    {
      enabled: !!id && !!center,
      retry: (failureCount, error) => {
        if (error.response?.status === 404 || error.response?.status === 422) return false;
        return failureCount < 3;
      },
      retryDelay: 1000,
      keepPreviousData: true, // Keep previous data while refetching
    }
  );

  // Fetch reviews disabled setting
  const { data: reviewsDisabledSetting } = useSetting('disable_diving_center_reviews');
  // Calculate if reviews are enabled (setting value false = enabled)
  const reviewsEnabled = reviewsDisabledSetting?.value === false;

  // Set initial rating to user's previous rating if available
  useEffect(() => {
    if (center) {
      if (center.user_rating) {
        setRating(center.user_rating);
      } else {
        setRating(0); // Reset to 0 if user hasn't rated this diving center
      }
    }
  }, [center]);

  const broadcastTextMutation = useMutation(message => broadcastTextMessage(id, message), {
    onSuccess: () => {
      toast.success('Broadcast message sent successfully!');
      setBroadcastMessage('');
    },
    onError: error => {
      toast.error(getErrorMessage(error) || 'Failed to send broadcast');
    },
  });

  const handleBroadcastSubmit = e => {
    e.preventDefault();
    if (!broadcastMessage.trim()) return;
    broadcastTextMutation.mutate(broadcastMessage);
  };

  // Fetch comments
  const { data: comments, isLoading: commentsLoading } = useQuery(
    ['diving-center-comments', id],
    () => api.get(`/api/v1/diving-centers/${id}/comments`),
    {
      select: response => response.data,
      enabled: !!id && !!center,
      retry: (failureCount, error) => {
        if (error.response?.status === 404 || error.response?.status === 422) return false;
        return failureCount < 3;
      },
      retryDelay: 1000,
      keepPreviousData: true, // Keep previous data while refetching
    }
  );

  // Helper to format date for API (YYYY-MM-DD)
  const formatDateForAPI = date => {
    if (!date) return '';
    const d = new Date(date);
    return d.toISOString().split('T')[0];
  };

  // Helper to format date range for display
  const formatDateRange = () => {
    const start = formatDate(tripsDateRange.startDate);
    const end = formatDate(tripsDateRange.endDate);
    return `${start} - ${end}`;
  };

  // Navigate trips date ranges (3 months at a time)
  const navigateTripsRange = direction => {
    setTripsDateRange(prev => {
      const newStartDate = new Date(prev.startDate);
      const newEndDate = new Date(prev.endDate);

      if (direction === 'next') {
        // Move forward 3 months
        newStartDate.setMonth(newStartDate.getMonth() + 3);
        newEndDate.setMonth(newEndDate.getMonth() + 3);
      } else {
        // Move backward 3 months
        newStartDate.setMonth(newStartDate.getMonth() - 3);
        newEndDate.setMonth(newEndDate.getMonth() - 3);
      }

      return { startDate: newStartDate, endDate: newEndDate };
    });
  };

  const isOwner = Boolean(
    user &&
    center &&
    ((user.id && (user.id === center.created_by || user.id === center.owner_id)) ||
      (center.owner_username &&
        center.owner_username === user.username &&
        center.ownership_status === 'approved'))
  );
  const isAdmin = Boolean(user?.is_admin);
  const isManager = Boolean(center?.is_manager);
  const isModerator = Boolean(user?.is_moderator);
  const shouldShowManage = isOwner || isAdmin || isManager || isModerator;
  const shouldShowEdit = canEdit || isOwner || isAdmin || isModerator;

  // Queries & Mutations for Managers
  const { data: managers = [], refetch: refetchManagers } = useQuery(
    ['diving-center-managers', id],
    () => getCenterManagers(id),
    {
      enabled: !!id && shouldShowManage, // Only load if permitted
    }
  );

  const addManagerMutation = useMutation(username => addCenterManager(id, username), {
    onSuccess: () => {
      toast.success('Manager added successfully!');
      setManagerUsername('');
      refetchManagers();
    },
    onError: error => {
      toast.error(getErrorMessage(error) || 'Failed to add manager');
    },
  });

  const removeManagerMutation = useMutation(userId => removeCenterManager(id, userId), {
    onSuccess: () => {
      toast.success('Manager removed successfully!');
      refetchManagers();
    },
    onError: error => {
      toast.error(getErrorMessage(error) || 'Failed to remove manager');
    },
  });

  // Fetch dive trips for this diving center within the date range
  const { data: tripsResponse, isLoading: tripsLoading } = useQuery(
    ['diving-center-trips', id, tripsDateRange.startDate, tripsDateRange.endDate],
    () =>
      getParsedTrips({
        diving_center_id: parseInt(id),
        start_date: formatDateForAPI(tripsDateRange.startDate),
        end_date: formatDateForAPI(tripsDateRange.endDate),
        limit: 100,
        sort_by: 'trip_date',
        sort_order: 'desc',
      }),
    {
      enabled: !!id && !!center, // Fetch for all users to show preview
      retry: (failureCount, error) => {
        if (error.response?.status === 404 || error.response?.status === 422) return false;
        return failureCount < 2;
      },
      staleTime: 2 * 60 * 1000, // 2 minutes
    }
  );

  const trips = tripsResponse?.items || [];

  // Rating mutation
  const rateMutation = useMutation(
    ({ score }) => api.post(`/api/v1/diving-centers/${id}/rate`, { score }),
    {
      onSuccess: () => {
        queryClient.invalidateQueries(['diving-center', id]);
        toast.success('Rating submitted successfully!');
        setRating(0);
      },
      onError: error => {
        toast.error(extractErrorMessage(error, 'Failed to submit rating'));
      },
    }
  );

  // Comment mutations
  const createCommentMutation = useMutation(
    commentText => api.post(`/api/v1/diving-centers/${id}/comments`, { comment_text: commentText }),
    {
      onSuccess: () => {
        queryClient.invalidateQueries(['diving-center-comments', id]);
        setNewComment('');
        toast.success('Comment added successfully!');
      },
      onError: error => {
        toast.error(extractErrorMessage(error, 'Failed to add comment'));
      },
    }
  );

  const updateCommentMutation = useMutation(
    ({ commentId, commentText }) =>
      api.put(`/api/v1/diving-centers/${id}/comments/${commentId}`, { comment_text: commentText }),
    {
      onSuccess: () => {
        queryClient.invalidateQueries(['diving-center-comments', id]);
        setEditingComment(null);
        setEditCommentText('');
        toast.success('Comment updated successfully!');
      },
      onError: error => {
        toast.error(extractErrorMessage(error, 'Failed to update comment'));
      },
    }
  );

  const deleteCommentMutation = useMutation(
    commentId => api.delete(`/api/v1/diving-centers/${id}/comments/${commentId}`),
    {
      onSuccess: () => {
        queryClient.invalidateQueries(['diving-center-comments', id]);
        toast.success('Comment deleted successfully!');
      },
      onError: error => {
        toast.error(extractErrorMessage(error, 'Failed to delete comment'));
      },
    }
  );

  // Ownership claim mutation
  const ownershipClaimMutation = useMutation(reason => claimDivingCenterOwnership(id, { reason }), {
    onSuccess: () => {
      queryClient.invalidateQueries(['diving-center', id]);
      setShowOwnershipClaim(false);
      setOwnershipReason('');
      toast.success('Ownership claim submitted successfully! Waiting for admin approval.');
    },
    onError: error => {
      toast.error(extractErrorMessage(error, 'Failed to submit ownership claim'));
    },
  });

  const updateTripMutation = useMutation(({ tripId, data }) => updateParsedTrip(tripId, data), {
    onSuccess: () => {
      toast.success('Trip updated successfully');
      setIsEditTripModalOpen(false);
      setEditingTrip(null);
      queryClient.invalidateQueries(['diving-center-trips', id]);
    },
    onError: error => {
      toast.error(`Update failed: ${extractErrorMessage(error)}`);
    },
  });

  const deleteTripMutation = useMutation(deleteParsedTrip, {
    onSuccess: () => {
      toast.success('Trip deleted successfully');
      queryClient.invalidateQueries(['diving-center-trips', id]);
    },
    onError: error => {
      toast.error(`Delete failed: ${extractErrorMessage(error)}`);
    },
  });

  const handleEditTrip = trip => {
    // Ensure the dive sites are available in the dropdown
    if (trip.dives && trip.dives.length > 0) {
      trip.dives.forEach(dive => {
        if (dive.dive_site_id) {
          ensureDiveSiteAvailable(dive.dive_site_id);
        }
      });
    }
    setEditingTrip(trip);
    setIsEditTripModalOpen(true);
  };

  const handleUpdateTrip = async (tripId, tripData) => {
    try {
      const updatedTrip = await updateTripMutation.mutateAsync({ tripId, data: tripData });

      // Handle broadcast if checked
      if (tripData.broadcast_to_followers) {
        try {
          await broadcastTrip(id, tripId, { is_update: true });
          toast.success('Trip broadcasted to followers!');
        } catch (err) {
          toast.error('Failed to broadcast trip update');
        }
      }
    } catch (error) {
      // Error handled in mutation
    }
  };

  const handleDeleteTrip = tripId => {
    if (window.confirm('Are you sure you want to delete this trip?')) {
      deleteTripMutation.mutate(tripId);
    }
  };

  const handleOwnershipClaim = e => {
    e.preventDefault();
    if (!ownershipReason.trim()) {
      toast.error('Please provide a reason for your ownership claim');
      return;
    }
    ownershipClaimMutation.mutate(ownershipReason);
  };

  const handleRating = score => {
    setRating(score);
    rateMutation.mutate({ score });
  };

  const handleSubmitComment = e => {
    e.preventDefault();
    createCommentMutation.mutate(newComment);
  };

  const handleEditComment = comment => {
    setEditingComment(comment.id);
    setEditCommentText(comment.comment_text);
  };

  const handleUpdateComment = () => {
    updateCommentMutation.mutate({
      commentId: editingComment,
      commentText: editCommentText,
    });
  };

  const handleDeleteComment = commentId => {
    if (window.confirm('Are you sure you want to delete this comment?')) {
      deleteCommentMutation.mutate(commentId);
    }
  };

  const renderStars = (rating, interactive = false) => {
    return (
      <div className='flex space-x-1'>
        {[1, 2, 3, 4, 5].map(star => (
          <button
            key={star}
            onClick={() => interactive && handleRating(star)}
            className={`${
              interactive ? 'cursor-pointer hover:scale-110 transition-transform' : ''
            }`}
            disabled={!interactive}
          >
            <Star
              className={`h-5 w-5 ${
                star <= rating ? 'text-yellow-400 fill-current' : 'text-gray-300'
              }`}
            />
          </button>
        ))}
      </div>
    );
  };

  const getMetaDescription = () => {
    if (!center) return '';

    const parts = [center.name];

    if (center.city || center.country) {
      parts.push(
        `is a diving center in ${[center.city, center.country].filter(Boolean).join(', ')}.`
      );
    } else {
      parts.push('is a diving center.');
    }

    if (center.average_rating) {
      parts.push(
        `Rated ${center.average_rating.toFixed(1)}/5 from ${center.total_ratings} reviews.`
      );
    }

    if (center.description) {
      const decodedDesc = decodeHtmlEntities(center.description);
      parts.push(decodedDesc.substring(0, 100) + (decodedDesc.length > 100 ? '...' : ''));
    }

    return parts.join(' ');
  };

  const getSchema = () => {
    if (!center) return null;

    const itemListElement = [
      {
        '@type': 'ListItem',
        position: 1,
        name: 'Home',
        item: window.location.origin,
      },
      {
        '@type': 'ListItem',
        position: 2,
        name: 'Diving Centers',
        item: `${window.location.origin}/diving-centers`,
      },
    ];

    let currentPosition = 3;

    if (center.country) {
      itemListElement.push({
        '@type': 'ListItem',
        position: currentPosition++,
        name: center.country,
        item: `${window.location.origin}/diving-centers?country=${encodeURIComponent(center.country)}`,
      });
    }

    if (center.city) {
      itemListElement.push({
        '@type': 'ListItem',
        position: currentPosition++,
        name: center.city,
        item: `${window.location.origin}/diving-centers?country=${encodeURIComponent(
          center.country || ''
        )}&city=${encodeURIComponent(center.city)}`,
      });
    }

    itemListElement.push({
      '@type': 'ListItem',
      position: currentPosition,
      name: center.name,
      item: window.location.href,
    });

    const schema = {
      '@context': 'https://schema.org',
      '@type': ['SportsActivityLocation', 'LocalBusiness'],
      name: center.name,
      description: center.description,
      url: window.location.href,
      address: {
        '@type': 'PostalAddress',
        addressCountry: center.country,
        addressRegion: center.region,
        addressLocality: center.city,
      },
      geo: {
        '@type': 'GeoCoordinates',
        latitude: center.latitude,
        longitude: center.longitude,
      },
      telephone: center.phone,
      email: center.email,
      breadcrumb: {
        '@type': 'BreadcrumbList',
        itemListElement: itemListElement,
      },
    };

    if (center.average_rating) {
      schema.aggregateRating = {
        '@type': 'AggregateRating',
        ratingValue: center.average_rating,
        reviewCount: center.total_ratings,
        bestRating: '5',
        worstRating: '1',
      };
    }

    if (center.website) {
      schema.sameAs = [center.website];
    }

    return schema;
  };

  if (isLoading) {
    return (
      <div className='min-h-screen bg-gray-50 py-8'>
        <div className='max-w-4xl mx-auto'>
          <div className='bg-white rounded-lg shadow-md p-6'>
            <div className='animate-pulse'>
              <div className='h-8 bg-gray-200 rounded w-1/4 mb-4'></div>
              <div className='space-y-3'>
                <div className='h-4 bg-gray-200 rounded'></div>
                <div className='h-4 bg-gray-200 rounded w-5/6'></div>
                <div className='h-4 bg-gray-200 rounded w-4/6'></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (error) {
    if (error.isRateLimited) {
      return (
        <div className='min-h-screen bg-gray-50 py-8'>
          <div className='max-w-4xl mx-auto'>
            <div className='bg-white rounded-lg shadow-md p-6'>
              <RateLimitError
                retryAfter={error.retryAfter}
                onRetry={() => {
                  // Refetch the query when user clicks retry
                  window.location.reload();
                }}
              />
            </div>
          </div>
        </div>
      );
    }

    if (error.response?.status === 404) {
      return <NotFound />;
    }

    if (error.response?.status === 422) {
      return <UnprocessableEntity />;
    }

    return (
      <div className='min-h-screen bg-gray-50 py-8'>
        <div className='max-w-4xl mx-auto'>
          <div className='bg-white rounded-lg shadow-md p-6'>
            <h1 className='text-2xl font-bold text-red-600 mb-4'>Error</h1>
            <p className='text-gray-600'>Failed to load diving center: {getErrorMessage(error)}</p>
          </div>
        </div>
      </div>
    );
  }

  // Don't render the main content if center is not loaded, if there's an error, or if center data is invalid
  if (!center || !center.name) {
    if (!isLoading) {
      return <NotFound />;
    }
    return (
      <div className='min-h-screen bg-gray-50 py-8'>
        <div className='max-w-4xl mx-auto'>
          <div className='bg-white rounded-lg shadow-md p-6'>
            <div className='animate-pulse'>
              <div className='h-8 bg-gray-200 rounded w-1/4 mb-4'></div>
              <div className='space-y-3'>
                <div className='h-4 bg-gray-200 rounded'></div>
                <div className='h-4 bg-gray-200 rounded w-5/6'></div>
                <div className='h-4 bg-gray-200 rounded w-4/6'></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className='max-w-[95vw] xl:max-w-[1600px] mx-auto px-0 sm:px-4 lg:px-6 xl:px-8 py-3 sm:py-6 lg:py-8'>
      {center && (
        <SEO
          title={`${center.name} - ${[center.city, center.country].filter(Boolean).join(', ')}`}
          description={getMetaDescription()}
          type='place' // Or 'business.business' but 'place' works well with our component
          siteName='Divemap'
          location={{ lat: center.latitude, lon: center.longitude }}
          schema={getSchema()}
        />
      )}
      {/* Top Bar: Breadcrumbs and Actions */}
      <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3 sm:mb-4'>
        {center && (
          <div className='flex-1 min-w-0'>
            <Breadcrumbs
              items={[
                { label: 'Diving Centers', to: '/diving-centers' },
                ...(center.country
                  ? [
                      {
                        label: center.country,
                        to: `/diving-centers?country=${encodeURIComponent(center.country)}`,
                      },
                    ]
                  : []),
                ...(center.city
                  ? [
                      {
                        label: center.city,
                        to: `/diving-centers?country=${encodeURIComponent(center.country || '')}&city=${encodeURIComponent(center.city)}`,
                      },
                    ]
                  : []),
                { label: center.name },
              ]}
            />
          </div>
        )}

        {/* Action Buttons (Share, Edit) */}
        <div className='flex gap-2 flex-wrap sm:justify-end'>
          {center && (
            <ShareButton
              entityType='diving-center'
              entityData={center}
              className='inline-flex items-center px-3 py-1.5 text-xs sm:text-sm font-medium rounded-md shadow-sm'
            />
          )}
          {shouldShowEdit && (
            <Button
              as={Link}
              to={`/diving-centers/${id}/edit`}
              variant='primary'
              icon={<Edit className='h-3.5 w-3.5 sm:h-4 sm:w-4' />}
              className='px-3 py-1.5 text-xs sm:text-sm font-medium'
            >
              Edit
            </Button>
          )}
        </div>
      </div>
      <DivingCenterSummaryCard
        center={center}
        user={user}
        reviewsEnabled={reviewsEnabled}
        onBack={() => {
          const from = location.state?.from;
          if (from) {
            navigate(from);
          } else {
            navigate('/diving-centers');
          }
        }}
      />
      {/* Tab Navigation */}
      <div className='border-b border-gray-200 dark:border-slate-700 mt-3 sm:mt-4 mb-4 pb-2.5'>
        <nav className='flex flex-wrap gap-x-3 gap-y-2' aria-label='Tabs'>
          <button
            onClick={() => setActiveTab('overview')}
            className={`px-4 py-2 text-sm font-bold rounded-xl transition-all ${
              activeTab === 'overview'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-white dark:bg-slate-800 text-gray-500 dark:text-slate-400 hover:text-gray-700 dark:hover:text-slate-200 hover:bg-gray-100 dark:hover:bg-slate-700 border border-gray-200 dark:border-slate-700 shadow-sm'
            }`}
          >
            Overview
          </button>
          <button
            onClick={() => setActiveTab('trips')}
            className={`px-4 py-2 text-sm font-bold rounded-xl transition-all ${
              activeTab === 'trips'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-white dark:bg-slate-800 text-gray-500 dark:text-slate-400 hover:text-gray-700 dark:hover:text-slate-200 hover:bg-gray-100 dark:hover:bg-slate-700 border border-gray-200 dark:border-slate-700 shadow-sm'
            }`}
          >
            Upcoming Trips
          </button>
          <button
            onClick={() => setActiveTab('media')}
            className={`px-4 py-2 text-sm font-bold rounded-xl transition-all ${
              activeTab === 'media'
                ? 'bg-blue-600 text-white shadow-sm'
                : 'bg-white dark:bg-slate-800 text-gray-500 dark:text-slate-400 hover:text-gray-700 dark:hover:text-slate-200 hover:bg-gray-100 dark:hover:bg-slate-700 border border-gray-200 dark:border-slate-700 shadow-sm'
            }`}
          >
            Media
          </button>
          {shouldShowManage && (
            <Link
              to={`/diving-centers/${id}/${slug || getDivingCenterSlug(center) || 'center'}/manage`}
              className='px-4 py-2 text-sm font-bold rounded-xl transition-all bg-white dark:bg-slate-800 text-gray-500 dark:text-slate-400 hover:text-gray-700 dark:hover:text-slate-200 hover:bg-gray-100 dark:hover:bg-slate-700 border border-gray-200 dark:border-slate-700 shadow-sm flex items-center'
            >
              Management Portal
            </Link>
          )}
        </nav>
      </div>
      {/* Tab Content */}
      {activeTab === 'media' && center?.media && center.media.length > 0 && (
        <div className='space-y-4 sm:space-y-6'>
          <div className='bg-white dark:bg-slate-800 rounded-lg shadow-sm p-4 sm:p-6 border border-gray-100 dark:border-slate-700'>
            <Lightbox
              open={isLightboxOpen}
              close={() => setIsLightboxOpen(false)}
              index={lightboxIndex}
              on={{ view: ({ index }) => setLightboxIndex(index) }}
              slides={center.media.map(m => ({
                src: m.full_url || m.url,
                thumbnail: m.full_thumbnail_url || m.thumbnail_url || m.url,
              }))}
              plugins={[Captions, Download, Slideshow, Fullscreen, Thumbnails]}
              render={{ slide: ReactImage, thumbnail: ReactImage }}
              thumbnails={{ position: 'bottom' }}
            />
          </div>
        </div>
      )}
      {activeTab === 'media' && (!center?.media || center.media.length === 0) && (
        <div className='bg-white dark:bg-slate-800 rounded-lg shadow-sm p-8 text-center border border-gray-100 dark:border-slate-700'>
          <p className='text-gray-500 dark:text-slate-400'>
            No media available for this diving center.
          </p>
        </div>
      )}
      {activeTab === 'overview' && (
        <div className='space-y-4 sm:space-y-6'>
          {/* Ownership Status */}
          {center?.ownership_status && (
            <div className='bg-white dark:bg-slate-800 rounded-lg shadow-sm p-4 border border-gray-100 dark:border-slate-700'>
              <div className='flex flex-wrap items-center justify-between gap-4'>
                <div className='flex items-center space-x-2'>
                  <Crown className='h-5 w-5 text-yellow-600' />
                  <span className='text-sm font-medium text-gray-700 dark:text-slate-300'>
                    Ownership Status:
                  </span>
                  <span
                    className={`px-2 py-1 rounded-full text-xs font-medium ${
                      center.ownership_status === 'approved'
                        ? 'bg-green-100 text-green-800'
                        : center.ownership_status === 'claimed'
                          ? 'bg-yellow-100 text-yellow-800'
                          : 'bg-gray-100 text-gray-800'
                    }`}
                  >
                    {center.ownership_status === 'approved'
                      ? 'Approved Owner'
                      : center.ownership_status === 'claimed'
                        ? 'Claim Pending'
                        : 'Unclaimed'}
                  </span>
                </div>
                {user && center.ownership_status === 'unclaimed' && (
                  <button
                    onClick={() => setShowOwnershipClaim(true)}
                    className='px-3 py-1.5 text-xs bg-yellow-600 text-white rounded-md hover:bg-yellow-700 flex items-center space-x-1 shadow-sm transition-colors'
                  >
                    {' '}
                    <Crown className='h-3 w-3' />
                    <span>Claim Ownership</span>
                  </button>
                )}
              </div>
              {center.owner_username && (
                <p className='text-sm text-gray-600 dark:text-slate-400 mt-2'>
                  Owner: {center.owner_username}
                </p>
              )}
            </div>
          )}

          {/* Diving Organizations */}
          {orgLoading ? (
            <div className='border-t border-gray-100 dark:border-slate-700 pt-4'>
              <h3 className='text-lg font-semibold text-gray-900 dark:text-slate-100 mb-3 flex items-center'>
                <Award className='h-5 w-5 mr-2' />
                Associated Diving Organizations
              </h3>
              <div className='animate-pulse'>
                <div className='h-8 bg-gray-200 dark:bg-slate-700 rounded w-1/4'></div>
              </div>
            </div>
          ) : (
            organizations &&
            organizations.length > 0 && (
              <div className='border-t border-gray-100 dark:border-slate-700 pt-4'>
                <h3 className='text-lg font-semibold text-gray-900 dark:text-slate-100 mb-3 flex items-center'>
                  <Award className='h-5 w-5 mr-2' />
                  Associated Diving Organizations
                </h3>
                <div className='flex flex-wrap gap-2'>
                  {organizations
                    .filter(org => org && org.diving_organization)
                    .map(org => {
                      const orgSlug = (
                        org.diving_organization?.acronym ||
                        slugify(org.diving_organization?.name || '')
                      ).toLowerCase();
                      return (
                        <Link
                          key={org.id}
                          to={`/resources/diving-organizations/${orgSlug}`}
                          className={`flex items-center px-3 py-2 rounded-lg border hover:opacity-80 transition-opacity ${
                            org.is_primary
                              ? 'bg-blue-50 dark:bg-blue-900/40 border-blue-200 dark:border-blue-800 text-blue-800 dark:text-blue-200'
                              : 'bg-gray-50 dark:bg-slate-750 border-gray-200 dark:border-slate-700 text-gray-700 dark:text-slate-200'
                          }`}
                          title={`View ${org.diving_organization?.name || org.diving_organization?.acronym} certifications and details`}
                        >
                          <span className='font-medium'>
                            {org.diving_organization?.acronym || 'Unknown Organization'}
                          </span>
                          {org.is_primary && (
                            <span className='ml-2 px-2 py-1 text-xs bg-blue-100 dark:bg-blue-900/60 text-blue-800 dark:text-blue-200 rounded-full'>
                              Primary
                            </span>
                          )}
                        </Link>
                      );
                    })}
                </div>
              </div>
            )
          )}

          {/* Rating Section */}
          {user && reviewsEnabled && (
            <div className='border-t border-gray-100 dark:border-slate-700 pt-4'>
              <h3 className='text-lg font-semibold text-gray-900 dark:text-slate-100 mb-2'>
                Rate this diving center
              </h3>
              <div className='flex items-center space-x-2'>
                <span className='text-sm text-gray-600 dark:text-slate-400'>Your rating:</span>
                {renderStars(rating, true)}
              </div>
            </div>
          )}
        </div>
      )}
      {/* Dive Trips Tab */}
      {activeTab === 'trips' &&
        (tripsLoading ? (
          <div className='bg-white dark:bg-slate-800 rounded-lg shadow-md p-6 mb-6 border border-gray-100 dark:border-slate-700'>
            <div className='animate-pulse'>
              <div className='h-6 bg-gray-200 dark:bg-slate-700 rounded w-1/4 mb-4'></div>
              <div className='space-y-3'>
                <div className='h-20 bg-gray-200 dark:bg-slate-700 rounded'></div>
                <div className='h-20 bg-gray-200 dark:bg-slate-700 rounded'></div>
              </div>
            </div>
          </div>
        ) : trips && trips.length > 0 ? (
          <div className='bg-white dark:bg-slate-800 rounded-xl shadow-xs p-4 sm:p-5 mb-4 border border-gray-100 dark:border-slate-700'>
            <div className='flex items-center justify-between mb-3'>
              <h2 className='text-xl sm:text-2xl font-bold text-gray-900 dark:text-slate-100 flex items-center'>
                <Calendar className='h-5 w-5 mr-2 text-blue-600 dark:text-blue-400' />
                Dive Trips
              </h2>
              {user && (
                <div className='flex items-center space-x-2'>
                  <button
                    onClick={() => navigateTripsRange('prev')}
                    className='p-2 text-gray-600 dark:text-slate-300 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-slate-700 rounded-md transition-colors'
                    title='Previous 3 months'
                  >
                    <ChevronLeft className='h-5 w-5' />
                  </button>
                  <span className='text-sm text-gray-600 dark:text-slate-300 px-2'>
                    {formatDateRange()}
                  </span>
                  <button
                    onClick={() => navigateTripsRange('next')}
                    className='p-2 text-gray-600 dark:text-slate-300 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-slate-700 rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed'
                    title='Next 3 months'
                  >
                    <ChevronRight className='h-5 w-5' />
                  </button>
                </div>
              )}
            </div>
            <div className='space-y-4'>
              {(!user ? trips.slice(0, 2) : trips).map(trip => (
                <TripCard
                  key={trip.id}
                  trip={trip}
                  user={user}
                  shouldShowManage={shouldShowManage}
                  onEdit={handleEditTrip}
                  onDelete={handleDeleteTrip}
                  diveSites={diveSites}
                  additionalDiveSites={additionalDiveSites}
                  viewMode='list'
                />
              ))}
            </div>
            {!user && (
              <div className='mt-6 bg-blue-50 border border-blue-200 rounded-lg p-6'>
                <div className='flex items-center'>
                  <LogIn className='h-8 w-8 text-blue-600 mr-4' />
                  <div className='flex-1'>
                    <h3 className='text-lg font-semibold text-blue-900 mb-2'>Login Required</h3>
                    <p className='text-blue-700 mb-4'>
                      To view dive trips and discover upcoming diving adventures, please log in to
                      your account.
                    </p>
                    <div className='flex flex-col sm:flex-row space-y-3 sm:space-y-0 sm:space-x-3 mt-4'>
                      <Button
                        to='/login'
                        variant='primary'
                        size='lg'
                        icon={<LogIn className='h-4 w-4' />}
                        className='w-full sm:w-auto'
                      >
                        Login
                      </Button>
                      <Button
                        to='/register'
                        variant='secondary'
                        size='lg'
                        className='w-full sm:w-auto'
                      >
                        Register
                      </Button>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className='bg-white dark:bg-slate-800 rounded-lg shadow-md p-6 mb-6 border border-gray-100 dark:border-slate-700'>
            <div className='flex items-center justify-between mb-4'>
              <h2 className='text-2xl font-bold text-gray-900 dark:text-slate-100 flex items-center'>
                <Calendar className='h-6 w-6 mr-2 text-blue-600 dark:text-blue-400' />
                Dive Trips
              </h2>
              <div className='flex items-center space-x-2'>
                <button
                  onClick={() => navigateTripsRange('prev')}
                  className='p-2 text-gray-600 dark:text-slate-300 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-slate-700 rounded-md transition-colors'
                  title='Previous 3 months'
                >
                  <ChevronLeft className='h-5 w-5' />
                </button>
                <span className='text-sm text-gray-600 dark:text-slate-300 px-2'>
                  {formatDateRange()}
                </span>
                <button
                  onClick={() => navigateTripsRange('next')}
                  disabled={tripsDateRange.endDate >= new Date()}
                  className='p-2 text-gray-600 dark:text-slate-300 hover:text-gray-800 dark:hover:text-white hover:bg-gray-100 dark:hover:bg-slate-700 rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed'
                  title='Next 3 months'
                >
                  <ChevronRight className='h-5 w-5' />
                </button>
              </div>
            </div>
            <p className='text-gray-500 dark:text-slate-400 text-center py-4'>
              No dive trips found for this date range
            </p>
          </div>
        ))}
      {/* Comments Section */}
      {activeTab === 'overview' && reviewsEnabled && (
        <div className='bg-white dark:bg-slate-800 rounded-lg shadow-md p-6 border border-gray-100 dark:border-slate-700'>
          <h2 className='text-2xl font-bold text-gray-900 dark:text-slate-100 mb-4'>Comments</h2>
          {/* Add Comment Form */}
          {user && (
            <form onSubmit={handleSubmitComment} className='mb-6'>
              <div className='mb-4'>
                <label
                  htmlFor='new-comment'
                  className='block text-sm font-medium text-gray-700 dark:text-slate-300 mb-2'
                >
                  Add a comment
                </label>
                <textarea
                  id='new-comment'
                  value={newComment}
                  onChange={e => setNewComment(e.target.value)}
                  className='w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500'
                  rows='3'
                  placeholder='Share your experience with this diving center...'
                  required
                />
              </div>
              <button
                type='submit'
                disabled={createCommentMutation.isLoading}
                className='bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 disabled:opacity-50'
              >
                {createCommentMutation.isLoading ? 'Posting...' : 'Post Comment'}
              </button>
            </form>
          )}

          {/* Comments List */}
          {commentsLoading ? (
            <div className='flex justify-center py-4'>
              <div className='animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600'></div>
            </div>
          ) : comments?.length > 0 ? (
            <div className='space-y-4'>
              {comments.map(comment => (
                <div key={comment.id} className='border-b border-gray-200 pb-4'>
                  <div className='flex justify-between items-start mb-2'>
                    <div>
                      <div className='flex items-center space-x-2'>
                        <Link
                          to={`/users/${comment.username}`}
                          className='font-semibold text-blue-600 hover:text-blue-700 hover:underline transition-colors'
                        >
                          {comment.username}
                        </Link>
                        {(comment.user_diving_certification || comment.user_number_of_dives) && (
                          <div className='flex items-center space-x-2 text-xs'>
                            {comment.user_diving_certification && (
                              <span className='bg-blue-100 text-blue-800 px-2 py-1 rounded'>
                                {comment.user_diving_certification}
                              </span>
                            )}
                            {comment.user_number_of_dives > 0 && (
                              <span className='bg-green-100 text-green-800 px-2 py-1 rounded'>
                                {comment.user_number_of_dives} dives
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                      <span className='text-sm text-gray-500 ml-2'>
                        {formatDate(comment.created_at, {
                          day: 'numeric',
                          month: 'short',
                          year: 'numeric',
                        })}
                      </span>
                    </div>
                    {user && (user.id === comment.user_id || user.is_admin) && (
                      <div className='flex space-x-2'>
                        <button
                          onClick={() => handleEditComment(comment)}
                          className='text-sm text-blue-600 hover:text-blue-800'
                        >
                          Edit
                        </button>
                        <button
                          onClick={() => handleDeleteComment(comment.id)}
                          className='text-sm text-red-600 hover:text-red-800'
                        >
                          Delete
                        </button>
                      </div>
                    )}
                  </div>

                  {editingComment === comment.id ? (
                    <div className='mt-2'>
                      <textarea
                        value={editCommentText}
                        onChange={e => setEditCommentText(e.target.value)}
                        className='w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500'
                        rows='3'
                      />
                      <div className='mt-2 space-x-2'>
                        <button
                          onClick={handleUpdateComment}
                          disabled={updateCommentMutation.isLoading}
                          className='bg-blue-600 text-white px-3 py-1 rounded text-sm hover:bg-blue-700 disabled:opacity-50'
                        >
                          {updateCommentMutation.isLoading ? 'Updating...' : 'Update'}
                        </button>
                        <button
                          onClick={() => {
                            setEditingComment(null);
                            setEditCommentText('');
                          }}
                          className='bg-gray-500 text-white px-3 py-1 rounded text-sm hover:bg-gray-600'
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className='text-gray-700'>
                      {renderTextWithLinks(comment.comment_text, { isUGC: true, shorten: false })}
                    </p>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className='text-gray-500 text-center py-4'>
              No comments yet. Be the first to share your experience!
            </p>
          )}
        </div>
      )}
      {/* Management Tab */}
      {activeTab === 'manage' && shouldShowManage && (
        <div className='space-y-4 sm:space-y-6'>
          {/* Equipment Rental Rates Card */}
          <div className='bg-white rounded-lg shadow-md p-6 border border-gray-100'>
            <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4'>
              <div className='flex items-start gap-3.5'>
                <div className='w-11 h-11 rounded-2xl bg-blue-100 text-blue-600 flex items-center justify-center shrink-0 mt-0.5'>
                  <Coins className='h-6 w-6' />
                </div>
                <div>
                  <h2 className='text-xl font-bold text-gray-900 flex items-center gap-2'>
                    <span>Equipment Rental Rates & Package Bundling</span>
                  </h2>
                  <p className='text-sm text-gray-500 mt-1 max-w-2xl leading-relaxed'>
                    Configure itemized daily rental rates (regulators, BCDs, wetsuits, computers,
                    torches, fins) and full equipment package bundles for customer checkout and
                    dockside check-in.
                  </p>
                </div>
              </div>
              <Link
                to={`/diving-centers/${id}/${slug || getDivingCenterSlug(center) || 'center'}/gear-rental`}
                className='inline-flex items-center px-4 py-2.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm font-semibold transition-colors shrink-0 shadow-sm justify-center'
              >
                <Coins className='h-4 w-4 mr-1.5' />
                Manage Rental Pricing
              </Link>
            </div>
          </div>
          <div className='bg-white dark:bg-slate-800 rounded-lg shadow-md p-6 border border-gray-100 dark:border-slate-700'>
            <div className='flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4'>
              <h2 className='text-2xl font-bold text-gray-900 dark:text-slate-100 flex items-center'>
                <Bell className='h-6 w-6 mr-2 text-blue-600 dark:text-sky-400' />
                Broadcast Announcement
              </h2>
              <Link
                to={`/dive-trips/create?center_id=${id}`}
                className='inline-flex items-center px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700 text-sm font-medium transition-colors w-full sm:w-auto justify-center shadow-sm'
              >
                <Plus className='h-4 w-4 mr-2' />
                Create New Trip
              </Link>
            </div>
            <p className='text-gray-600 dark:text-slate-400 mb-6'>
              Send a custom text message to all your followers. It will appear in their Business
              Inbox and they will receive a push notification.
            </p>

            <form onSubmit={handleBroadcastSubmit} className='space-y-4'>
              <div>
                <label
                  htmlFor='broadcast-message'
                  className='block text-sm font-medium text-gray-700 dark:text-slate-300 mb-1'
                >
                  Message
                </label>
                <textarea
                  id='broadcast-message'
                  value={broadcastMessage}
                  onChange={e => setBroadcastMessage(e.target.value)}
                  className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 min-h-[120px]'
                  placeholder='Type your announcement here...'
                  required
                  maxLength={2000}
                />
                <div className='flex justify-between mt-1 text-xs text-gray-500 dark:text-slate-400'>
                  <span>Keep it relevant to your followers.</span>
                  <span>{broadcastMessage.length}/2000</span>
                </div>
              </div>
              <div className='flex justify-end'>
                <Button
                  type='submit'
                  disabled={broadcastTextMutation.isLoading || !broadcastMessage.trim()}
                  variant='secondary'
                  icon={<MessageSquare className='h-4 w-4' />}
                >
                  {broadcastTextMutation.isLoading ? 'Sending...' : 'Send Broadcast'}
                </Button>
              </div>
            </form>
          </div>
          <div className='bg-white dark:bg-slate-800 rounded-lg shadow-md p-6 border border-gray-100 dark:border-slate-700'>
            <div className='flex justify-between items-center mb-4'>
              <h2 className='text-xl font-bold text-gray-900 dark:text-slate-100 flex items-center gap-2'>
                <Users className='h-5 w-5 text-blue-600 dark:text-sky-400' />
                <span>Followers & Managers</span>
              </h2>
              <div className='bg-blue-50 dark:bg-blue-900/40 text-blue-700 dark:text-sky-300 px-3 py-1 rounded-full text-sm font-semibold'>
                {center?.follower_count || 0} Follower{center?.follower_count !== 1 ? 's' : ''}
              </div>
            </div>

            {/* Manager administration tools inside card */}
            {isOwner || isAdmin || isModerator ? (
              <div className='mt-6 border-t border-gray-100 dark:border-slate-700 pt-6'>
                <h3 className='text-md font-bold text-gray-800 dark:text-slate-100 mb-2 flex items-center gap-2'>
                  <span>Team Management</span>
                </h3>
                <p className='text-sm text-gray-500 dark:text-slate-400 mb-6 leading-relaxed'>
                  As the owner, you can authorize other registered users to help manage this diving
                  center profile. Authorized managers can create and edit dive trips, reply to
                  messages, and update announcement broadcasts.
                </p>

                {/* Add Manager Form */}
                <form
                  onSubmit={e => {
                    e.preventDefault();
                    if (!managerUsername.trim()) return;
                    addManagerMutation.mutate(managerUsername.trim());
                  }}
                  className='flex flex-wrap sm:flex-nowrap gap-3 mb-6'
                >
                  <input
                    type='text'
                    placeholder='Enter username of the user to add as manager...'
                    value={managerUsername}
                    onChange={e => setManagerUsername(e.target.value)}
                    className='w-full px-4 py-2 text-sm border border-gray-200 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded-xl focus:outline-none focus:ring-2 focus:ring-blue-500/20'
                  />
                  <button
                    type='submit'
                    disabled={addManagerMutation.isLoading}
                    className='inline-flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white font-bold text-sm px-5 py-2.5 rounded-xl transition-all shadow-sm shrink-0'
                  >
                    <UserPlus className='h-4 w-4' />
                    <span>{addManagerMutation.isLoading ? 'Adding...' : 'Add Manager'}</span>
                  </button>
                </form>

                {/* Managers List */}
                {managers.length === 0 ? (
                  <div className='text-center py-6 border border-dashed border-gray-200 dark:border-slate-700 rounded-xl bg-gray-50/50 dark:bg-slate-900/40'>
                    <p className='text-sm text-gray-400 dark:text-slate-500 font-medium'>
                      No authorized managers added yet.
                    </p>
                  </div>
                ) : (
                  <div className='divide-y divide-gray-100 dark:divide-slate-700 border border-gray-100 dark:border-slate-700 rounded-xl overflow-hidden'>
                    {managers.map(manager => (
                      <div
                        key={manager.user_id}
                        className='flex items-center justify-between p-4 bg-white dark:bg-slate-800 hover:bg-gray-50/50 dark:hover:bg-slate-700/50 transition-colors'
                      >
                        <div className='flex items-center gap-3'>
                          <Avatar src={manager.avatar_url} alt={manager.username} size='md' />
                          <div>
                            <p className='text-sm font-bold text-gray-900 dark:text-slate-100'>
                              {manager.username}
                            </p>
                            {manager.name && (
                              <p className='text-xs text-gray-500 dark:text-slate-400'>
                                {manager.name}
                              </p>
                            )}
                          </div>
                        </div>
                        <button
                          type='button'
                          onClick={() => {
                            if (
                              window.confirm(
                                `Are you sure you want to revoke manager access for ${manager.username}?`
                              )
                            ) {
                              removeManagerMutation.mutate(manager.user_id);
                            }
                          }}
                          className='p-2 text-gray-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/40 rounded-xl transition-colors'
                          title='Revoke access'
                        >
                          <Trash2 className='h-4 w-4' />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <p className='text-gray-500 dark:text-slate-400 italic mt-4'>
                Roster is private to the owner and staff administrators.
              </p>
            )}
          </div>{' '}
        </div>
      )}
      {/* Ownership Claim Modal */}{' '}
      <Modal
        isOpen={showOwnershipClaim}
        onClose={() => setShowOwnershipClaim(false)}
        title='Claim Ownership'
        className='max-w-md w-full mx-4'
      >
        <form onSubmit={handleOwnershipClaim}>
          <div className='mb-4'>
            <label
              htmlFor='ownership-reason'
              className='block text-sm font-medium text-gray-700 dark:text-slate-300 mb-2'
            >
              Reason for Claim *
            </label>
            <textarea
              id='ownership-reason'
              value={ownershipReason}
              onChange={e => setOwnershipReason(e.target.value)}
              className='w-full px-3 py-2 border border-gray-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-gray-900 dark:text-slate-100 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500'
              rows='4'
              placeholder='Please explain how to verify that you are the owner of this diving center. Provide email/telephone contact details if necessary...'
              required
            />
          </div>
          <div className='flex items-center space-x-2 mb-4'>
            <AlertCircle className='h-5 w-5 text-yellow-600' />
            <p className='text-sm text-gray-600 dark:text-slate-300'>
              Your claim will be reviewed by administrators. You&apos;ll be notified once a decision
              is made.
            </p>
          </div>
          <div className='flex justify-end space-x-3'>
            <button
              type='button'
              onClick={() => setShowOwnershipClaim(false)}
              className='px-4 py-2 border border-gray-300 dark:border-slate-600 text-gray-700 dark:text-slate-200 rounded-md hover:bg-gray-50 dark:hover:bg-slate-700'
            >
              Cancel
            </button>
            <button
              type='submit'
              disabled={ownershipClaimMutation.isLoading}
              className='px-4 py-2 bg-yellow-600 text-white rounded-md hover:bg-yellow-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center space-x-2'
            >
              {ownershipClaimMutation.isLoading ? (
                <div className='animate-spin rounded-full h-4 w-4 border-b-2 border-white'></div>
              ) : (
                <Crown className='h-4 w-4' />
              )}
              <span>Submit Claim</span>
            </button>
          </div>
        </form>
      </Modal>
      {/* Edit Trip Modal */}
      {editingTrip && (
        <TripFormModal
          isOpen={isEditTripModalOpen}
          onClose={() => {
            setIsEditTripModalOpen(false);
            setEditingTrip(null);
          }}
          onSubmit={data => handleUpdateTrip(editingTrip.id, data)}
          trip={editingTrip}
          divingCenterId={parseInt(id)}
          isSubmitting={updateTripMutation.isLoading}
          diveSites={diveSites}
          divingCenters={divingCenters}
          additionalDiveSites={additionalDiveSites}
        />
      )}
    </div>
  );
};

export default DivingCenterDetail;
