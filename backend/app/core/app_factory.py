"""Application factory for creating FastAPI app instances."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.limiter import setup_limiter
from app.core.middleware import setup_middleware


def init_sentry() -> None:
    """Initialize Sentry error monitoring if enabled."""
    if not settings.sentry.enabled or not settings.sentry.dsn:
        return

    try:
        import logging
        from typing import Any

        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

        def before_send(event: Any, hint: dict[str, Any]) -> Any:
            """Filter out expected errors that shouldn't be reported to Sentry."""
            # Get the exception from hint
            exc_info = hint.get("exc_info")
            if exc_info:
                exc_type, exc_value, _ = exc_info

                # Filter out expected authentication errors
                # Filter out expected image processing errors
                from app.core.storage.exceptions import CorruptedImageError
                from app.modules.auth.exceptions import (
                    ExpiredTokenError,
                    InvalidCredentialsError,
                    InvalidTokenError,
                )

                # Don't send expected auth errors to Sentry
                # These are normal business logic errors (expired tokens, invalid credentials)
                if isinstance(
                    exc_value,
                    (ExpiredTokenError, InvalidTokenError, InvalidCredentialsError),
                ):
                    return None

                # Don't send corrupted image errors to Sentry
                # These are expected when users upload corrupted/truncated files
                if isinstance(exc_value, CorruptedImageError):
                    return None

                # Filter out OSError for truncated images (PIL raises this)
                if isinstance(exc_value, OSError):
                    error_msg = str(exc_value).lower()
                    if "truncated" in error_msg or "cannot identify" in error_msg:
                        return None

            # Check exception type from event data (fallback for cases where exc_info might not be available)
            if event.get("exception"):
                values = event["exception"].get("values", [])
                for value in values:
                    exc_type_name = value.get("type", "")
                    # Filter out JWT expiration and invalid token errors
                    if exc_type_name in (
                        "ExpiredTokenError",
                        "InvalidTokenError",
                        "InvalidCredentialsError",
                    ):
                        return None
                    # Filter out corrupted image errors
                    if exc_type_name == "CorruptedImageError":
                        return None
                    # Filter out OSError for truncated images
                    if exc_type_name == "OSError":
                        exc_value_str = str(value.get("value", "")).lower()
                        if "truncated" in exc_value_str or "cannot identify" in exc_value_str:
                            return None

            return event

        sentry_sdk.init(
            dsn=settings.sentry.dsn,
            environment=settings.sentry.environment or settings.app.environment.value,
            release=settings.sentry.release or settings.app.version,
            traces_sample_rate=settings.sentry.traces_sample_rate,
            # sentry-sdk 3.x: transaction-based profiling (`profiles_sample_rate`)
            # was replaced by continuous profiling tied to sampled traces.
            profile_session_sample_rate=settings.sentry.profiles_sample_rate,
            profile_lifecycle="trace",
            integrations=[
                # 3.x always names transactions after the route path (e.g. /api/congregations/{tenant_id});
                # the 2.x `transaction_style` option no longer exists.
                FastApiIntegration(),
                SqlalchemyIntegration(),
                LoggingIntegration(level=None, event_level=logging.ERROR),
            ],
            # Don't send PII (replaces 2.x `send_default_pii=False`): no user
            # identity, cookies (auth tokens), request bodies or SQL parameters
            # (congregation contacts and addresses).
            data_collection={"user_info": False, "cookies": {"mode": "off"}, "http_bodies": [], "database_query_data": False},
            before_send=before_send,  # Filter out expected errors
        )
    except ImportError:
        import logging

        logger = logging.getLogger(__name__)
        logger.warning("Sentry SDK not installed. Install with: pip install sentry-sdk[fastapi]")
    except Exception as e:
        import logging

        logger = logging.getLogger(__name__)
        logger.error(f"Failed to initialize Sentry: {e}", exc_info=True)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    Application lifespan context manager.

    Handles startup and shutdown events.
    """
    # Startup
    import logging

    logger = logging.getLogger(__name__)
    logger.info("Starting application", extra={"environment": settings.app.environment})

    # Initialize database (optional - uncomment if you want auto-init)
    # In production, use Alembic migrations instead
    # try:
    #     from app.core.database import init_db
    #     await init_db()
    #     logger.info("Database initialized successfully")
    # except Exception as e:
    #     logger.error(f"Failed to initialize database: {e}")

    yield

    # Shutdown
    logger.info("Shutting down application")

    # Close database connections
    try:
        from app.core.database import close_db

        await close_db()
        logger.info("Database connections closed successfully")
    except Exception as e:
        logger.error(f"Failed to close database connections: {e}")


def create_app() -> FastAPI:
    """
    Create and configure FastAPI application instance.

    Returns:
        Configured FastAPI application
    """
    # Initialize Sentry before creating app (to catch all errors)
    init_sentry()

    app = FastAPI(
        title=settings.app.name,
        version=settings.app.version,
        debug=settings.app.debug,
        lifespan=lifespan,
        docs_url="/api/docs" if settings.is_development() else None,
        redoc_url="/api/redoc" if settings.is_development() else None,
        openapi_url="/api/openapi.json" if settings.is_development() else None,
    )

    # Setup rate limiting (must run before middleware/routers rely on app.state.limiter)
    setup_limiter(app)

    # Setup middleware
    setup_middleware(app)

    # Setup static file serving
    from app.core.static import setup_static_routes

    setup_static_routes(app)

    # Register exception handlers
    register_exception_handlers(app)

    # Register routers
    register_routers(app)

    return app


def register_exception_handlers(app: FastAPI) -> None:
    """
    Register global exception handlers.

    Args:
        app: FastAPI application instance
    """

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        """Handle validation errors.

        exc.errors() carries a "ctx": {"error": <exception>} entry for any
        field_validator/model_validator that raised a plain ValueError (e.g.
        AddressCreateRequest's province/iban checks) — jsonable_encoder is
        needed here because plain json.dumps can't serialize that raw
        exception object; the human-readable text is already in "msg".
        """
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": "Validation Error",
                "message": "Request validation failed",
                "details": jsonable_encoder(exc.errors()),
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Handle unexpected errors."""
        import logging

        logger = logging.getLogger(__name__)

        # Skip Sentry reporting for expected authentication errors
        # Skip Sentry reporting for expected image processing errors
        from app.core.storage.exceptions import CorruptedImageError
        from app.modules.auth.exceptions import (
            ExpiredTokenError,
            InvalidCredentialsError,
            InvalidTokenError,
        )

        # These are expected business logic errors, not bugs
        is_expected_auth_error = isinstance(exc, (ExpiredTokenError, InvalidTokenError, InvalidCredentialsError))

        # Corrupted images are expected when users upload bad files
        is_expected_image_error = isinstance(exc, CorruptedImageError) or (isinstance(exc, OSError) and ("truncated" in str(exc).lower() or "cannot identify" in str(exc).lower()))

        if not is_expected_auth_error and not is_expected_image_error:
            logger.exception("Unhandled exception occurred")
        elif is_expected_auth_error:
            # Log expected auth errors at debug level (not error)
            logger.debug(f"Expected authentication error: {type(exc).__name__}: {exc}")
        elif is_expected_image_error:
            # Log expected image errors at warning level (user uploaded bad file)
            logger.warning(f"Corrupted image file: {type(exc).__name__}: {exc}")

        # Sentry will automatically capture exceptions, but we can add context
        # Skip Sentry for expected errors (they're filtered in before_send, but avoid unnecessary processing)
        if settings.sentry.enabled and not is_expected_auth_error and not is_expected_image_error:
            try:
                import sentry_sdk

                with sentry_sdk.new_scope() as scope:
                    scope.set_context(
                        "request",
                        {
                            "url": str(request.url),
                            "method": request.method,
                            "path": request.url.path,
                        },
                    )
                    scope.set_user({"id": getattr(request.state, "user_id", None)})
                    sentry_sdk.capture_exception(exc)
            except Exception:
                # Don't fail if Sentry fails
                pass

        if settings.is_development():
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "error": "Internal Server Error",
                    "message": str(exc),
                    "type": type(exc).__name__,
                },
            )

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": "Internal Server Error",
                "message": "An unexpected error occurred",
            },
        )


def register_routers(app: FastAPI) -> None:
    """
    Register API routers.

    Args:
        app: FastAPI application instance
    """
    # Import and register module routers here
    try:
        from app.api.router import api_router

        app.include_router(api_router, prefix="/api", tags=["API"])
    except ImportError as e:
        import logging

        logger = logging.getLogger(__name__)
        logger.error(f"Failed to import API router: {e}", exc_info=True)
        raise

    @app.get("/", tags=["System"])
    async def root() -> dict:
        """Root endpoint."""
        return {
            "message": f"Welcome to {settings.app.name}",
            "version": settings.app.version,
            "docs": "/api/docs" if settings.is_development() else None,
        }

    @app.get("/health", tags=["System"])
    async def health_check() -> dict:
        """Health check endpoint."""
        return {"status": "healthy"}
