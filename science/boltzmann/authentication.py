"""Read-only token verification and account details; never retain a token in results."""

from dataclasses import dataclass
import json
import math

import requests

AUTHENTICATE_URL = "https://nodejsdev.grsmano.shop/api/agent-authenticate"
PLATFORM_URL = "https://app.boltzmann.co/home"
TIMEOUT_SECONDS = 15
MAX_RESPONSE_BYTES = 64 * 1024
# A certificate this machine does not trust fails the same way on every attempt; other TLS
# alerts are transient. Mirrors the markers the agent's own classifier uses for model routes.
_UNTRUSTED_CERTIFICATE_MARKERS = (
    "certificate verify failed", "certificate_verify_failed", "unable to get local issuer certificate",
    "self signed certificate", "self-signed certificate", "certificate has expired",
)


class CredentialVerificationError(PermissionError):
    """A read-only key check failed before any profile changes were published."""


class VerificationUnavailable(ConnectionError):
    """The verification service gave no credential verdict, so nothing was sent.

    Transport-shaped on purpose: the agent's own recovery stays available. The
    verifier's HTTP status is kept off ``status_code`` because no model request was
    made and the agent reads that attribute as the model API's response status.
    """

    # What an interrupted operation is told. Login copy is separate: it speaks about a
    # key that was not saved, while this speaks about work that did not start.
    _CAUSES = {
        "timeout": "Boltzmann's verification service did not answer in time.",
        "connection": "Boltzmann's verification service could not be reached.",
        "tls": "Boltzmann's verification service presented a certificate this computer does not trust.",
        "rate_limit": "Boltzmann's verification service rate-limited the check (HTTP {status}).",
        "server_error": "Boltzmann's verification service did not succeed (HTTP {status}).",
        "http_error": "Boltzmann's verification service answered with an unexpected status (HTTP {status}).",
        "invalid_response": "Boltzmann's verification service returned an unreadable response.",
        "not_confirmed": "Boltzmann's verification service returned an unexpected response.",
        "response_too_large": "Boltzmann's verification service returned an oversized response.",
    }
    # Retrying cannot change these; every other cause is treated as transient.
    _DETERMINISTIC = frozenset({"tls", "http_error", "response_too_large"})

    def __init__(self, result):
        self.failure_kind = result.failure_kind or "invalid_response"
        self.http_status = result.status_code
        self.retryable = self.failure_kind not in self._DETERMINISTIC
        cause = self._CAUSES.get(self.failure_kind, self._CAUSES["invalid_response"])
        super().__init__(f"{cause.format(status=result.status_code)} Credential validity could not be "
                         "established. The requested operation was not started; existing jobs are unchanged.")


@dataclass(frozen=True)
class AuthenticationResult:
    authenticated: bool
    message: str
    email: str | None = None
    credits: int | float | None = None
    frozen_credits: int | float | None = None
    failure_kind: str = ''
    status_code: int | None = None

    def account_panel(self,*,details=''):
        from rich.panel import Panel
        from rich.text import Text
        if not self.authenticated:
            return Panel(Text(self.message),title='Boltzmann login failed',border_style='red',expand=False)
        credits=f"{self.credits:,.2f}" if self.credits is not None else 'not provided by the service'
        frozen=f"{self.frozen_credits:,.2f}" if self.frozen_credits is not None else 'not provided by the service'
        body=Text('Successfully authenticated with Boltzmann.\n\n',style='bold')
        body.append(f"Email: {self.email or 'not provided by the service'}\n",style='bold')
        body.append(f'Available credits: {credits}\n',style='bold')
        body.append(f'Frozen credits: {frozen}',style='bold')
        if details:body.append('\n\n'+details)
        return Panel(body,title='✓ Boltzmann account',border_style='green',padding=(1,2),expand=False)

    def account_summary(self):
        if not self.authenticated:return self.message
        from io import StringIO
        import shutil
        from rich.console import Console
        output=StringIO()
        # Plain framing also works in transports that sanitize terminal controls.
        console=Console(file=output,force_terminal=False,color_system=None,
            width=min(80,shutil.get_terminal_size((80,24)).columns),highlight=False)
        console.print(self.account_panel())
        return '\n'+output.getvalue().rstrip('\n')+'\n'


def _credit(value):
    if type(value) is int:
        return value if value >= 0 else None
    return value if type(value) is float and value >= 0 and math.isfinite(value) else None


def authenticate(token, *, endpoint=AUTHENTICATE_URL):
    if not isinstance(token, str) or not token.strip():
        return AuthenticationResult(False, "No Boltzmann API key was supplied. Nothing was saved.", failure_kind='missing_key')
    token = token.strip()
    status = None
    try:
        # GET with a JSON body is this service's explicit contract. Do not move
        # credentials into a query string, follow redirects, or retry elsewhere.
        with requests.get(endpoint, json={"apiToken": token},
                          headers={"Accept": "application/json", "Content-Type": "application/json"},
                          timeout=TIMEOUT_SECONDS, allow_redirects=False, stream=True) as response:
            status = response.status_code
            if status in {401, 403}:
                return AuthenticationResult(False, "Boltzmann rejected the API key. Check the key and try again. Nothing was saved.",
                                            failure_kind='rejected', status_code=status)
            if status != 200:
                # 408 is the service asking for the request again, not a refusal of it.
                kind = ('rate_limit' if status == 429
                        else 'server_error' if status >= 500 or status == 408 else 'http_error')
                return AuthenticationResult(False, f"Boltzmann verification did not succeed (HTTP {status}). No redirect or fallback was attempted. Nothing was saved.",
                                            failure_kind=kind, status_code=status)
            chunks, size = [], 0
            for chunk in response.iter_content(chunk_size=8192):
                size += len(chunk)
                if size > MAX_RESPONSE_BYTES:
                    return AuthenticationResult(False, "Boltzmann verification response exceeded the inspection limit. Nothing was saved.",
                                                failure_kind='response_too_large', status_code=status)
                chunks.append(chunk)
            payload = json.loads(b"".join(chunks))
    except requests.exceptions.Timeout:
        return AuthenticationResult(False, "Boltzmann verification timed out. No automatic retry was attempted. Nothing was saved.",
                                    failure_kind='timeout', status_code=status)
    except requests.exceptions.SSLError as error:
        # Only the fixed cause text is kept; the transport's own message is not shown.
        untrusted = any(marker in str(error).lower() for marker in _UNTRUSTED_CERTIFICATE_MARKERS)
        if untrusted:
            return AuthenticationResult(False, "Boltzmann verification failed certificate validation. Nothing was saved.",
                                        failure_kind='tls', status_code=status)
        return AuthenticationResult(False, "Boltzmann verification connection failed. Nothing was saved.",
                                    failure_kind='connection', status_code=status)
    except requests.exceptions.RequestException:
        return AuthenticationResult(False, "Boltzmann verification connection failed. Nothing was saved.",
                                    failure_kind='connection', status_code=status)
    except (ValueError, UnicodeError):
        return AuthenticationResult(False, "Boltzmann verification returned an invalid response. Nothing was saved.",
                                    failure_kind='invalid_response', status_code=status)
    if not isinstance(payload, dict) or payload.get("success") is not True:
        return AuthenticationResult(False, "Boltzmann did not confirm authentication. Check the key and try again. Nothing was saved.",
                                    failure_kind='not_confirmed', status_code=status)
    email = payload.get("email")
    if isinstance(email, str):
        # Account fields are untrusted terminal data, never markup/instructions.
        email = "".join(c for c in email.replace(token, "[redacted]") if c.isprintable())[:254]
    else:
        email = None
    return AuthenticationResult(True, "Authentication successful", email,
                                _credit(payload.get("credits")), _credit(payload.get("freezedCredits")))
