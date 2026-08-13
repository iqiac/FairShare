class AppError(Exception):
    """
    Base class for all domain exceptions.
    Carries its own HTTP status code and detail message so that a single exception
    handler in main.py covers every case - no per-exception handler needed.
    """

    status_code: int = 500
    detail: str = "Internal server error"


class EmailAlreadyRegisteredError(AppError):
    status_code = 400
    detail = "Email already registered"


class UsernameTakenError(AppError):
    status_code = 400
    detail = "Username already taken"


class InvalidCredentialsError(AppError):
    status_code = 401
    detail = "Invalid credentials"


class UserNotFoundError(AppError):
    status_code = 404
    detail = "User not found"


class GroupNotFoundError(AppError):
    status_code = 404
    detail = "Group not found"


class AlreadyGroupMemberError(AppError):
    status_code = 409
    detail = "Already a member of this group"


class NotGroupAdminError(AppError):
    status_code = 403
    detail = "Only the group admin can do this"


class InvalidInviteTokenError(AppError):
    status_code = 404
    detail = "Invite link is invalid or expired"
