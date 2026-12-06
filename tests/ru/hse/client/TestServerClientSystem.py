import os
from pathlib import Path
import shutil
import socket

# Subprocess is used only for the bundled Java system-test server.
from subprocess import PIPE, STDOUT, Popen, TimeoutExpired  # nosec B404
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

import pytest

from ru.hse.client.Client import Client


def _wait_port(
    process: Popen[str], port: int, log_path: Path, timeout_s: float = 15.0
) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if process.poll() is not None:
            details = log_path.read_text(encoding="utf-8", errors="replace")
            raise RuntimeError(f"Java server exited before startup.\n{details}")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                return
        except OSError:
            time.sleep(0.1)
    details = log_path.read_text(encoding="utf-8", errors="replace")
    raise RuntimeError(f"Java server did not start within {timeout_s}s.\n{details}")


def _stop_server(process: Popen[str]) -> None:
    try:
        if process.poll() is None:
            try:
                process.communicate("stop\n", timeout=5)
            except (OSError, TimeoutExpired):
                process.terminate()
                try:
                    process.wait(timeout=3)
                except TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
    finally:
        if process.stdin is not None:
            process.stdin.close()


class TestServerClientSystem:
    @pytest.fixture(scope="module", autouse=True)
    def server_for_tests(self):
        server_url = os.getenv("SERVER_URL")
        if server_url:
            yield server_url
            return

        project_root = Path(__file__).resolve().parents[4]
        server_dir = project_root / "server"
        jar_path = server_dir / "HomeTask04Java.jar"
        java = shutil.which("java")
        if java is None:
            raise RuntimeError("Java 17 or newer is required for the system tests")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]

        with TemporaryDirectory(prefix="server-data-", dir=server_dir) as directory:
            work_dir = Path(directory)
            log_path = work_dir / "server.log"
            with log_path.open("w", encoding="utf-8") as log:
                # The resolved Java executable and bundled JAR use no shell.
                process = Popen(  # nosec B603
                    [java, "-jar", str(jar_path), str(port)],
                    cwd=work_dir,
                    stdin=PIPE,
                    stdout=log,
                    stderr=STDOUT,
                    text=True,
                )
                try:
                    _wait_port(process, port, log_path)
                    yield f"http://127.0.0.1:{port}"
                finally:
                    _stop_server(process)

    @pytest.fixture(autouse=True)
    def client_for_test(self, server_for_tests):
        self.client = Client(server_for_tests, None)

    def test_client_register_success(self):
        # arrange
        login = f"r_{uuid4().hex}"

        # act
        account = self.client.register(login, "somePassword")

        # assert
        assert account is not None
        assert type(account.active_session) is int
        assert account.active_session >= 0

        self.client.logout(account)

    def test_client_login_success(self):
        # arrange
        login = f"l_{uuid4().hex}"
        account = self.client.register(login, "somePassword")
        self.client.logout(account)

        # act
        account = self.client.login(login, "somePassword")

        # assert
        assert account is not None
        assert type(account.active_session) is int
        assert account.active_session >= 0

        self.client.logout(account)

    def test_client_balance_operations_use_java_double_responses(self):
        account = self.client.register(f"b_{uuid4().hex}", "somePassword")
        assert account is not None

        try:
            assert self.client.deposit(account, 25.0) == 25.0
            assert self.client.withdraw(account, 5.0) == 20.0
            assert self.client.get_balance(account) == 20.0
        finally:
            self.client.logout(account)
