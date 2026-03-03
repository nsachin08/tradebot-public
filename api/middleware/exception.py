from fastapi import HTTPException


# Define Custom Exceptions
class InternalServerErrorException(HTTPException):
    def __init__(self, detail="Internal Server Error"):
        super().__init__(status_code=500, detail=detail)


class GeneralException(HTTPException):
    def __init__(self, detail="General Exception Occurred"):
        super().__init__(status_code=501, detail=detail)


class UnauthorizedException(HTTPException):
    def __init__(self, detail="Unauthorized Access"):
        super().__init__(status_code=401, detail=detail)


class NotFoundException(HTTPException):
    def __init__(self, detail="Resource Not Found"):
        super().__init__(status_code=404, detail=detail)


class ConflictException(HTTPException):
    def __init__(self, detail="Conflict Detected"):
        super().__init__(status_code=409, detail=detail)


class ValidationException(HTTPException):
    def __init__(self, detail="Validation Error"):
        super().__init__(status_code=422, detail=detail)


class ForbiddenException(HTTPException):
    def __init__(self, detail="Forbidden Access"):
        super().__init__(status_code=403, detail=detail)


class BadRequestException(HTTPException):
    def __init__(self, detail="Bad Request"):
        super().__init__(status_code=400, detail=detail)


class PermissionDeniedException(HTTPException):
    def __init__(self, detail="Permission Denied"):
        super().__init__(status_code=403, detail=detail)


ERROR_MAP = {
    "InternalServerErrorException": 500,
    "GeneralException": 501,
    "UnauthorizedException": 401,
    "NotFoundException": 404,
    "ConflictException": 409,
    "ValidationException": 422,
    "ForbiddenException": 403,
    "BadRequestException": 400,
    "PermissionDeniedException": 403,
}
