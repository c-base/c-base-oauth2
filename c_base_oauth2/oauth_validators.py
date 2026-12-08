from oauth2_provider.oauth2_validators import OAuth2Validator
from oauthlib.oauth2 import UnauthorizedClientError


class MissingSigningAlgorithmError(UnauthorizedClientError):
    description = "Set the application's Algorithm to RS256 in the OAuth admin to enable OpenID Connect."

    @property
    def headers(self):
        return {
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
            "Pragma": "no-cache",
        }


class CustomOAuth2Validator(OAuth2Validator):
    def finalize_id_token(self, id_token, token, token_handler, request):
        if not request.client.algorithm:
            raise MissingSigningAlgorithmError(request=request)
        return super().finalize_id_token(id_token, token, token_handler, request)

    def get_oidc_claims(self, token, token_handler, request):
        scopes = request.scopes
        if request.access_token is not None and request.access_token.scope is not None:
            scopes = request.access_token.scope.split()

        claims = {
            "sub": request.user.username,
            "nickname": request.user.username,
            "preferred_username": request.user.username,
        }

        if 'email' in scopes and request.user.email:
            claims["email"] = request.user.email
            claims["email_verified"] = True

        if 'groups' in scopes:
            claims["groups"] = [str(group) for group in request.user.groups.all()]

        return claims
