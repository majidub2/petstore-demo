"""
Configuration settings for PetStore backend
"""
import os
from enum import Enum
from pydantic_settings import BaseSettings

class Environment(str, Enum):
    DEVELOPMENT = "development"
    PRODUCTION = "production"

class DatabaseType(str, Enum):
    JSON = "json"
    DYNAMODB = "dynamodb"

class VectorStore(str, Enum):
    SIMPLE = "simple"
    FAISS = "faiss"
    CHROMADB = "chromadb"
    NEMO = "nemo"

class Settings(BaseSettings):
    # Environment
    ENV: Environment = Environment(os.getenv("ENV", "development"))
    
    # Server Configuration
    BACKEND_PORT: int = int(os.getenv("BACKEND_PORT", "8003"))
    FRONTEND_PORT: int = int(os.getenv("FRONTEND_PORT", "3000"))
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    
    # Database Selection
    DATABASE_TYPE: DatabaseType = DatabaseType("dynamodb")
    
    # JSON Database (fallback)
    PRODUCTS_JSON_PATH: str = os.getenv(
        "PRODUCTS_JSON_PATH",
        "../data/products.json"
    )
    
    # AWS Configuration
    AWS_REGION: str = "eu-west-2"
    
    # DynamoDB Tables
    DYNAMODB_PRODUCTS_TABLE: str = "EnrichedPetProducts"
    DYNAMODB_ORDERS_TABLE: str = os.getenv(
        "DYNAMODB_ORDERS_TABLE",
        "PetStore_Orders"
    )
    DYNAMODB_ENDPOINT: str | None = os.getenv("DYNAMODB_ENDPOINT")
    
    # Vector Store Selection
    VECTOR_STORE: VectorStore = VectorStore(os.getenv("VECTOR_STORE", "simple"))
    
    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
