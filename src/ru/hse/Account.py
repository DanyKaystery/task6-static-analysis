from collections.abc import Collection

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.OperationResponse import OperationResponse


class Account:
    def __init__(self, login: str) -> None:
        self.storage: IAccountDataSource | None = None
        self.login = login
        self.active_session: int | None = None

    def get_login(self) -> str:
        return self.login

    def get_active_session(self) -> int | None:
        return self.active_session

    @staticmethod
    def _normalize_response(
        response: OperationResponse, numeric_codes: Collection[int]
    ) -> OperationResponse:
        simple_responses = {
            OperationResponse.CONNECTION_ERROR: (
                OperationResponse.CONNECTION_ERROR_RESPONSE
            ),
            OperationResponse.INCORRECT_SESSION: (
                OperationResponse.INCORRECT_SESSION_RESPONSE
            ),
            OperationResponse.NOT_LOGGED: OperationResponse.NOT_LOGGED_RESPONSE,
        }
        if response.code in simple_responses:
            return simple_responses[response.code]
        if response.code == OperationResponse.UNDEFINED_ERROR:
            return response
        if response.code in numeric_codes and isinstance(response.body, float):
            return OperationResponse(response.code, response.body)
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def withdraw(self, amount: float) -> OperationResponse:
        storage = self.storage
        session = self.active_session
        if storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = storage.withdraw(self.login, session, amount)
        return self._normalize_response(
            response, (OperationResponse.SUCCEED, OperationResponse.NO_MONEY)
        )

    def deposit(self, amount: float) -> OperationResponse:
        storage = self.storage
        session = self.active_session
        if storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = storage.deposit(self.login, session, amount)
        return self._normalize_response(response, (OperationResponse.SUCCEED,))

    def get_balance(self) -> OperationResponse:
        storage = self.storage
        session = self.active_session
        if storage is None:
            return OperationResponse.CONNECTION_ERROR_RESPONSE
        if session is None:
            return OperationResponse.NOT_LOGGED_RESPONSE
        response = storage.get_balance(self.login, session)
        return self._normalize_response(response, (OperationResponse.SUCCEED,))

    def init_data_storage(self, accounts_data: IAccountDataSource | None) -> None:
        self.storage = accounts_data
