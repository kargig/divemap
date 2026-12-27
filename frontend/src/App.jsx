import { Capacitor } from '@capacitor/core';
import { SplashScreen } from '@capacitor/splash-screen';
import { ConfigProvider, theme as antdTheme } from 'antd';
import { X } from 'lucide-react';
import PropTypes from 'prop-types';
import { Suspense, lazy, useEffect } from 'react';
import { Toaster, ToastBar, toast } from 'react-hot-toast';
import { QueryClient, QueryClientProvider } from 'react-query';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';

import CapacitorBackButtonHandler from './components/CapacitorBackButtonHandler';
import ChatWidget from './components/Chat/ChatWidget';
import CookieConsentBanner from './components/CookieConsentBanner';
import EmailVerificationBanner from './components/EmailVerificationBanner';
import Navbar from './components/Navbar';
import PromoBannerManager from './components/PromoBannerManager';
import PWAUpdater from './components/PWAUpdater';
import ReportIssueButton from './components/ReportIssueButton';
import ScrollToTop from './components/ScrollToTop';
import { SessionManager } from './components/SessionManager';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import { NotificationProvider } from './contexts/NotificationContext';
import { ThemeProvider, useTheme } from './contexts/ThemeContext';
import { openExternalUrl } from './utils/inAppBrowser';

// Lazy load pages
const AdminLayout = lazy(() => import('./components/AdminLayout'));
const About = lazy(() => import('./pages/About'));
const Admin = lazy(() => import('./pages/Admin'));
const AdminDives = lazy(() => import('./pages/AdminDives'));
const AdminDiveSiteAliases = lazy(() => import('./pages/AdminDiveSiteAliases'));
const AdminDiveSites = lazy(() => import('./pages/AdminDiveSites'));
const AdminEditRequests = lazy(() => import('./pages/AdminEditRequests'));
const AdminDiveRoutes = lazy(() => import('./pages/AdminDiveRoutes'));
const AdminDivingCenters = lazy(() => import('./pages/AdminDivingCenters'));
const AdminDivingOrganizationCertifications = lazy(
  () => import('./pages/AdminDivingOrganizationCertifications')
);
const AdminCertificationEditRequests = lazy(() => import('./pages/AdminCertificationEditRequests'));
const AdminDivingOrganizations = lazy(() => import('./pages/AdminDivingOrganizations'));
const AdminGeneralStatistics = lazy(() => import('./pages/AdminGeneralStatistics'));
const AdminGrowthVisualizations = lazy(() => import('./pages/AdminGrowthVisualizations'));
const AdminNewsletters = lazy(() => import('./pages/AdminNewsletters'));
const AdminNotificationPreferences = lazy(() => import('./pages/AdminNotificationPreferences'));
const AdminOwnershipRequests = lazy(() => import('./pages/AdminOwnershipRequests'));
const AdminRecentActivity = lazy(() => import('./pages/AdminRecentActivity'));
const AdminSystemMetrics = lazy(() => import('./pages/AdminSystemMetrics'));
const AdminTags = lazy(() => import('./pages/AdminTags'));
const AdminUsers = lazy(() => import('./pages/AdminUsers'));
const AdminApiKeys = lazy(() => import('./pages/AdminApiKeys'));
const AdminAuditLogs = lazy(() => import('./pages/AdminAuditLogs'));
const AdminChatFeedback = lazy(() => import('./pages/AdminChatFeedback'));
const AdminChatHistory = lazy(() => import('./pages/AdminChatHistory'));
const AdminMessaging = lazy(() => import('./pages/AdminMessaging'));
const AIChatHistory = lazy(() => import('./pages/AIChatHistory'));
const AIChatHistoryDetail = lazy(() => import('./pages/AIChatHistoryDetail'));
const API = lazy(() => import('./pages/API'));
const Changelog = lazy(() => import('./pages/Changelog'));
const CheckYourEmail = lazy(() => import('./pages/CheckYourEmail'));
const CreateDive = lazy(() => import('./pages/CreateDive'));
const CreateDiveSite = lazy(() => import('./pages/CreateDiveSite'));
const CreateDivingCenter = lazy(() => import('./pages/CreateDivingCenter'));
const CreateTrip = lazy(() => import('./pages/CreateTrip'));
const DiveDetail = lazy(() => import('./pages/DiveDetail'));
const DiveRouteDrawing = lazy(() => import('./pages/DiveRouteDrawing'));
const DiveRoutes = lazy(() => import('./pages/DiveRoutes'));
const DiveProfileFullView = lazy(() => import('./pages/DiveProfileFullView'));
const DiveSocialShare = lazy(() => import('./pages/DiveSocialShare'));
const Dives = lazy(() => import('./pages/Dives'));
const DiveSiteMap = lazy(() => import('./pages/DiveSiteMap'));
const DiveSitePathGate = lazy(() => import('./components/DiveSitePathGate'));
const DiveSites = lazy(() => import('./pages/DiveSites'));
const DiveTrips = lazy(() => import('./pages/DiveTrips'));
const DivingCenterDetail = lazy(() => import('./pages/DivingCenterDetail'));
const DivingCenters = lazy(() => import('./pages/DivingCenters'));
const DivingOrganizationsPage = lazy(() => import('./pages/DivingOrganizationsPage'));
const DivingOrganizationPage = lazy(() => import('./pages/DivingOrganizationPage'));
const CertificationDetailsPage = lazy(() => import('./pages/CertificationDetailsPage'));
const CertificationEditPage = lazy(() => import('./pages/CertificationEditPage'));
const CertificationComparePage = lazy(() => import('./pages/CertificationComparePage'));
const DivingTagsPage = lazy(() => import('./pages/DivingTagsPage'));
const EditDive = lazy(() => import('./pages/EditDive'));
const EditDiveSite = lazy(() => import('./pages/EditDiveSite'));
const EditDivingCenter = lazy(() => import('./pages/EditDivingCenter'));
const Help = lazy(() => import('./pages/Help'));
const Home = lazy(() => import('./pages/Home'));
const IndependentMapView = lazy(() => import('./pages/IndependentMapView'));
const Leaderboard = lazy(() => import('./pages/LeaderboardPage'));
const Login = lazy(() => import('./pages/Login'));
const ForgotPassword = lazy(() => import('./pages/ForgotPassword'));
const ResetPassword = lazy(() => import('./pages/ResetPassword'));
const NotificationPreferencesPage = lazy(() => import('./pages/NotificationPreferences'));
const Notifications = lazy(() => import('./pages/Notifications'));
const Privacy = lazy(() => import('./pages/Privacy'));
const Profile = lazy(() => import('./pages/Profile'));
const DiverGearProfilesPage = lazy(() => import('./pages/DiverGearProfilesPage'));
const DiverMedicalProfilePage = lazy(() => import('./pages/DiverMedicalProfilePage'));
const UserBookingsPage = lazy(() => import('./pages/UserBookingsPage'));
const DivingCenterManagePage = lazy(() => import('./pages/DivingCenterManagePage'));
const BookingWizard = lazy(() => import('./components/booking/BookingWizard'));
const BookingVoucherPage = lazy(() => import('./pages/BookingVoucherPage'));
const GuestBookingClaimPage = lazy(() => import('./pages/GuestBookingClaimPage'));
const TripOperationsDashboard = lazy(() => import('./components/booking/TripOperationsDashboard'));
const TripParticipantDetailsPage = lazy(() => import('./pages/TripParticipantDetailsPage'));
const CenterRentalPricingPage = lazy(() => import('./pages/CenterRentalPricingPage'));
const MyComments = lazy(() => import('./pages/MyComments'));
const MyRatings = lazy(() => import('./pages/MyRatings'));
const Buddies = lazy(() => import('./pages/Buddies'));
const PersonalAccessTokens = lazy(() => import('./pages/PersonalAccessTokens'));
const Register = lazy(() => import('./pages/Register'));
const Messages = lazy(() => import('./pages/Messages'));
const Resubscribe = lazy(() => import('./pages/Resubscribe'));
const RouteDetail = lazy(() => import('./pages/RouteDetail'));
const Terms = lazy(() => import('./pages/Terms'));
const Tools = lazy(() => import('./pages/Tools'));
const TripDetail = lazy(() => import('./pages/TripDetail'));
const Unsubscribe = lazy(() => import('./pages/Unsubscribe'));
const UserProfile = lazy(() => import('./pages/UserProfile'));
const UserAnalytics = lazy(() => import('./pages/UserAnalytics'));
const UserListDetail = lazy(() => import('./pages/UserListDetail'));
const VerifyEmail = lazy(() => import('./pages/VerifyEmail'));
const NotFound = lazy(() => import('./pages/NotFound'));

// Redirect component for external links
const ExternalRedirect = ({ url }) => {
  window.location.replace(url);
  return <LoadingFallback />;
};

ExternalRedirect.propTypes = {
  url: PropTypes.string.isRequired,
};

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

// Loading Fallback
const LoadingFallback = () => (
  <div className='flex justify-center items-center h-screen'>Loading...</div>
);

// Protected route component
const ProtectedRoute = ({ children, requireAdmin = false }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return <LoadingFallback />;
  }

  if (!user) {
    return <Navigate to='/login' replace />;
  }

  if (requireAdmin && !user.is_admin) {
    return <Navigate to='/' replace />;
  }

  return children;
};

ProtectedRoute.propTypes = {
  children: PropTypes.node.isRequired,
  requireAdmin: PropTypes.bool,
};

// Protected route for admin/moderator or owner
const ProtectedEditRoute = ({ children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return <LoadingFallback />;
  }

  if (!user) {
    return <Navigate to='/login' replace />;
  }

  // Allow admin, moderator, or owners (ownership will be checked in the component)
  if (!user.is_admin && !user.is_moderator) {
    // For non-admin/non-moderator users, we'll let them through
    // The individual components will check ownership
    return children;
  }

  return children;
};

ProtectedEditRoute.propTypes = {
  children: PropTypes.node.isRequired,
};

// Protected route for trip creation (admin, moderator, or diving center owners)
const ProtectedTripCreationRoute = ({ children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return <LoadingFallback />;
  }

  if (!user) {
    return <Navigate to='/login' replace />;
  }

  // Allow admin, moderator, or owners (ownership check will be done in component)
  // The component will verify ownership status
  return children;
};

ProtectedTripCreationRoute.propTypes = {
  children: PropTypes.node.isRequired,
};

function AppContent() {
  const location = useLocation();
  const isAdminPath = location.pathname.startsWith('/admin');
  const { resolvedTheme } = useTheme();

  // Prefer an early hide once JS hydrates; launchAutoHide remains the offline safety net
  useEffect(() => {
    if (Capacitor.isNativePlatform()) {
      SplashScreen.hide({ fadeDuration: 300 }).catch(() => {});
    }
  }, []);

  // Intercept cross-origin http(s) links on native to open in SFSafariViewController / Custom Tabs
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) return;

    const handleGlobalClick = e => {
      const anchor = e.target.closest('a');
      if (!anchor || !anchor.href || anchor.hasAttribute('download')) return;

      let url;
      try {
        url = new URL(anchor.href, window.location.href);
      } catch {
        return;
      }

      if (url.protocol !== 'http:' && url.protocol !== 'https:') return;
      if (url.origin === window.location.origin) return;

      e.preventDefault();
      openExternalUrl(url.href);
    };

    document.addEventListener('click', handleGlobalClick, { capture: true });
    return () => document.removeEventListener('click', handleGlobalClick, { capture: true });
  }, []);

  return (
    <div className='min-h-screen bg-gray-50 dark:bg-slate-900 transition-colors duration-200'>
      <CapacitorBackButtonHandler />
      <PWAUpdater />
      <Navbar />
      <SessionManager />
      <main
        className={`${isAdminPath ? 'w-full max-w-none px-0' : 'container mx-auto px-4 sm:px-6 lg:px-8'} py-4 sm:py-8 pt-16`}
      >
        <EmailVerificationBanner />
        <PromoBannerManager />
        <Suspense fallback={<LoadingFallback />}>
          <Routes>
            <Route path='/' element={<Home />} />
            <Route path='/about' element={<About />} />
            <Route path='/resources/tags' element={<DivingTagsPage />} />
            <Route path='/resources/diving-organizations' element={<DivingOrganizationsPage />} />
            <Route
              path='/resources/diving-organizations/:orgSlug'
              element={<DivingOrganizationPage />}
            />
            <Route
              path='/resources/diving-organizations/:orgSlug/certifications/:certSlug'
              element={<CertificationDetailsPage />}
            />
            <Route
              path='/resources/diving-organizations/:orgSlug/certifications/:certSlug/edit'
              element={<CertificationEditPage />}
            />
            <Route
              path='/resources/certifications/compare'
              element={<CertificationComparePage />}
            />
            <Route
              path='/resources/tools'
              element={<Navigate to='/resources/tools/mod' replace />}
            />
            <Route path='/resources/tools/:toolId' element={<Tools />} />
            <Route path='/api-docs' element={<API />} />
            <Route path='/changelog' element={<Changelog />} />
            <Route path='/help' element={<Help />} />
            <Route path='/help/:section' element={<Help />} />
            <Route path='/terms' element={<Terms />} />
            <Route path='/privacy' element={<Privacy />} />
            <Route path='/login' element={<Login />} />
            <Route path='/forgot-password' element={<ForgotPassword />} />
            <Route path='/reset-password' element={<ResetPassword />} />
            <Route path='/register' element={<Register />} />
            <Route
              path='/messages'
              element={
                <ProtectedRoute>
                  <Messages />
                </ProtectedRoute>
              }
            />
            <Route
              path='/ai-chat-history'
              element={
                <ProtectedRoute>
                  <AIChatHistory />
                </ProtectedRoute>
              }
            />
            <Route
              path='/ai-chat-history/:id'
              element={
                <ProtectedRoute>
                  <AIChatHistoryDetail />
                </ProtectedRoute>
              }
            />
            <Route
              path='/notifications'
              element={
                <ProtectedRoute>
                  <Notifications />
                </ProtectedRoute>
              }
            />
            <Route
              path='/notification-preferences'
              element={
                <ProtectedRoute>
                  <NotificationPreferencesPage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/personal-access-tokens'
              element={
                <ProtectedRoute>
                  <PersonalAccessTokens />
                </ProtectedRoute>
              }
            />
            <Route
              path='/profile/pats'
              element={<Navigate to='/personal-access-tokens' replace />}
            />
            <Route
              path='/buddies'
              element={
                <ProtectedRoute>
                  <Buddies />
                </ProtectedRoute>
              }
            />
            <Route path='/profile' element={<Navigate to='/profile/stats' replace />} />
            <Route
              path='/profile/bookings'
              element={
                <ProtectedRoute>
                  <UserBookingsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/profile/gear'
              element={
                <ProtectedRoute>
                  <DiverGearProfilesPage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/profile/medical'
              element={
                <ProtectedRoute>
                  <DiverMedicalProfilePage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/profile/comments'
              element={
                <ProtectedRoute>
                  <MyComments />
                </ProtectedRoute>
              }
            />
            <Route
              path='/profile/ratings'
              element={
                <ProtectedRoute>
                  <MyRatings />
                </ProtectedRoute>
              }
            />
            <Route
              path='/profile/:tab'
              element={
                <ProtectedRoute>
                  <Profile />
                </ProtectedRoute>
              }
            />
            <Route path='/book/:slotId' element={<BookingWizard />} />
            <Route path='/bookings/:uuid/voucher' element={<BookingVoucherPage />} />
            <Route path='/bookings/:uuid/claim/:claimToken' element={<GuestBookingClaimPage />} />
            <Route
              path='/manage/centers/:centerId/trips/:tripId'
              element={
                <ProtectedRoute>
                  <TripOperationsDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path='/manage/centers/:centerId/trips/:tripId/:tab'
              element={
                <ProtectedRoute>
                  <TripOperationsDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path='/manage/centers/:centerId/trips/:tripId/participants/:participantId'
              element={
                <ProtectedRoute>
                  <TripParticipantDetailsPage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/manage/centers/:centerId/rental-pricing'
              element={
                <ProtectedRoute>
                  <CenterRentalPricingPage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/manage/centers/:id'
              element={
                <ProtectedRoute>
                  <DivingCenterManagePage />
                </ProtectedRoute>
              }
            />
            <Route path='/users/:username/analytics' element={<UserAnalytics />} />
            <Route path='/users/:username/lists/:id/:slug' element={<UserListDetail />} />
            <Route path='/users/:username/lists/:id' element={<UserListDetail />} />
            <Route path='/users/:username' element={<UserProfile />} />
            <Route path='/users/:username/:tab' element={<UserProfile />} />
            {/* Backward compatibility routes */}
            <Route
              path='/profile/notifications'
              element={<Navigate to='/notification-preferences' replace />}
            />
            <Route
              path='/notifications/preferences'
              element={<Navigate to='/notification-preferences' replace />}
            />
            <Route path='/check-email' element={<Navigate to='/check-your-email' replace />} />
            <Route path='/verify-email' element={<VerifyEmail />} />
            <Route path='/check-your-email' element={<CheckYourEmail />} />
            <Route path='/resubscribe' element={<Resubscribe />} />
            <Route path='/unsubscribe' element={<Unsubscribe />} />
            <Route
              path='/android'
              element={
                <ExternalRedirect url='https://play.google.com/store/apps/details?id=gr.divemap.twa&hl=en&pli=1' />
              }
            />
            <Route path='/dives' element={<Dives />} />
            <Route
              path='/dives/create'
              element={
                <ProtectedRoute>
                  <CreateDive />
                </ProtectedRoute>
              }
            />
            <Route path='/dives/:id' element={<DiveDetail />} />
            <Route path='/dives/:id/:slug' element={<DiveDetail />} />
            <Route path='/dives/:id/:slug/profile-full' element={<DiveProfileFullView />} />
            <Route path='/dives/:id/:slug/social-share' element={<DiveSocialShare />} />
            <Route
              path='/dives/:id/edit'
              element={
                <ProtectedRoute>
                  <EditDive />
                </ProtectedRoute>
              }
            />
            <Route path='/dive-sites' element={<DiveSites />} />
            <Route
              path='/dive-sites/create'
              element={
                <ProtectedRoute>
                  <CreateDiveSite />
                </ProtectedRoute>
              }
            />
            <Route
              path='/dive-sites/:id/edit'
              element={
                <ProtectedRoute>
                  <EditDiveSite />
                </ProtectedRoute>
              }
            />
            <Route path='/dive-sites/:id/map' element={<DiveSiteMap />} />
            {/* Numeric id → detail; country/region slug → geo hub (DiveSitePathGate) */}
            <Route path='/dive-sites/:id' element={<DiveSitePathGate />} />
            <Route path='/dive-sites/:id/:slug' element={<DiveSitePathGate />} />
            <Route path='/diving-centers' element={<DivingCenters />} />
            <Route
              path='/diving-centers/create'
              element={
                <ProtectedRoute>
                  <CreateDivingCenter />
                </ProtectedRoute>
              }
            />
            <Route
              path='/diving-centers/:id/:slug/manage'
              element={
                <ProtectedRoute>
                  <DivingCenterManagePage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/diving-centers/:id/manage'
              element={
                <ProtectedRoute>
                  <DivingCenterManagePage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/diving-centers/:id/:slug/gear-rental'
              element={
                <ProtectedRoute>
                  <CenterRentalPricingPage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/diving-centers/:id/gear-rental'
              element={
                <ProtectedRoute>
                  <CenterRentalPricingPage />
                </ProtectedRoute>
              }
            />
            <Route
              path='/diving-centers/:id/edit'
              element={
                <ProtectedRoute>
                  <EditDivingCenter />
                </ProtectedRoute>
              }
            />
            <Route path='/diving-centers/:id' element={<DivingCenterDetail />} />
            <Route path='/diving-centers/:id/:slug' element={<DivingCenterDetail />} />
            <Route path='/dive-routes' element={<DiveRoutes />} />
            <Route path='/dive-routes/:id' element={<RouteDetail />} />
            <Route path='/dive-routes/:id/:slug' element={<RouteDetail />} />
            {/* Backward compatibility for old nested routes */}
            <Route path='/dive-sites/:diveSiteId/route/:id' element={<RouteDetail />} />
            <Route path='/dive-sites/:diveSiteId/route/:id/:slug' element={<RouteDetail />} />
            <Route
              path='/dive-sites/:diveSiteId/dive-route'
              element={
                <ProtectedRoute>
                  <DiveRouteDrawing />
                </ProtectedRoute>
              }
            />
            <Route
              path='/dive-routes/:id/draw'
              element={
                <ProtectedRoute>
                  <DiveRouteDrawing />
                </ProtectedRoute>
              }
            />
            <Route path='/map' element={<IndependentMapView />} />
            <Route path='/leaderboard' element={<Leaderboard />} />
            {/* Admin Routes */}
            <Route path='/admin' element={<AdminLayout />}>
              <Route index element={<Admin />} />
              <Route path='users' element={<AdminUsers />} />
              <Route path='recent-activity' element={<AdminRecentActivity />} />
              <Route path='audit-logs' element={<AdminAuditLogs />} />
              <Route path='system-metrics' element={<AdminSystemMetrics />} />
              <Route path='general-statistics' element={<AdminGeneralStatistics />} />
              <Route path='growth-visualizations' element={<AdminGrowthVisualizations />} />
              <Route path='dive-sites' element={<AdminDiveSites />} />
              <Route path='pending-edits' element={<AdminEditRequests />} />
              <Route
                path='dive-sites/edit-requests'
                element={<Navigate to='/admin/pending-edits?tab=dive-sites' replace />}
              />
              <Route
                path='certifications/edit-requests'
                element={<Navigate to='/admin/pending-edits?tab=certifications' replace />}
              />
              <Route path='diving-centers' element={<AdminDivingCenters />} />
              <Route path='dives' element={<AdminDives />} />
              <Route path='dive-routes' element={<AdminDiveRoutes />} />
              <Route path='diving-organizations' element={<AdminDivingOrganizations />} />
              <Route
                path='diving-organizations/:id/certifications'
                element={<AdminDivingOrganizationCertifications />}
              />
              <Route path='tags' element={<AdminTags />} />
              <Route path='newsletters' element={<AdminNewsletters />} />
              <Route path='messaging' element={<AdminMessaging />} />
              <Route path='chat-history' element={<AdminChatHistory />} />
              <Route path='chat-feedback' element={<AdminChatFeedback />} />
              <Route path='notification-preferences' element={<AdminNotificationPreferences />} />
              <Route path='ownership-requests' element={<AdminOwnershipRequests />} />
              <Route path='dive-sites/:id/aliases' element={<AdminDiveSiteAliases />} />
              <Route path='api-keys' element={<AdminApiKeys />} />
            </Route>
            <Route path='/dive-trips' element={<DiveTrips />} />
            <Route
              path='/dive-trips/create'
              element={
                <ProtectedTripCreationRoute>
                  <CreateTrip />
                </ProtectedTripCreationRoute>
              }
            />
            <Route path='/dive-trips/:id' element={<TripDetail />} />
            <Route path='/dive-trips/:id/:slug' element={<TripDetail />} />
            {/* Map backward compatibility */}
            <Route path='/map/dives' element={<Navigate to='/map' replace />} />
            <Route path='/map/dive-sites' element={<Navigate to='/map' replace />} />
            <Route path='/map/diving-centers' element={<Navigate to='/map' replace />} />
            <Route path='/index.html' element={<Navigate to='/' replace />} />
            <Route path='/index.htm' element={<Navigate to='/' replace />} />
            <Route path='*' element={<NotFound />} />
          </Routes>
        </Suspense>
        <ReportIssueButton />
        <ChatWidget />
        <CookieConsentBanner />
      </main>
      <Toaster
        position='top-right'
        toastOptions={{
          duration: 3000, // Set to 3s for a balance of readability and speed
          style: {
            marginTop: '4rem', // Add top margin to appear below navbar
            zIndex: 9999, // Ensure it's above other elements but below navbar dropdown
            background: resolvedTheme === 'dark' ? '#1e293b' : '#ffffff',
            color: resolvedTheme === 'dark' ? '#f1f5f9' : '#0f172a',
            border: resolvedTheme === 'dark' ? '1px solid #334155' : '1px solid #e2e8f0',
          },
        }}
      >
        {t => (
          <ToastBar toast={t}>
            {({ icon, message }) => (
              <>
                {icon}
                {message}
                {t.type !== 'loading' && (
                  <button
                    onClick={() => toast.dismiss(t.id)}
                    className='ml-2 hover:bg-black/5 dark:hover:bg-white/10 rounded-full p-0.5 transition-colors focus:outline-none'
                    aria-label='Close'
                  >
                    <X size={14} />
                  </button>
                )}
              </>
            )}
          </ToastBar>
        )}
      </Toaster>
    </div>
  );
}

function ThemedApp() {
  const { resolvedTheme } = useTheme();

  return (
    <ConfigProvider
      theme={{
        algorithm: resolvedTheme === 'dark' ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
        token: {
          colorPrimary: '#0072B2',
          fontFamily: '"DM Sans", system-ui, sans-serif',
          colorBgBase: resolvedTheme === 'dark' ? '#0f172a' : '#ffffff',
          colorBgContainer: resolvedTheme === 'dark' ? '#1e293b' : '#ffffff',
          colorBorder: resolvedTheme === 'dark' ? '#334155' : '#e2e8f0',
        },
      }}
    >
      <Router>
        <ScrollToTop />
        <AppContent />
      </Router>
    </ConfigProvider>
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <NotificationProvider>
          <ThemeProvider>
            <ThemedApp />
          </ThemeProvider>
        </NotificationProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
