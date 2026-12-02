"""
Application configuration management.

This module uses Pydantic Settings to manage environment variables
and application configuration with validation and type safety.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache
from typing import Optional


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    All settings are loaded from .env file or environment variables.
    Validation is performed automatically by Pydantic.
    """

    # Database Configuration
    DATABASE_URL: str

    # JWT Configuration
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 days

    # ── LLM providers (free-first; see app/services/llm_client.py) ──────────
    # Free tiers: Gemini (aistudio.google.com/apikey), Groq (console.groq.com),
    # OpenRouter ":free" models (openrouter.ai/keys). Set at least one.
    GEMINI_API_KEY: Optional[str] = None
    GEMINI_MODEL: str = "gemini-2.5-flash"
    GEMINI_LONG_MODEL: Optional[str] = None          # defaults to GEMINI_MODEL
    GEMINI_REASONING_EFFORT: Optional[str] = "none"  # stops thinking tokens truncating output
    GROQ_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"            # llama-3.3-70b was retired
    GROQ_LONG_MODEL: Optional[str] = None
    GROQ_REASONING_EFFORT: Optional[str] = "low"       # keeps reasoning tokens small
    OPENROUTER_API_KEY: Optional[str] = None
    OPENROUTER_MODEL: str = "deepseek/deepseek-chat-v3.1:free"
    OPENROUTER_LONG_MODEL: Optional[str] = None
    LLM_PROVIDER_ORDER: str = "gemini,groq,openrouter"
    LLM_LONG_PROVIDER_ORDER: Optional[str] = "gemini,groq,openrouter"  # blog posts
    LLM_TIMEOUT_SECONDS: float = 120.0
    # Paid Anthropic is only used if every free provider fails
    LLM_ALLOW_PAID_FALLBACK: bool = True

    # Claude AI Configuration (optional — paid fallback only)
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL: str = "claude-haiku-4-5-20251001"
    ANTHROPIC_LONG_MODEL: str = "claude-haiku-4-5-20251001"

    # Razorpay Configuration (India)
    RAZORPAY_KEY_ID: str
    RAZORPAY_KEY_SECRET: str
    RAZORPAY_WEBHOOK_SECRET: str

    # Dodo Payments Configuration (International)
    DODO_API_KEY: Optional[str] = None
    DODO_WEBHOOK_SECRET: Optional[str] = None
    DODO_ENVIRONMENT: str = "test_mode"  # "test_mode" or "live_mode"

    # Google OAuth Configuration
    GOOGLE_CLIENT_ID: Optional[str] = None

    # Application Settings
    ENVIRONMENT: str = "development"
    FRONTEND_URL: str = "http://localhost:3000"

    # Redis Configuration
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_MAX_CONNECTIONS: int = 50
    REDIS_SOCKET_TIMEOUT: int = 5
    REDIS_SOCKET_CONNECT_TIMEOUT: int = 5
    REDIS_RETRY_ON_TIMEOUT: bool = True
    REDIS_HEALTH_CHECK_INTERVAL: int = 30

    # Subscription Limits (India)
    FREE_RESUME_LIMIT: int = 1
    FREE_ATS_ANALYSIS_LIMIT: int = 2
    STARTER_RESUME_LIMIT: int = 5
    STARTER_ATS_ANALYSIS_LIMIT: int = 10
    PRO_RESUME_LIMIT: int = 999
    PRO_ATS_ANALYSIS_LIMIT: int = 999

    # Subscription Limits (International - more generous for higher pricing)
    INTL_FREE_RESUME_LIMIT: int = 5
    INTL_FREE_ATS_ANALYSIS_LIMIT: int = 5
    INTL_STARTER_RESUME_LIMIT: int = 15
    INTL_STARTER_ATS_ANALYSIS_LIMIT: int = 15
    # Pro is same for both regions (unlimited)

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_PER_MINUTE: int = 60  # Global default (user-based)
    RATE_LIMIT_PER_HOUR: int = 1000

    # Authentication rate limits (per IP)
    AUTH_RATE_LIMIT_PER_MINUTE: int = 15  # Allow typos and corrections
    AUTH_RATE_LIMIT_PER_HOUR: int = 50    # Prevent abuse while allowing legitimate use

    # AI endpoint rate limits (per user)
    AI_RATE_LIMIT_PER_MINUTE: int = 10
    AI_RATE_LIMIT_PER_HOUR: int = 50

    # Public endpoint rate limits (per IP)
    PUBLIC_RATE_LIMIT_PER_MINUTE: int = 30

    # Cache Configuration
    CACHE_ENABLED: bool = True
    CACHE_DEFAULT_TTL: int = 300  # 5 minutes
    CACHE_PRICING_TTL: int = 3600  # 1 hour
    CACHE_SUBSCRIPTION_TTL: int = 300  # 5 minutes
    CACHE_RESUME_TTL: int = 600  # 10 minutes
    CACHE_AI_RESPONSE_TTL: int = 3600  # 1 hour

    # AI Assist Quotas (daily limits)
    FREE_AI_ASSIST_LIMIT: int = 10
    STARTER_AI_ASSIST_LIMIT: int = 50
    PRO_AI_ASSIST_LIMIT: int = 999

    # Email Configuration - Resend HTTP API (Recommended)
    RESEND_API_KEY: Optional[str] = None
    RESEND_FROM_EMAIL: str = "onboarding@resend.dev"
    RESEND_FROM_NAME: str = "Resume Builder"
    EMAIL_ENABLED: bool = True

    # Cron Job Secret
    CRON_SECRET: Optional[str] = None

    # Adzuna Jobs API (https://developer.adzuna.com — free tier: 250 calls/day)
    ADZUNA_APP_ID: Optional[str] = None
    ADZUNA_APP_KEY: Optional[str] = None

    # Blog Automation
    BLOG_POSTS_PER_RUN: int = 1            # how many posts the cron generates per run
    # Publish only on these UTC weekdays (cron still fires daily). Mass daily AI
    # posts on a young domain triggered "Crawled - currently not indexed".
    BLOG_PUBLISH_WEEKDAYS: str = "mon,thu"
    INDEXNOW_API_KEY: Optional[str] = None  # get from Bing Webmaster Tools
    SITE_URL: str = "https://resumebuilder.pulsestack.in"

    # Google Search Console Indexing API
    # Paste the full service account JSON as a single-line string in Railway env vars
    GOOGLE_INDEXING_SERVICE_ACCOUNT_JSON: Optional[str] = None

    # Legacy SMTP Configuration (Backward compatibility)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM_EMAIL: str = "noreply@resumebuilder.com"
    SMTP_FROM_NAME: str = "Resume Builder"

    class Config:
        """Pydantic configuration."""
        env_file = ".env"
        case_sensitive = True

    def is_production(self) -> bool:
        """
        Check if application is running in production.

        Returns:
            bool: True if ENVIRONMENT is 'production'
        """
        return self.ENVIRONMENT.lower() == "production"

    def is_development(self) -> bool:
        """
        Check if application is running in development.

        Returns:
            bool: True if ENVIRONMENT is 'development'
        """
        return self.ENVIRONMENT.lower() == "development"

    def get_resume_limit(self, subscription_type: str, region: str = "IN") -> int:
        """
        Get resume creation limit for a subscription type and region.

        Args:
            subscription_type: Subscription type (free, starter, pro)
            region: User region ("IN" for India, "INTL" for international)

        Returns:
            int: Resume creation limit
        """
        sub_type = subscription_type.lower()

        # International users get higher limits (except Pro which is unlimited)
        if region == "INTL" and sub_type != "pro":
            limits = {
                "free": self.INTL_FREE_RESUME_LIMIT,
                "starter": self.INTL_STARTER_RESUME_LIMIT,
                "pro": self.PRO_RESUME_LIMIT,
            }
        else:
            limits = {
                "free": self.FREE_RESUME_LIMIT,
                "starter": self.STARTER_RESUME_LIMIT,
                "pro": self.PRO_RESUME_LIMIT,
            }
        return limits.get(sub_type, self.FREE_RESUME_LIMIT)

    def get_ats_limit(self, subscription_type: str, region: str = "IN") -> int:
        """
        Get ATS analysis limit for a subscription type and region.

        Args:
            subscription_type: Subscription type (free, starter, pro)
            region: User region ("IN" for India, "INTL" for international)

        Returns:
            int: ATS analysis limit
        """
        sub_type = subscription_type.lower()

        # International users get higher limits (except Pro which is unlimited)
        if region == "INTL" and sub_type != "pro":
            limits = {
                "free": self.INTL_FREE_ATS_ANALYSIS_LIMIT,
                "starter": self.INTL_STARTER_ATS_ANALYSIS_LIMIT,
                "pro": self.PRO_ATS_ANALYSIS_LIMIT,
            }
        else:
            limits = {
                "free": self.FREE_ATS_ANALYSIS_LIMIT,
                "starter": self.STARTER_ATS_ANALYSIS_LIMIT,
                "pro": self.PRO_ATS_ANALYSIS_LIMIT,
            }
        return limits.get(sub_type, self.FREE_ATS_ANALYSIS_LIMIT)

    def get_ai_assist_limit(self, subscription_type: str) -> int:
        """
        Get AI assist daily limit for a subscription type.

        Args:
            subscription_type: Subscription type (free, starter, pro)

        Returns:
            int: AI assist daily limit
        """
        limits = {
            "free": self.FREE_AI_ASSIST_LIMIT,
            "starter": self.STARTER_AI_ASSIST_LIMIT,
            "pro": self.PRO_AI_ASSIST_LIMIT,
        }
        return limits.get(subscription_type.lower(), self.FREE_AI_ASSIST_LIMIT)

    def get_limit_config(self, region: str = "IN") -> dict:
        """
        Get all subscription limits as a dictionary for a specific region.

        Args:
            region: User region ("IN" for India, "INTL" for international)

        Returns:
            dict: Dictionary with all subscription limits
        """
        if region == "INTL":
            return {
                "FREE_RESUME_LIMIT": self.INTL_FREE_RESUME_LIMIT,
                "FREE_ATS_ANALYSIS_LIMIT": self.INTL_FREE_ATS_ANALYSIS_LIMIT,
                "STARTER_RESUME_LIMIT": self.INTL_STARTER_RESUME_LIMIT,
                "STARTER_ATS_ANALYSIS_LIMIT": self.INTL_STARTER_ATS_ANALYSIS_LIMIT,
                "PRO_RESUME_LIMIT": self.PRO_RESUME_LIMIT,
                "PRO_ATS_ANALYSIS_LIMIT": self.PRO_ATS_ANALYSIS_LIMIT,
            }
        return {
            "FREE_RESUME_LIMIT": self.FREE_RESUME_LIMIT,
            "FREE_ATS_ANALYSIS_LIMIT": self.FREE_ATS_ANALYSIS_LIMIT,
            "STARTER_RESUME_LIMIT": self.STARTER_RESUME_LIMIT,
            "STARTER_ATS_ANALYSIS_LIMIT": self.STARTER_ATS_ANALYSIS_LIMIT,
            "PRO_RESUME_LIMIT": self.PRO_RESUME_LIMIT,
            "PRO_ATS_ANALYSIS_LIMIT": self.PRO_ATS_ANALYSIS_LIMIT,
        }


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached application settings.

    Using lru_cache ensures settings are loaded only once
    and reused across the application.

    Returns:
        Settings: Application settings instance
    """
    return Settings()
