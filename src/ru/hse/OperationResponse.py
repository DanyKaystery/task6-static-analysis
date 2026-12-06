from __future__ import annotations

from typing import ClassVar

from ru.hse.serialization import deserialize_primitive, serialize_primitive


class OperationResponse:
    SUCCEED = 0
    ALREADY_LOGGED = 1
    NOT_LOGGED = 2
    NO_USER_INCORRECT_PASSWORD = 3
    INCORRECT_RESPONSE = 4
    UNDEFINED_ERROR = 5
    INCORRECT_SESSION = 6
    NO_MONEY = 7
    ENCODING_ERROR = 8
    ALREADY_INITIATED = 9
    NULL_ARGUMENT = 10
    CONNECTION_ERROR = 11

    ACCOUNT_MANAGER_RESPONSE: ClassVar[OperationResponse]
    NO_USER_INCORRECT_PASSWORD_RESPONSE: ClassVar[OperationResponse]
    UNDEFINED_ERROR_RESPONSE: ClassVar[OperationResponse]
    NOT_LOGGED_RESPONSE: ClassVar[OperationResponse]
    INCORRECT_SESSION_RESPONSE: ClassVar[OperationResponse]
    SUCCEED_RESPONSE: ClassVar[OperationResponse]
    NO_MONEY_RESPONSE: ClassVar[OperationResponse]
    ENCODING_ERROR_RESPONSE: ClassVar[OperationResponse]
    ALREADY_INITIATED_RESPONSE: ClassVar[OperationResponse]
    NULL_ARGUMENT_EXCEPTION: ClassVar[OperationResponse]
    CONNECTION_ERROR_RESPONSE: ClassVar[OperationResponse]

    def __init__(self, code: int, body: object = None) -> None:
        self.code = code
        self.body = body

    def to_result_string(self) -> str:
        prefix = str(self.code)
        if self.body is None:
            return prefix
        if isinstance(self.body, OperationResponse):
            return prefix + "|3|" + self.body.to_result_string()
        if isinstance(self.body, str):
            return prefix + "|1|" + self.body
        return prefix + "|2|" + self._response_to_string(self.body)

    @classmethod
    def from_string(cls, string: str) -> OperationResponse:
        try:
            return cls._parse_string(string)
        except (ValueError, RuntimeError, TypeError):
            return cls(cls.UNDEFINED_ERROR, string)

    @classmethod
    def _parse_string(cls, string: str) -> OperationResponse:
        parts = string.split("|", 2)
        code = int(parts[0])
        if code < 0:
            raise ValueError("A response code cannot be negative")
        if len(parts) == 1:
            return cls(code)
        if len(parts) != 3:
            raise ValueError("A response must contain code, mode and body")
        mode = int(parts[1])
        if mode == 1:
            return cls(code, parts[2])
        if mode == 2:
            return cls(code, cls._response_from_string(parts[2]))
        if mode == 3:
            return cls(code, cls.from_string(parts[2]))
        raise ValueError("Unsupported response mode")

    @classmethod
    def code_to_error_message(cls, code: int) -> str:
        messages = {
            cls.SUCCEED: "SUCCEED",
            cls.ALREADY_LOGGED: "ALREADY LOGGED OR REGISTERED",
            cls.NOT_LOGGED: "NOT LOGGED",
            cls.NO_USER_INCORRECT_PASSWORD: "INCORRECT PASSWORD OR NO SUCH USER",
            cls.INCORRECT_RESPONSE: "INCORRECT RESPONCE",
            cls.UNDEFINED_ERROR: "UNDEFINED ERROR",
            cls.INCORRECT_SESSION: "INCORRECT SESSION NUMBER",
            cls.NO_MONEY: "NOT ENOUGH MONEYS ON BALANCE",
            cls.ENCODING_ERROR: "ENCODING CANNOT BE MADE",
            cls.ALREADY_INITIATED: "ACCOUNT WAS ALREADY INITIATED",
            cls.NULL_ARGUMENT: "Null argument is prohibited",
            cls.CONNECTION_ERROR: "No connection to server",
        }
        return messages.get(code, f"CODE_{code}")

    def __str__(self) -> str:
        message = self.code_to_error_message(self.code)
        if self.body is not None:
            return f"{message}[{self.body}]"
        return message

    @staticmethod
    def _response_to_string(obj: object) -> str:
        try:
            return serialize_primitive(obj)
        except (TypeError, ValueError, OverflowError) as error:
            raise RuntimeError(f"Serialization error: {error}") from error

    @staticmethod
    def _response_from_string(string: str) -> object:
        try:
            return deserialize_primitive(string)
        except (ValueError, RuntimeError) as error:
            raise RuntimeError(f"Deserialization error: {error}") from error


OperationResponse.ACCOUNT_MANAGER_RESPONSE = OperationResponse(
    OperationResponse.ALREADY_LOGGED
)
OperationResponse.NO_USER_INCORRECT_PASSWORD_RESPONSE = OperationResponse(
    OperationResponse.NO_USER_INCORRECT_PASSWORD
)
OperationResponse.UNDEFINED_ERROR_RESPONSE = OperationResponse(
    OperationResponse.UNDEFINED_ERROR
)
OperationResponse.NOT_LOGGED_RESPONSE = OperationResponse(OperationResponse.NOT_LOGGED)
OperationResponse.INCORRECT_SESSION_RESPONSE = OperationResponse(
    OperationResponse.INCORRECT_SESSION
)
OperationResponse.SUCCEED_RESPONSE = OperationResponse(OperationResponse.SUCCEED)
OperationResponse.NO_MONEY_RESPONSE = OperationResponse(OperationResponse.NO_MONEY)
OperationResponse.ENCODING_ERROR_RESPONSE = OperationResponse(
    OperationResponse.ENCODING_ERROR
)
OperationResponse.ALREADY_INITIATED_RESPONSE = OperationResponse(
    OperationResponse.ALREADY_INITIATED
)
OperationResponse.NULL_ARGUMENT_EXCEPTION = OperationResponse(
    OperationResponse.NULL_ARGUMENT
)
OperationResponse.CONNECTION_ERROR_RESPONSE = OperationResponse(
    OperationResponse.CONNECTION_ERROR
)
