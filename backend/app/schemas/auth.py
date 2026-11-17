from pydantic import BaseModel, Field


class PasswordResetRequest(BaseModel):
    """Request to initiate password reset."""

    email_or_username: str = Field(
        ..., min_length=1, max_length=255, description="Email or username"
    )


class PasswordResetConfirm(BaseModel):
    """Request to complete password reset."""

    token: str = Field(..., min_length=1, description="Password reset token")
    new_password: str = Field(..., min_length=8, max_length=128)


class GoogleProviderConfig(BaseModel):
    enabled: bool
    client_id: str | None = None
    mobile_client_id: str | None = None


class FacebookProviderConfig(BaseModel):
    enabled: bool
    app_id: str | None = None


class AppleProviderConfig(BaseModel):
    enabled: bool
    client_id: str | None = None


class AuthConfigResponse(BaseModel):
    google: GoogleProviderConfig
    facebook: FacebookProviderConfig
    apple: AppleProviderConfig | None = None


class AppleLoginRequest(BaseModel):
    identity_token: str = Field(..., description="Apple ID token (JWT) from client")
    user: dict | None = Field(
        None, description="Optional user details sent on initial login"
    )


class AppleLinkRequest(BaseModel):
    identity_token: str = Field(..., description="Apple ID token (JWT) from client")
