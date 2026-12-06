from collections import deque
from collections.abc import Collection
from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    def __init__(
        self,
        serv: IAuthorizationSource | None,
        server_accounts_data: IAccountDataSource | None,
    ) -> None:
        self.server_auth_data: IAuthorizationSource | None = None
        self.server_accounts_data: IAccountDataSource | None = None
        self.exceptions_list: deque[OperationException] = deque()
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self.active_accounts: dict[str, Account] = {}
        self.init(serv, server_accounts_data)

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def init(
        self,
        auth_source: IAuthorizationSource | None,
        data_source: IAccountDataSource | None,
    ) -> None:
        if self.server_auth_data is not None or self.server_accounts_data is not None:
            raise OperationException(
                OperationResponse(OperationResponse.ALREADY_INITIATED)
            )
        if auth_source is None or data_source is None:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source

    def _auth_source(self) -> IAuthorizationSource:
        source = self.server_auth_data
        if source is None:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        return source

    def _record_failure(self, response: OperationResponse) -> None:
        if response.code == OperationResponse.SUCCEED:
            response = OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
        self.register_exception(OperationException(response))

    def _authorized_account(
        self,
        login: str,
        response: OperationResponse,
        allowed_errors: Collection[int],
    ) -> OperationResponse:
        if response.code in allowed_errors:
            return response
        if response.code != OperationResponse.SUCCEED:
            return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
        session = response.body
        if not isinstance(session, int) or isinstance(session, bool):
            return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
        account = Account(login)
        account.active_session = session
        account.init_data_storage(self.server_accounts_data)
        return OperationResponse(OperationResponse.SUCCEED, account)

    def register(self, login: str | None, password: str | None) -> Account | None:
        if not login or not password:
            self._record_failure(OperationResponse(OperationResponse.NULL_ARGUMENT))
            return None
        encoded_password = self.get_encoded_password(password)
        if encoded_password is None:
            self._record_failure(OperationResponse(OperationResponse.ENCODING_ERROR))
            return None
        with self.accounts_lock:
            if login in self.active_accounts:
                self._record_failure(
                    OperationResponse(OperationResponse.ALREADY_INITIATED)
                )
                return None
            response = self.call_register(login, encoded_password)
            account = response.body
            if response.code == OperationResponse.SUCCEED and isinstance(
                account, Account
            ):
                self.active_accounts[login] = account
                return account
            self._record_failure(response)
            return None

    def login(self, login: str | None, password: str | None) -> Account | None:
        if not login or not password:
            self._record_failure(OperationResponse(OperationResponse.NULL_ARGUMENT))
            return None
        encoded_password = self.get_encoded_password(password)
        if encoded_password is None:
            self._record_failure(OperationResponse(OperationResponse.ENCODING_ERROR))
            return None
        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account is not None:
                self._record_failure(
                    OperationResponse(
                        OperationResponse.ALREADY_LOGGED,
                        active_account.active_session,
                    )
                )
                return None
            response = self.call_login(login, encoded_password)
            account = response.body
            if response.code == OperationResponse.SUCCEED and isinstance(
                account, Account
            ):
                self.active_accounts[login] = account
                return account
            self._record_failure(response)
            return None

    def call_register(self, login: str, password: str) -> OperationResponse:
        response = self._auth_source().register(login, password)
        return self._authorized_account(
            login,
            response,
            (
                OperationResponse.CONNECTION_ERROR,
                OperationResponse.UNDEFINED_ERROR,
                OperationResponse.INCORRECT_RESPONSE,
                OperationResponse.ALREADY_INITIATED,
                OperationResponse.ALREADY_LOGGED,
            ),
        )

    def call_login(self, login: str, password: str) -> OperationResponse:
        response = self._auth_source().login(login, password)
        return self._authorized_account(
            login,
            response,
            (
                OperationResponse.CONNECTION_ERROR,
                OperationResponse.UNDEFINED_ERROR,
                OperationResponse.INCORRECT_RESPONSE,
                OperationResponse.NO_USER_INCORRECT_PASSWORD,
                OperationResponse.ALREADY_LOGGED,
            ),
        )

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        response = self._auth_source().logout(account.get_login(), session)
        if response.code in (
            OperationResponse.SUCCEED,
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
            OperationResponse.INCORRECT_RESPONSE,
        ):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def logout(self, account: Account | None) -> bool:
        if account is None or not account.get_login():
            self._record_failure(OperationResponse(OperationResponse.NULL_ARGUMENT))
            return False
        login = account.get_login()
        with self.accounts_lock:
            active_account = self.active_accounts.get(login)
            if active_account is None:
                self._record_failure(OperationResponse(OperationResponse.NOT_LOGGED))
                return False
            response = self.call_logout(active_account)
            if response.code == OperationResponse.SUCCEED:
                del self.active_accounts[login]
                active_account.active_session = None
                return True
            self._record_failure(response)
            return False

    def register_exception(self, exception: OperationException) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(exception)

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return list(self.exceptions_list)
