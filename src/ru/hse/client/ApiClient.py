import ipaddress
import re
import shutil

# Only the validated ping executable is started. See ANALYSIS.txt.
import subprocess  # nosec B404
import sys

import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url: str) -> None:
        self.connection_uri = url.rstrip("/")

    def _post(self, path: str, payload: dict[str, object]) -> OperationResponse:
        try:
            response = requests.post(
                self.connection_uri + path,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=(3.05, 10.0),
            )
            response.raise_for_status()
            return OperationResponse.from_string(response.text)
        except (requests.ConnectionError, requests.Timeout) as error:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(error))
        except requests.RequestException as error:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(error))

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "/account/withdraw", {"login": login, "session": session, "amount": balance}
        )

    def deposit(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "/account/deposit", {"login": login, "session": session, "amount": balance}
        )

    def get_balance(self, login: str, session: int) -> OperationResponse:
        return self._post("/account/balance", {"login": login, "session": session})

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("/register", {"login": login, "password": password})

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("/login", {"login": login, "password": password})

    def logout(self, login: str, active_session: int) -> OperationResponse:
        return self._post(
            "/account/logout", {"login": login, "session": active_session}
        )

    @staticmethod
    def _validate_host(host: str) -> None:
        try:
            ipaddress.ip_address(host)
        except ValueError:
            if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", host) is None:
                raise ValueError("Invalid host name") from None

    def ping_server(self, host: str) -> subprocess.Popen[bytes]:
        self._validate_host(host)
        executable = shutil.which("ping")
        if executable is None:
            raise FileNotFoundError("ping executable is not available")
        count_flag = "-n" if sys.platform == "win32" else "-c"
        # Fixed arguments and a validated host are passed without a shell.
        return subprocess.Popen(  # nosec B603
            [executable, count_flag, "1", host],
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def ping(self, host: str, retry_count: int) -> bool:
        for _attempt in range(max(0, retry_count)):
            process = self.ping_server(host)
            try:
                status = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                continue
            if status == 0:
                return True
        return False
