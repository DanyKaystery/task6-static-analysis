"""Names used by external callers, pytest, mock and javaobj runtime protocols.

This file is input for Vulture, not an imported application module.
"""

from unittest.mock import Mock

from javaobj.v1.beans import JavaClass

from ru.hse.client.ApiClient import ApiClient
from ru.hse.client.Client import Client
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse
from tests.ru.hse.client.TestServerClientSystem import TestServerClientSystem

# Mock reads these assignments when the mocked method is called.
Mock.return_value
Mock.side_effect

# Pytest discovers this autouse fixture by its decorator, not a direct call.
TestServerClientSystem.client_for_test

# Public methods remain part of the client and authorization interfaces.
ApiClient.ping
IAuthorizationSource.ping
Client.get_account_manager

# Predefined response objects remain available to external client code.
OperationResponse.ACCOUNT_MANAGER_RESPONSE
OperationResponse.NO_USER_INCORRECT_PASSWORD_RESPONSE
OperationResponse.UNDEFINED_ERROR_RESPONSE
OperationResponse.SUCCEED_RESPONSE
OperationResponse.NO_MONEY_RESPONSE
OperationResponse.ENCODING_ERROR_RESPONSE
OperationResponse.ALREADY_INITIATED_RESPONSE
OperationResponse.NULL_ARGUMENT_EXCEPTION

# javaobj reads these descriptor fields during Java object serialization.
JavaClass.serialVersionUID
JavaClass.flags
JavaClass.fields_names
JavaClass.fields_types
JavaClass.superclass
