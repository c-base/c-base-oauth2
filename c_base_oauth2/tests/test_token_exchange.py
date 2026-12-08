from base64 import b64encode
from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from jwcrypto import jwk
from oauth2_provider.models import Application, Grant


@pytest.fixture
def exchange_code(client, django_user_model):
    def exchange(scope, algorithm=Application.NO_ALGORITHM):
        redirect_uri = "https://client.example.org/callback"
        user = django_user_model.objects.create(username="testcrew", last_login=timezone.now())
        application = Application.objects.create(
            client_id="test-client",
            client_secret="test-secret",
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
        credentials = b64encode(b"test-client:test-secret").decode("ascii")
        return client.post(
            reverse("oauth2_provider:token"),
            {"grant_type": "authorization_code", "code": grant.code, "redirect_uri": redirect_uri},
            HTTP_AUTHORIZATION=f"Basic {credentials}",
        )

    return exchange


@pytest.mark.django_db
def test_oidc_exchange_requires_signing_algorithm(client, exchange_code):
    client.raise_request_exception = False

    response = exchange_code("openid email")

    assert response.status_code == 400
    assert response.json() == {
        "error": "unauthorized_client",
        "error_description": "Set the application's Algorithm to RS256 in the OAuth admin to enable OpenID Connect.",
    }


@pytest.mark.django_db
def test_oidc_exchange_with_rs256(settings, exchange_code):
    signing_key = jwk.JWK.generate(kty="RSA", size=2048)
    settings.OAUTH2_PROVIDER = {
        **settings.OAUTH2_PROVIDER,
        "OIDC_RSA_PRIVATE_KEY": signing_key.export_to_pem(private_key=True, password=None).decode("ascii"),
    }

    response = exchange_code("openid email", algorithm=Application.RS256_ALGORITHM)

    assert response.status_code == 200
    assert "id_token" in response.json()


@pytest.mark.django_db
def test_oauth_exchange_without_signing_algorithm(exchange_code):
    response = exchange_code("membership email")

    assert response.status_code == 200
    assert "access_token" in response.json()
    assert "id_token" not in response.json()
