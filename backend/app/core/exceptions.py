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


class ValidationError(AppError):
    status_code = 422

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


class ExpenseNotFoundError(AppError):
    status_code = 404
    detail = "Expense not found"


class InvalidExpenseParticipantError(AppError):
    status_code = 422
    detail = "All payers and shares must be active members of the group"


class InvalidPaymentParticipantError(AppError):
    status_code = 422
    detail = "Both users must be active members of the group"


class PaymentNotFoundError(AppError):
    status_code = 404
    detail = "Payment not found"


class NotCreatorOrAdminError(AppError):
    status_code = 403
    detail = "Only the creator or group admin can do this"


class GroupHasUnsettledBalancesError(AppError):
    status_code = 409
    detail = "Cannot delete group: balances are not settled. Settle up before deleting."


class InvariantViolationError(AppError):
    status_code = 500

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)
