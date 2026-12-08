from base64 import b64encode
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from jwcrypto import jwk
from oauth2_provider.models import Application, Grant


pytestmark = pytest.mark.django_db


def exchange_code(client, scope, algorithm=Application.NO_ALGORITHM):
    redirect_uri = "https://client.example.org/callback"
    client_secret = "test-secret"
    user = get_user_model().objects.create(username="testcrew", last_login=timezone.now())
    application = Application.objects.create(
        client_id="test-client",
        client_secret=client_secret,
        client_type=Application.CLIENT_CONFIDENTIAL,
        authorization_grant_type=Application.GRANT_AUTHORIZATION_CODE,
        redirect_uris=redirect_uri,
        algorithm=algorithm,
    )
    grant = Grant.objects.create(
        user=user,
        application=application,
        code="test-code",
        redirect_uri=redirect_uri,
        scope=scope,
        expires=timezone.now() + timedelta(minutes=5),
    )
    credentials = b64encode(f"{application.client_id}:{client_secret}".encode("ascii")).decode("ascii")
    return client.post(
        reverse("oauth2_provider:token"),
        {"grant_type": "authorization_code", "code": grant.code, "redirect_uri": redirect_uri},
        HTTP_AUTHORIZATION=f"Basic {credentials}",
    )


def test_oidc_exchange_requires_signing_algorithm(client):
    client.raise_request_exception = False

    response = exchange_code(client, "openid email")

    assert response.status_code == 400
    assert response.json() == {
        "error": "unauthorized_client",
        "error_description": "Select a signing algorithm for this application in the OAuth admin.",
    }


def test_oidc_exchange_with_rs256(client, settings):
    signing_key = jwk.JWK.generate(kty="RSA", size=2048)
    settings.OAUTH2_PROVIDER = {
        **settings.OAUTH2_PROVIDER,
        "OIDC_RSA_PRIVATE_KEY": signing_key.export_to_pem(private_key=True, password=None).decode("ascii"),
    }

    response = exchange_code(client, "openid email", algorithm=Application.RS256_ALGORITHM)

    assert response.status_code == 200
    assert "id_token" in response.json()


def test_oauth_exchange_without_signing_algorithm(client):
    response = exchange_code(client, "membership email")

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert "id_token" not in response.json()
