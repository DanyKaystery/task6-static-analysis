from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient

_REGISTER_ERRORS = frozenset(
    {
        OperationResponse.NULL_ARGUMENT,
        OperationResponse.ALREADY_INITIATED,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.CONNECTION_ERROR,
    }
)
_LOGIN_ERRORS = frozenset(
    {
        OperationResponse.NULL_ARGUMENT,
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.CONNECTION_ERROR,
        OperationResponse.ALREADY_LOGGED,
        OperationResponse.NO_USER_INCORRECT_PASSWORD,
    }
)
_LOGOUT_ERRORS = frozenset(
    {
        OperationResponse.UNDEFINED_ERROR,
        OperationResponse.NULL_ARGUMENT,
        OperationResponse.NOT_LOGGED,
        OperationResponse.INCORRECT_SESSION,
        OperationResponse.CONNECTION_ERROR,
    }
)


class Client:
    def __init__(
        self,
        auth_source: str | IAuthorizationSource | None,
        data_source: IAccountDataSource | None,
    ) -> None:
        if isinstance(auth_source, str):
            if data_source is not None:
                raise OperationException(
                    OperationResponse(OperationResponse.NULL_ARGUMENT)
                )
            api_client = ApiClient(auth_source)
            self.account_manager = AccountManager(api_client, api_client)
        else:
            self.account_manager = AccountManager(auth_source, data_source)

    def get_account_manager(self) -> AccountManager:
        return self.account_manager

    def _raise_new_errors(self, start: int, codes: frozenset[int]) -> None:
        for error in self.account_manager.get_exceptions()[start:]:
            if error.response.code in codes:
                raise error
            print(error)

    def register(self, login: str | None, password: str | None) -> Account | None:
        start = len(self.account_manager.get_exceptions())
        account = self.account_manager.register(login, password)
        if account is None:
            self._raise_new_errors(start, _REGISTER_ERRORS)
        return account

    def login(self, login: str | None, password: str | None) -> Account | None:
        start = len(self.account_manager.get_exceptions())
        account = self.account_manager.login(login, password)
        if account is None:
            self._raise_new_errors(start, _LOGIN_ERRORS)
        return account

    def logout(self, account: Account | None) -> bool:
        start = len(self.account_manager.get_exceptions())
        result = self.account_manager.logout(account)
        if not result:
            self._raise_new_errors(start, _LOGOUT_ERRORS)
        return result

    @staticmethod
    def _balance_value(response: OperationResponse) -> float:
        if response.code == OperationResponse.SUCCEED:
            if isinstance(response.body, float):
                return response.body
            response = OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
        if response.code == OperationResponse.INCORRECT_RESPONSE:
            print(response)
            return float("nan")
        raise OperationException(response)

    @staticmethod
    def get_balance(account: Account) -> float:
        return Client._balance_value(account.get_balance())

    @staticmethod
    def withdraw(account: Account, amount: float) -> float:
        return Client._balance_value(account.withdraw(amount))

    @staticmethod
    def deposit(account: Account, amount: float) -> float:
        return Client._balance_value(account.deposit(amount))
