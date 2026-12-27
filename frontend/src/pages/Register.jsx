import { Eye, EyeOff } from 'lucide-react';
import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useForm, FormProvider } from 'react-hook-form';
import toast from 'react-hot-toast';
import { useNavigate, Link } from 'react-router-dom';
import { z } from 'zod';

import api, { healthCheck } from '../api';
import { FormField } from '../components/forms/FormField';
import Logo from '../components/Logo';
import SEO from '../components/SEO';
import Turnstile from '../components/Turnstile';
import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { useAuthConfig } from '../hooks/useAuthConfig';
import appleAuth from '../utils/appleAuth';
import { facebookAuth } from '../utils/facebookAuth';
import { commonSchemas, createResolver, getErrorMessage } from '../utils/formHelpers';
import googleAuth from '../utils/googleAuth';
import { isTurnstileEnabled, getTurnstileConfig } from '../utils/turnstileConfig';

// Zod schema for registration form with password matching
const registerSchema = z
  .object({
    username: commonSchemas.username,
    email: commonSchemas.email,
    password: commonSchemas.password(),
    confirmPassword: z.string().min(1, 'Please confirm your password'),
  })
  .refine(data => data.password === data.confirmPassword, {
    message: "Passwords don't match",
    path: ['confirmPassword'],
  });

const Register = () => {
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [facebookLoading, setFacebookLoading] = useState(false);
  const [appleLoading, setAppleLoading] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState(null);
  const [turnstileError, setTurnstileError] = useState(false);
  const [isBackendReady, setIsBackendReady] = useState(false);

  const {
    register: authRegister,
    loginWithGoogle,
    loginWithFacebook,
    loginWithApple,
    user,
  } = useAuth();
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === 'dark';
  const { data: authConfig } = useAuthConfig();
  const navigate = useNavigate();

  const fbAppId = authConfig?.facebook?.app_id || import.meta.env.VITE_FACEBOOK_APP_ID;
  const isFacebookEnabled = Boolean(
    authConfig?.facebook?.enabled && fbAppId && fbAppId !== 'undefined'
  );

  const googleClientId = authConfig?.google?.client_id || import.meta.env.VITE_GOOGLE_CLIENT_ID;
  const isGoogleEnabled = Boolean(
    authConfig ? authConfig.google?.enabled : googleClientId && googleClientId !== 'undefined'
  );

  const appleClientId = authConfig?.apple?.client_id;
  const isAppleEnabled = appleAuth.isAvailable(authConfig);

  const methods = useForm({
    resolver: createResolver(registerSchema),
    defaultValues: {
      username: '',
      email: '',
      password: '',
      confirmPassword: '',
    },
  });

  const {
    register,
    handleSubmit,
    formState: { errors },
    watch,
    setValue,
  } = methods;

  // Watch email for navigation after registration
  const email = watch('email');

  // Memoize Turnstile configuration to prevent infinite re-renders
  const turnstileConfig = useMemo(() => {
    const config = getTurnstileConfig();
    return {
      isEnabled: config.isEnabled,
      siteKey: config.siteKey,
    };
  }, []);

  const handleGoogleSuccess = useCallback(
    async credential => {
      setGoogleLoading(true);
      try {
        const success = await loginWithGoogle(credential);
        if (success) {
          toast.success(
            'Google registration successful! Your account is now active and ready to use.'
          );
          navigate('/');
        }
      } catch (error) {
      } finally {
        setGoogleLoading(false);
      }
    },
    [loginWithGoogle, navigate]
  );

  const handleGoogleError = useCallback(_error => {
    toast.error('Google Sign-In failed. Please try again.');
    setGoogleLoading(false);
  }, []);

  const handleFacebookRegister = useCallback(async () => {
    setFacebookLoading(true);
    try {
      const token = await facebookAuth.signIn(fbAppId);
      const success = await loginWithFacebook(token);
      if (success) {
        toast.success(
          'Facebook registration successful! Your account is now active and ready to use.',
          { duration: 6000 }
        );
        navigate('/', { replace: true });
      }
    } catch (error) {
      console.error('Facebook registration failed:', error);
    } finally {
      setFacebookLoading(false);
    }
  }, [loginWithFacebook, navigate, fbAppId]);

  const handleAppleRegister = useCallback(async () => {
    try {
      setAppleLoading(true);
      const redirectURI = `${window.location.origin}/register`;
      const { identityToken, user: appleUser } = await appleAuth.signIn(appleClientId, redirectURI);
      const success = await loginWithApple(identityToken, appleUser);
      if (success) {
        toast.success(
          'Apple registration successful! Your account is now active and ready to use.',
          { duration: 6000 }
        );
        navigate('/', { replace: true });
      }
    } catch (error) {
      if (error?.message !== 'Canceled' && error?.error !== 'canceled') {
        console.error('Apple registration failed:', error);
        toast.error('Apple registration failed. Please try again.');
      }
    } finally {
      setAppleLoading(false);
    }
  }, [appleClientId, loginWithApple, navigate]);

  const handleTurnstileVerify = token => {
    setTurnstileToken(token);
    setTurnstileError(false);
    // Update form value for validation (though Turnstile is handled separately)
    setValue('turnstile_token', token, { shouldValidate: false });
  };

  const handleTurnstileExpire = () => {
    setTurnstileToken(null);
  };

  const handleTurnstileError = () => {
    setTurnstileToken(null);
    setTurnstileError(true);
  };

  useEffect(() => {
    // Warm up the backend and wait for it to be ready
    let mounted = true;
    const waitForBackend = async () => {
      // Try up to 10 times (approx 30-60s depending on timeouts)
      for (let i = 0; i < 10; i++) {
        const result = await healthCheck();
        if (!mounted) return;
        if (result) {
          setIsBackendReady(true);
          return;
        }
        // Wait 1s before retry
        await new Promise(resolve => setTimeout(resolve, 1000));
        if (!mounted) return;
      }
      // Failsafe: enable buttons anyway if backend is stubbornly unreachable
      if (mounted) setIsBackendReady(true);
    };

    waitForBackend();

    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    // Initialize Google Sign-In button only if client ID is configured and enabled
    const initializeGoogleSignIn = async () => {
      if (!isGoogleEnabled || !googleClientId) {
        return;
      }

      try {
        await googleAuth.initializeSignInButton(
          'google-signup-button',
          handleGoogleSuccess,
          handleGoogleError,
          isDark
        );
      } catch (error) {}
    };

    initializeGoogleSignIn();
  }, [handleGoogleSuccess, handleGoogleError, isGoogleEnabled, googleClientId, isDark]);

  const onSubmit = async data => {
    // Only require Turnstile verification if it's enabled
    if (turnstileConfig.isEnabled && !turnstileToken) {
      setTurnstileError(true);
      toast.error('Please complete the verification');
      return;
    }

    setLoading(true);

    try {
      const success = await authRegister(data.username, data.email, data.password, turnstileToken);
      if (success) {
        // Check if user was logged in by checking auth context user state
        // If user object exists, they were logged in (email verification not required)
        // If no user object, email verification is required
        setTimeout(() => {
          if (user) {
            // User is logged in (email verification not required) - go to home
            navigate('/');
          } else {
            // Email verification required - redirect to check email page with email
            navigate('/check-email', { state: { email: data.email } });
          }
        }, 200); // Small delay to allow auth context to update
      }
    } catch (error) {
      // Handle error
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <SEO
        title='Create a Divemap Account | Join the Diving Community'
        description='Register for Divemap to start logging your scuba dives, discovering new dive sites, and planning trips with other divers.'
      />
      <div className='min-h-screen flex items-center justify-center bg-gray-50 dark:bg-slate-900 py-12 px-4 sm:px-6 lg:px-8'>
        <div className='max-w-md w-full space-y-8'>
          <div>
            <div className='mx-auto flex items-center justify-center'>
              <Logo size='large' showText={false} />
            </div>
            <h2 className='mt-6 text-center text-3xl font-extrabold text-gray-900 dark:text-slate-100'>
              Create your account
            </h2>
            <p className='mt-2 text-center text-sm text-gray-600 dark:text-slate-400'>
              Or{' '}
              <Link
                to='/login'
                className='font-medium text-divemap-blue dark:text-sky-400 hover:opacity-80'
              >
                sign in to your existing account
              </Link>
            </p>
          </div>
          <FormProvider {...methods}>
            <form className='mt-8 space-y-6' onSubmit={handleSubmit(onSubmit)}>
              {/* Social Sign-In/Up Options */}
              {(isGoogleEnabled || isFacebookEnabled || isAppleEnabled) && (
                <div
                  className={`w-full max-w-[400px] mx-auto space-y-3 transition-opacity duration-200 ${
                    !isBackendReady ? 'opacity-50 pointer-events-none' : ''
                  }`}
                >
                  {isGoogleEnabled && (
                    <div
                      id='google-signup-button'
                      className='w-full flex justify-center'
                      style={{ minHeight: '40px' }}
                    ></div>
                  )}
                  {googleLoading && (
                    <div className='mt-2 text-center text-sm text-gray-600 dark:text-slate-400'>
                      Creating account with Google... (Account will be immediately active)
                    </div>
                  )}

                  {isFacebookEnabled && (
                    <div className='w-full flex justify-center'>
                      <button
                        type='button'
                        onClick={handleFacebookRegister}
                        disabled={!isBackendReady || facebookLoading}
                        className='w-full max-w-[400px] h-[40px] flex items-center justify-center gap-3 px-4 border border-transparent rounded-[4px] shadow-sm text-sm font-medium text-white bg-[#1877F2] hover:bg-[#166FE5] focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-[#1877F2] transition-colors'
                      >
                        <svg className='w-5 h-5 fill-current shrink-0' viewBox='0 0 24 24'>
                          <path d='M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z' />
                        </svg>
                        <span>{facebookLoading ? 'Connecting...' : 'Continue with Facebook'}</span>
                      </button>
                    </div>
                  )}

                  {isAppleEnabled && (
                    <div className='w-full flex justify-center'>
                      <button
                        type='button'
                        onClick={handleAppleRegister}
                        disabled={!isBackendReady || appleLoading}
                        className='w-full max-w-[400px] h-[40px] flex items-center justify-center gap-3 px-4 border border-black dark:border-white rounded-[4px] shadow-sm text-sm font-medium text-white bg-black dark:bg-white dark:text-black hover:opacity-90 transition-opacity'
                      >
                        <svg className='w-4 h-4 fill-current shrink-0' viewBox='0 0 170 170'>
                          <path d='M150.37 130.25c-2.45 5.66-5.35 10.87-8.71 15.66-4.58 6.53-8.33 11.05-11.22 13.56-4.48 4.12-9.28 6.23-14.42 6.35-3.69 0-8.14-1.05-13.32-3.18-5.19-2.12-9.97-3.17-14.34-3.17-4.58 0-9.49 1.05-14.75 3.17-5.26 2.13-9.5 3.24-12.74 3.35-4.35.13-9.16-1.9-14.42-6.08-3.7-3.05-7.62-7.85-11.77-14.42-6-9.5-10.75-20.37-14.26-32.61-3.51-12.24-5.27-23.77-5.27-34.6 0-14.36 3.6-26.33 10.8-35.91 7.2-9.58 16.32-14.45 27.36-14.61 5.35 0 11.23 1.45 17.65 4.35 6.42 2.9 10.42 4.41 12.01 4.54 1.45 0 5.65-1.57 12.61-4.71 6.96-3.14 12.87-4.58 17.73-4.33 13.36.63 24.16 5.56 32.4 14.79-11.66 7.08-17.37 16.85-17.13 29.31.25 9.75 4.16 17.89 11.73 24.42 7.57 6.53 16.38 10.23 26.43 11.1-2.45 7.42-5.35 14.77-8.71 22.04zM119.22 31.84c0-7.39 2.66-14.34 7.98-20.85 5.32-6.51 11.83-10.49 19.53-11.95 1.09 7.74-1.42 14.93-7.53 21.57-6.11 6.64-12.75 10.38-19.98 11.23z' />
                        </svg>
                        <span>{appleLoading ? 'Connecting...' : 'Sign up with Apple'}</span>
                      </button>
                    </div>
                  )}

                  <div className='relative flex items-center justify-center mt-4 mb-2'>
                    <div className='absolute inset-0 flex items-center'>
                      <div className='w-full border-t border-gray-300 dark:border-slate-700' />
                    </div>
                    <div className='relative flex justify-center text-sm'>
                      <span className='px-2 bg-gray-50 dark:bg-slate-900 text-gray-500 dark:text-slate-400'>
                        Or register with credentials
                      </span>
                    </div>
                  </div>
                </div>
              )}

              <div className='space-y-4'>
                <FormField name='username' label='Username'>
                  {({ register, name }) => (
                    <input
                      id={name}
                      type='text'
                      className={`mt-1 appearance-none relative block w-full px-3 py-2 border placeholder-gray-500 dark:placeholder-slate-500 text-gray-900 dark:text-slate-100 bg-white dark:bg-slate-800 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm ${
                        errors.username ? 'border-red-500' : 'border-gray-300 dark:border-slate-600'
                      }`}
                      placeholder='Enter your username'
                      {...register(name)}
                    />
                  )}
                </FormField>

                <FormField name='email' label='Email'>
                  {({ register, name }) => (
                    <input
                      id={name}
                      type='email'
                      className={`mt-1 appearance-none relative block w-full px-3 py-2 border placeholder-gray-500 dark:placeholder-slate-500 text-gray-900 dark:text-slate-100 bg-white dark:bg-slate-800 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm ${
                        errors.email ? 'border-red-500' : 'border-gray-300 dark:border-slate-600'
                      }`}
                      placeholder='Enter your email'
                      {...register(name)}
                    />
                  )}
                </FormField>

                <FormField name='password' label='Password'>
                  {({ register, name }) => (
                    <div className='relative'>
                      <input
                        id={name}
                        type={showPassword ? 'text' : 'password'}
                        className={`mt-1 appearance-none relative block w-full px-3 py-2 pr-10 border placeholder-gray-500 dark:placeholder-slate-500 text-gray-900 dark:text-slate-100 bg-white dark:bg-slate-800 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm ${
                          errors.password
                            ? 'border-red-500'
                            : 'border-gray-300 dark:border-slate-600'
                        }`}
                        placeholder='Enter your password'
                        {...register(name)}
                      />
                      <button
                        type='button'
                        className='absolute inset-y-0 right-0 pr-3 flex items-center'
                        onClick={() => setShowPassword(!showPassword)}
                      >
                        {showPassword ? (
                          <EyeOff className='h-5 w-5 text-gray-400 dark:text-slate-400' />
                        ) : (
                          <Eye className='h-5 w-5 text-gray-400 dark:text-slate-400' />
                        )}
                      </button>
                    </div>
                  )}
                </FormField>

                <FormField name='confirmPassword' label='Confirm Password'>
                  {({ register, name }) => (
                    <div className='relative'>
                      <input
                        id={name}
                        type={showConfirmPassword ? 'text' : 'password'}
                        className={`mt-1 appearance-none relative block w-full px-3 py-2 pr-10 border placeholder-gray-500 dark:placeholder-slate-500 text-gray-900 dark:text-slate-100 bg-white dark:bg-slate-800 rounded-md focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm ${
                          errors.confirmPassword
                            ? 'border-red-500'
                            : 'border-gray-300 dark:border-slate-600'
                        }`}
                        placeholder='Confirm your password'
                        {...register(name)}
                      />
                      <button
                        type='button'
                        className='absolute inset-y-0 right-0 pr-3 flex items-center'
                        onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                      >
                        {showConfirmPassword ? (
                          <EyeOff className='h-5 w-5 text-gray-400 dark:text-slate-400' />
                        ) : (
                          <Eye className='h-5 w-5 text-gray-400 dark:text-slate-400' />
                        )}
                      </button>
                    </div>
                  )}
                </FormField>
              </div>

              {/* Turnstile Widget */}
              {turnstileConfig.isEnabled && turnstileConfig.siteKey && (
                <div className='space-y-2'>
                  <Turnstile
                    siteKey={turnstileConfig.siteKey}
                    onVerify={handleTurnstileVerify}
                    onExpire={handleTurnstileExpire}
                    onError={handleTurnstileError}
                    theme='auto'
                    size='normal'
                    className='flex justify-center'
                  />
                  {turnstileError && (
                    <p className='text-sm text-red-600 text-center'>
                      Verification failed. Please try again.
                    </p>
                  )}
                </div>
              )}

              <p className='text-xs text-gray-500 dark:text-slate-400 text-center leading-relaxed'>
                By creating an account, you agree to our{' '}
                <Link
                  to='/terms'
                  className='font-medium text-divemap-blue dark:text-sky-400 hover:opacity-80'
                >
                  Terms of Service
                </Link>
                . Content you contribute is published openly: structured data (sites, centers,
                routes, dive logs, lists, and trips) under{' '}
                <a
                  href='https://opendatacommons.org/licenses/odbl/1-0/'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='font-medium text-divemap-blue dark:text-sky-400 hover:opacity-80'
                >
                  ODbL 1.0
                </a>
                , and descriptions, comments, and photos under{' '}
                <a
                  href='https://creativecommons.org/licenses/by-sa/4.0/'
                  target='_blank'
                  rel='noopener noreferrer'
                  className='font-medium text-divemap-blue dark:text-sky-400 hover:opacity-80'
                >
                  CC BY-SA 4.0
                </a>
                .
              </p>

              <div>
                <button
                  type='submit'
                  disabled={loading || !isBackendReady}
                  className='group relative w-full flex justify-center py-2 px-4 border border-transparent text-sm font-medium rounded-md text-white bg-divemap-blue hover:opacity-90 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-divemap-sky disabled:opacity-50 disabled:cursor-not-allowed'
                >
                  {loading
                    ? 'Creating account...'
                    : !isBackendReady
                      ? 'Connecting to server...'
                      : 'Create account'}
                </button>
              </div>

              <div className='bg-blue-50 dark:bg-slate-800 border border-blue-200 dark:border-slate-700 rounded-md p-4'>
                <div className='flex'>
                  <div className='flex-shrink-0'>
                    <svg className='h-5 w-5 text-blue-400' viewBox='0 0 20 20' fill='currentColor'>
                      <path
                        fillRule='evenodd'
                        d='M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z'
                        clipRule='evenodd'
                      />
                    </svg>
                  </div>
                  <div className='ml-3'>
                    <h3 className='text-sm font-medium text-blue-800 dark:text-sky-300'>
                      Account Activation
                    </h3>
                    <div className='mt-2 text-sm text-blue-700 dark:text-slate-300'>
                      <p className='mb-2'>
                        <strong>Google Sign-In:</strong> Your account will be automatically
                        activated and ready to use immediately.
                      </p>
                      <p>
                        <strong>Username/Password:</strong> New accounts require admin approval
                        before you can access all features. You&apos;ll be notified once your
                        account is approved.
                      </p>
                    </div>
                  </div>
                </div>
              </div>

              <div className='text-center'>
                <p className='text-sm text-gray-600 dark:text-slate-400'>
                  Already have an account?{' '}
                  <Link
                    to='/login'
                    className='font-medium text-divemap-blue dark:text-sky-400 hover:opacity-80'
                  >
                    Sign in here
                  </Link>
                </p>
              </div>
            </form>
          </FormProvider>
        </div>
      </div>
    </>
  );
};

export default Register;
