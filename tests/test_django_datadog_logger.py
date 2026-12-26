"""Tests for `django_datadog_logger` package."""

import logging

import pytest
from django.test import RequestFactory
from django.urls import Resolver404

from django_datadog_logger.formatters import datadog
from django_datadog_logger.formatters.datadog import DatadogJSONFormatter
from django_datadog_logger.wsgi import local


class TestDjangoDatadogLogger:
    def test_format_json_accepts_a_tuple_of_nones_as_exc_info(self):
        """
        When logger is called with exc_info=True, then the exc_info
        attribute of the LogRecord is a tuple of (None, None, None).
        """
        record = logging.LogRecord("foo", logging.ERROR, "foo.py", 42, "This is an error", None, (None, None, None))
        formatter = DatadogJSONFormatter()
        json_record = formatter.json_record("Foo", {}, record)

        assert json_record.get("error.kind") is None


class FakeJWTCredentials:
    """Stands in for rest_framework_sso JWTCredentials, which is an optional dependency."""

    def __init__(self, payload):
        self.payload = payload


@pytest.fixture
def format_with_auth(monkeypatch):
    def resolve(path):
        raise Resolver404

    def format_record(auth):
        request = RequestFactory().get("/")
        request.auth = auth
        monkeypatch.setattr(local, "request", request, raising=False)
        record = logging.LogRecord("foo", logging.INFO, "foo.py", 42, "Foo", None, None)
        return DatadogJSONFormatter().json_record("Foo", {}, record)

    monkeypatch.setattr(datadog, "resolve", resolve)
    monkeypatch.setattr(datadog, "JWTCredentials", FakeJWTCredentials)
    return format_record


def test_jwt_credentials_claims_are_logged(format_with_auth):
    json_record = format_with_auth(FakeJWTCredentials({"sid": "session-1", "cid": "client-1"}))
    assert json_record["usr.session_id"] == "session-1"
    assert json_record["usr.client_id"] == "client-1"


def test_other_auth_is_not_logged(format_with_auth):
    json_record = format_with_auth({"sid": "session-1", "cid": "client-1"})
    assert "usr.session_id" not in json_record
    assert "usr.client_id" not in json_record


def test_auth_is_not_logged_without_rest_framework_sso(format_with_auth, monkeypatch):
    monkeypatch.setattr(datadog, "JWTCredentials", None)
    json_record = format_with_auth(FakeJWTCredentials({"sid": "session-1", "cid": "client-1"}))
    assert "usr.session_id" not in json_record
    assert "usr.client_id" not in json_record
