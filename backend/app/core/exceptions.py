"""Application-level exceptions mapped cleanly to teacher-friendly HTTP errors."""


class AppError(Exception):
    """Base domain error carrying a safe client-facing message."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class NotFoundError(AppError):
    """Raised when a requested record does not exist."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=404)


class UnauthorizedError(AppError):
    """Raised when authentication is missing, invalid, or expired."""

    def __init__(self, message: str = "Please sign in to continue.") -> None:
        super().__init__(message=message, status_code=401)


class ForbiddenError(AppError):
    """Raised when an authenticated user lacks permission for a resource or action."""

    def __init__(
        self, message: str = "You do not have permission to access this resource."
    ) -> None:
        super().__init__(message=message, status_code=403)


class ConflictError(AppError):
    """Raised when a write violates uniqueness or state rules."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=409)


class TooManyRequestsError(AppError):
    """Raised when rate/brute-force limits are exceeded."""

    def __init__(
        self, message: str = "Too many attempts. Please wait a few minutes and try again."
    ) -> None:
        super().__init__(message=message, status_code=429)


class ValidationAppError(AppError):
    """Raised for domain validation errors with structured details."""

    def __init__(self, message: str, errors: list[dict[str, object]] | None = None) -> None:
        super().__init__(message=message, status_code=422)
        self.errors = errors or []
