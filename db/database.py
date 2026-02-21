"""
Database Connection and Management Module
Handles SQLAlchemy connection pooling and session management.
"""

import logging
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from contextlib import contextmanager
from config import DatabaseConfig
from db.models import Base

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database connections and sessions."""
    
    _engine = None
    _session_factory = None
    
    @classmethod
    def initialize(cls):
        """Initialize database engine and session factory."""
        try:
            connection_string = DatabaseConfig.get_connection_string()
            
            logger.info(f"Initializing database: {DatabaseConfig.DB_NAME}")
            
            # Create engine with connection pooling
            cls._engine = create_engine(
                connection_string,
                poolclass=QueuePool,
                pool_size=10,
                max_overflow=20,
                pool_pre_ping=True,  # Verify connections before using
                echo=False  # Set to True for SQL logging
            )
            
            # Create session factory
            cls._session_factory = sessionmaker(bind=cls._engine)
            
            # Test connection
            with cls._engine.connect() as conn:
                logger.info("Database connection successful")
            
            logger.info("Database manager initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize database: {str(e)}")
            raise
    
    @classmethod
    def create_tables(cls):
        """Create all tables defined in models."""
        try:
            if cls._engine is None:
                cls.initialize()
            
            logger.info("Creating database tables...")
            Base.metadata.create_all(cls._engine)
            logger.info("Database tables created successfully")
            
        except Exception as e:
            logger.error(f"Failed to create tables: {str(e)}")
            raise
    
    @classmethod
    def drop_tables(cls):
        """Drop all tables (USE WITH CAUTION - Development only)."""
        try:
            if cls._engine is None:
                cls.initialize()
            
            logger.warning("Dropping all database tables...")
            Base.metadata.drop_all(cls._engine)
            logger.warning("All database tables dropped")
            
        except Exception as e:
            logger.error(f"Failed to drop tables: {str(e)}")
            raise
    
    @classmethod
    @contextmanager
    def get_session(cls) -> Session:
        """
        Context manager for getting a database session.
        
        Usage:
            with DatabaseManager.get_session() as session:
                # Use session
        
        Yields:
            SQLAlchemy Session object
        """
        if cls._session_factory is None:
            cls.initialize()
        
        session = cls._session_factory()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database error: {str(e)}")
            raise
        finally:
            session.close()
    
    @classmethod
    def get_session_sync(cls) -> Session:
        """
        Get a session without context manager.
        IMPORTANT: Must be manually closed!
        
        Returns:
            SQLAlchemy Session object
        """
        if cls._session_factory is None:
            cls.initialize()
        
        return cls._session_factory()
    
    @classmethod
    def close(cls):
        """Close database connection pool."""
        if cls._engine:
            cls._engine.dispose()
            logger.info("Database connection pool closed")


# Repository pattern for common operations
class BaseRepository:
    """Base class for data access objects."""
    
    def __init__(self, model):
        self.model = model
    
    def create(self, session: Session, **kwargs):
        """Create and add a new record."""
        try:
            instance = self.model(**kwargs)
            session.add(instance)
            session.flush()
            return instance
        except Exception as e:
            logger.error(f"Error creating {self.model.__name__}: {str(e)}")
            raise
    
    def get_by_id(self, session: Session, id: int):
        """Get record by ID."""
        try:
            return session.query(self.model).filter(self.model.id == id).first()
        except Exception as e:
            logger.error(f"Error getting {self.model.__name__} by ID: {str(e)}")
            return None
    
    def get_all(self, session: Session, limit: int = None, offset: int = 0):
        """Get all records with optional pagination."""
        try:
            query = session.query(self.model).offset(offset)
            if limit:
                query = query.limit(limit)
            return query.all()
        except Exception as e:
            logger.error(f"Error getting all {self.model.__name__}: {str(e)}")
            return []
    
    def update(self, session: Session, id: int, **kwargs):
        """Update a record."""
        try:
            instance = self.get_by_id(session, id)
            if instance:
                for key, value in kwargs.items():
                    setattr(instance, key, value)
                session.flush()
            return instance
        except Exception as e:
            logger.error(f"Error updating {self.model.__name__}: {str(e)}")
            raise
    
    def delete(self, session: Session, id: int):
        """Delete a record."""
        try:
            instance = self.get_by_id(session, id)
            if instance:
                session.delete(instance)
                session.flush()
            return instance
        except Exception as e:
            logger.error(f"Error deleting {self.model.__name__}: {str(e)}")
            raise


# Initialize database on module load
DatabaseManager.initialize()
