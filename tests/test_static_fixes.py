from importlib import import_module
from pathlib import Path
import sys
from unittest.mock import Mock, create_autospec

import pytest
import requests

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.AccountManager import AccountManager
from ru.hse.client.ApiClient import ApiClient


@pytest.fixture
def account_sources():
    auth = create_autospec(IAuthorizationSource, instance=True)
    data = create_autospec(IAccountDataSource, instance=True)
    return auth, data


def test_zero_session_can_register_and_logout(account_sources):
    auth, data = account_sources
    auth.register.return_value = OperationResponse(OperationResponse.SUCCEED, 0)
    auth.logout.return_value = OperationResponse(OperationResponse.SUCCEED)
    manager = AccountManager(auth, data)

    account = manager.register("zero-session", "sample-value")

    assert account is not None
    assert account.active_session == 0
    assert manager.logout(account) is True
    assert account.active_session is None
    auth.logout.assert_called_once_with("zero-session", 0)


@pytest.mark.parametrize("session", [True, False])
def test_boolean_is_not_a_session_number(account_sources, session):
    auth, data = account_sources
    auth.register.return_value = OperationResponse(OperationResponse.SUCCEED, session)
    manager = AccountManager(auth, data)

    account = manager.register("boolean-session", "sample-value")

    assert account is None
    assert (
        manager.get_exceptions()[-1].response.code
        == OperationResponse.INCORRECT_RESPONSE
    )


def test_registration_preserves_remote_already_initiated(account_sources):
    auth, data = account_sources
    auth.register.return_value = OperationResponse(OperationResponse.ALREADY_INITIATED)
    manager = AccountManager(auth, data)

    account = manager.register("existing-account", "sample-value")

    assert account is None
    assert (
        manager.get_exceptions()[-1].response.code
        == OperationResponse.ALREADY_INITIATED
    )


def test_deposit_preserves_incorrect_session_response(account_sources):
    _auth, data = account_sources
    data.deposit.return_value = OperationResponse(OperationResponse.INCORRECT_SESSION)
    account = Account("invalid-session")
    account.active_session = 1
    account.init_data_storage(data)

    response = account.deposit(10.0)

    assert response.code == OperationResponse.INCORRECT_SESSION


@pytest.mark.parametrize(
    ("method", "arguments", "path"),
    [
        ("register", ("alice", "sample-value"), "/register"),
        ("login", ("alice", "sample-value"), "/login"),
        ("logout", ("alice", 0), "/account/logout"),
        ("get_balance", ("alice", 0), "/account/balance"),
        ("deposit", ("alice", 0, 10.0), "/account/deposit"),
        ("withdraw", ("alice", 0, 10.0), "/account/withdraw"),
    ],
)
def test_http_requests_keep_tls_verification_and_have_timeouts(
    monkeypatch, method, arguments, path
):
    response = Mock(text="0")
    send = Mock(return_value=response)
    module = import_module("ru.hse.client.ApiClient")
    monkeypatch.setattr(module.requests, "post", send)
    client = ApiClient("https://example.test/")

    result = getattr(client, method)(*arguments)

    assert result.code == OperationResponse.SUCCEED
    assert send.call_args.args == ("https://example.test" + path,)
    assert send.call_args.kwargs["timeout"] == (3.05, 10.0)
    assert send.call_args.kwargs.get("verify", True) is True
    response.raise_for_status.assert_called_once_with()


@pytest.mark.parametrize("error_type", [requests.Timeout, requests.ConnectionError])
def test_transport_errors_become_connection_error(monkeypatch, error_type):
    module = import_module("ru.hse.client.ApiClient")
    monkeypatch.setattr(
        module.requests, "post", Mock(side_effect=error_type("offline"))
    )

    result = ApiClient("https://example.test").get_balance("alice", 0)

    assert result.code == OperationResponse.CONNECTION_ERROR


def test_http_status_error_becomes_undefined_error(monkeypatch):
    response = Mock(text="0")
    response.raise_for_status.side_effect = requests.HTTPError("bad status")
    module = import_module("ru.hse.client.ApiClient")
    monkeypatch.setattr(module.requests, "post", Mock(return_value=response))

    result = ApiClient("https://example.test").get_balance("alice", 0)

    assert result.code == OperationResponse.UNDEFINED_ERROR


@pytest.mark.parametrize("host", ["127.0.0.1; echo bad", "--help", "$(id)", "a & b"])
def test_ping_rejects_shell_fragments_before_starting_process(monkeypatch, host):
    module = import_module("ru.hse.client.ApiClient")
    start = Mock()
    monkeypatch.setattr(module.subprocess, "Popen", start)

    with pytest.raises(ValueError):
        ApiClient("http://example.test").ping_server(host)

    start.assert_not_called()


def test_ping_uses_argument_list_and_never_uses_shell(monkeypatch):
    module = import_module("ru.hse.client.ApiClient")
    executable = str(Path(sys.executable).parent / "ping")
    process = Mock()
    start = Mock(return_value=process)
    monkeypatch.setattr(module.shutil, "which", Mock(return_value=executable))
    monkeypatch.setattr(module.subprocess, "Popen", start)

    result = ApiClient("http://example.test").ping_server("example.test")

    count_flag = "-n" if sys.platform == "win32" else "-c"
    assert result is process
    assert start.call_args.args == ([executable, count_flag, "1", "example.test"],)
    assert start.call_args.kwargs["shell"] is False


def test_ping_kills_timed_out_attempt_and_retries(monkeypatch):
    module = import_module("ru.hse.client.ApiClient")
    first = Mock()
    first.wait.side_effect = [module.subprocess.TimeoutExpired("ping", 5), 0]
    second = Mock()
    second.wait.return_value = 0
    client = ApiClient("http://example.test")
    start = Mock(side_effect=[first, second])
    monkeypatch.setattr(client, "ping_server", start)

    result = client.ping("example.test", 2)

    assert result is True
    assert start.call_count == 2
    first.kill.assert_called_once_with()
    second.wait.assert_called_once_with(timeout=5)


@pytest.mark.parametrize(
    "body", [None, "", "a|b", 0, -(2**63), 2**63 - 1, 10.99, -0.5, True, False]
)
def test_response_wire_roundtrip_preserves_body_and_type(body):
    original = OperationResponse(OperationResponse.SUCCEED, body)

    result = OperationResponse.from_string(original.to_result_string())

    assert result.code == original.code
    assert result.body == body
    assert type(result.body) is type(body)


def test_nested_response_wire_roundtrip():
    inner = OperationResponse(OperationResponse.NO_MONEY, 10.99)
    original = OperationResponse(OperationResponse.INCORRECT_RESPONSE, inner)

    result = OperationResponse.from_string(original.to_result_string())

    assert result.code == original.code
    assert isinstance(result.body, OperationResponse)
    assert result.body.code == inner.code
    assert result.body.body == 10.99


@pytest.mark.parametrize(
    "text", ["", "not a code", "0|2|%%%", "0|4|text", "0|2|", "-1", "0|2"]
)
def test_malformed_wire_response_is_rejected(text):
    result = OperationResponse.from_string(text)

    assert result.code == OperationResponse.UNDEFINED_ERROR


def test_pickle_payload_is_not_accepted_as_java_serialization():
    result = OperationResponse.from_string("0|2|gARLAC4=")

    assert result.code == OperationResponse.UNDEFINED_ERROR


def test_unsupported_body_is_not_pickled():
    response = OperationResponse(OperationResponse.SUCCEED, {"amount": 10.0})

    with pytest.raises(RuntimeError):
        response.to_result_string()


def test_response_string_with_body_does_not_call_a_string():
    response = OperationResponse(OperationResponse.SUCCEED, 0)

    assert str(response) == "SUCCEED[0]"


def test_operation_exception_keeps_response_and_serialization():
    response = OperationResponse(OperationResponse.INCORRECT_SESSION, "invalid session")
    error = OperationException(response)

    assert error.response is response
    assert str(error) == str(response)
    assert error.to_result_string() == response.to_result_string()
