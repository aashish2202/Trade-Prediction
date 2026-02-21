"""
Main Application Module
Entry point for the Trading Engine API using FastAPI.
"""

import logging
import logging.config
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import os
from datetime import datetime

from config import AppConfig, APIConfig
from db.database import DatabaseManager
from api.routes import router

# Configure logging
LOG_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'detailed': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        },
        'simple': {
            'format': '%(levelname)s - %(message)s'
        }
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'level': AppConfig.LOG_LEVEL,
            'formatter': 'simple',
            'stream': 'ext://sys.stdout'
        },
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'level': AppConfig.LOG_LEVEL,
            'formatter': 'detailed',
            'filename': os.path.join(AppConfig.LOG_DIR, 'trading_engine.log'),
            'maxBytes': 10485760,  # 10MB
            'backupCount': 5
        }
    },
    'root': {
        'level': AppConfig.LOG_LEVEL,
        'handlers': ['console', 'file']
    },
    'loggers': {
        'sqlalchemy.engine': {
            'level': 'WARNING'
        },
        'backtrader': {
            'level': 'WARNING'
        }
    }
}

# Apply logging configuration
logging.config.dictConfig(LOG_CONFIG)
logger = logging.getLogger(__name__)


# Lifespan context manager for startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan events for FastAPI application.
    Handles startup and shutdown logic.
    """
    # Startup
    logger.info("=" * 80)
    logger.info(f"Starting {AppConfig.APP_NAME} v{AppConfig.APP_VERSION}")
    logger.info("=" * 80)
    
    try:
        # Initialize database
        DatabaseManager.initialize()
        DatabaseManager.create_tables()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {str(e)}")
        raise
    
    logger.info(f"API Server running on {APIConfig.HOST}:{APIConfig.PORT}")
    
    yield
    
    # Shutdown
    logger.info("=" * 80)
    logger.info(f"Shutting down {AppConfig.APP_NAME}")
    logger.info("=" * 80)
    
    try:
        DatabaseManager.close()
        logger.info("Database connection pool closed")
    except Exception as e:
        logger.error(f"Error closing database: {str(e)}")
    
    logger.info("Shutdown complete")


# Create FastAPI application
def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    
    Returns:
        FastAPI application instance
    """
    app = FastAPI(
        title=AppConfig.APP_NAME,
        description="Professional Algorithmic Trading Engine",
        version=AppConfig.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # In production, specify exact origins
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Add request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        """Log all HTTP requests."""
        start_time = datetime.now()
        
        logger.debug(f"{request.method} {request.url.path}")
        
        try:
            response = await call_next(request)
        except Exception as e:
            logger.error(f"Error processing request: {str(e)}")
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error"}
            )
        
        duration = (datetime.now() - start_time).total_seconds()
        logger.debug(f"{request.method} {request.url.path} - {response.status_code} ({duration:.3f}s)")
        
        return response
    
    # Add exception handlers
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        """Global exception handler."""
        logger.error(f"Unhandled exception: {str(exc)}")
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"}
        )
    
    # Include routes
    app.include_router(router, tags=["trading"])
    
    # Add startup event
    @app.on_event("startup")
    async def startup_event():
        """Additional startup tasks."""
        logger.info("FastAPI startup event completed")
    
    # Add shutdown event
    @app.on_event("shutdown")
    async def shutdown_event():
        """Additional shutdown tasks."""
        logger.info("FastAPI shutdown event completed")
    
    return app


# Create application instance
app = create_app()


if __name__ == "__main__":
    """
    Run the application with Uvicorn.
    """
    logger.info(f"Starting Uvicorn server...")
    
    uvicorn.run(
        app,
        host=APIConfig.HOST,
        port=APIConfig.PORT,
        reload=APIConfig.RELOAD,
        log_level=AppConfig.LOG_LEVEL.lower()
    )
