"""Configuration settings for Suraksha."""

import os
from typing import Optional
from pydantic import BaseSettings


class Settings(BaseSettings):
    """Application settings."""
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_key: str = "dev-key"
    
    # Database Configuration
    database_url: str = "postgresql://user:password@localhost:5432/suraksha"
    
    # Redis Configuration
    redis_url: str = "redis://localhost:6379"
    
    # OPA Configuration
    opa_url: str = "http://localhost:8181"
    
    # Slack Configuration
    slack_bot_token: Optional[str] = None
    slack_signing_secret: Optional[str] = None
    
    # Logging Configuration
    log_level: str = "INFO"
    
    # Risk Scoring Configuration
    default_risk_threshold: float = 0.5
    approval_timeout_seconds: int = 300
    
    # Rate Limiting
    default_rate_limit: str = "100/hour"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
