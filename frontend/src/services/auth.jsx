import api from '../api';

/**
 * Authentication Service
 * Handles all authentication-related API calls
 */

/**
 * Log in a user
 * @param {string} username
 * @param {string} password
 * @param {string} [turnstileToken] - Optional Turnstile token
 * @returns {Promise<Object>} Response data containing access_token
 */
export const login = async (username, password, turnstileToken) => {
  const requestData = {
    username,
    password,
  };

  if (turnstileToken) {
    requestData.turnstile_token = turnstileToken;
  }

  const response = await api.post('/api/v1/auth/login', requestData);
  return response.data;
};

/**
 * Register a new user
 * @param {string} username
 * @param {string} email
 * @param {string} password
 * @param {string} [turnstileToken] - Optional Turnstile token
 * @returns {Promise<Object>} Response data
 */
export const register = async (username, email, password, turnstileToken) => {
  const requestData = {
    username,
    email,
    password,
  };

  if (turnstileToken) {
    requestData.turnstile_token = turnstileToken;
  }

  const response = await api.post('/api/v1/auth/register', requestData);
  return response.data;
};

/**
 * Log in or register with Google
 * @param {string} token - Google ID token
 * @returns {Promise<Object>} Response data containing access_token
 */
export const googleLogin = async token => {
  const response = await api.post('/api/v1/auth/google-login', {
    token,
  });
  return response.data;
};

/**
 * Log in or register with Apple
 * @param {string} identityToken - Apple identity token (JWT)
 * @param {Object} [user] - Optional user details returned on first authorization
 * @returns {Promise<Object>} Response data containing access_token
 */
export const appleLogin = async (identityToken, user = null) => {
  const response = await api.post('/api/v1/auth/apple-login', {
    identity_token: identityToken,
    user,
  });
  return response.data;
};

/**
 * Get authentication configuration indicating enabled third-party providers
 * @returns {Promise<{google: {enabled: boolean, client_id?: string}, facebook: {enabled: boolean, app_id?: string}}>}
 */
export const getAuthConfig = async () => {
  const response = await api.get('/api/v1/auth/config');
  return response.data;
};

/**
 * Log in or register with Facebook
 * @param {string} token - Facebook access token
 * @returns {Promise<Object>} Response data containing access_token
 */
export const facebookLogin = async token => {
  const response = await api.post('/api/v1/auth/facebook-login', {
    token,
  });
  return response.data;
};

/**
 * Link Facebook account to current user
 * @param {string} token - Facebook access token
 * @returns {Promise<Object>} Updated user profile
 */
export const linkFacebook = async token => {
  const response = await api.post('/api/v1/users/me/facebook/link', {
    token,
  });
  return response.data;
};

/**
 * Unlink Facebook account from current user
 * @returns {Promise<Object>} Updated user profile
 */
export const unlinkFacebook = async () => {
  const response = await api.delete('/api/v1/users/me/facebook/unlink');
  return response.data;
};

/**
 * Link Apple account to current user
 * @param {string} identityToken - Apple identity token (JWT)
 * @returns {Promise<Object>} Updated user profile
 */
export const linkApple = async identityToken => {
  const response = await api.post('/api/v1/users/me/apple/link', {
    identity_token: identityToken,
  });
  return response.data;
};

/**
 * Unlink Apple account from current user
 * @returns {Promise<Object>} Updated user profile
 */
export const unlinkApple = async () => {
  const response = await api.delete('/api/v1/users/me/apple/unlink');
  return response.data;
};

/**
 * Log out the current user
 * @returns {Promise<Object>} Response data
 */
export const logout = async () => {
  const response = await api.post('/api/v1/auth/logout');
  return response.data;
};

/**
 * Get the current user's profile
 * @returns {Promise<Object>} Response data containing user profile
 */
export const getCurrentUser = async () => {
  const response = await api.get('/api/v1/auth/me');
  return response.data;
};

/**
 * Refresh the access token
 * Note: This endpoint expects the refresh token to be in an HTTP-only cookie
 * @returns {Promise<Object>} Response data containing new access_token
 */
export const refreshAccessToken = async () => {
  const response = await api.post(
    '/api/v1/auth/refresh',
    {},
    {
      withCredentials: true,
    }
  );
  return response.data;
};

/**
 * Request a password reset
 * @param {string} emailOrUsername
 * @returns {Promise<Object>} Response data
 */
export const forgotPassword = async emailOrUsername => {
  const response = await api.post('/api/v1/auth/forgot-password', {
    email_or_username: emailOrUsername,
  });
  return response.data;
};

/**
 * Verify a password reset token
 * @param {string} token
 * @returns {Promise<Object>} Response data
 */
export const verifyResetToken = async token => {
  const response = await api.get(`/api/v1/auth/verify-reset-token?token=${token}`);
  return response.data;
};

/**
 * Reset password
 * @param {string} token
 * @param {string} newPassword
 * @returns {Promise<Object>} Response data
 */
export const resetPassword = async (token, newPassword) => {
  const response = await api.post('/api/v1/auth/reset-password', {
    token,
    new_password: newPassword,
  });
  return response.data;
};
