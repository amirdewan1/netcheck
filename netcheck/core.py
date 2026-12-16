"""Network checks, independent of the desktop interface."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import http.client
import ipaddress
import re
import socket
import ssl
import time
from typing import Callable


@dataclass(frozen=True)
class Target:
    host: str
    port: int = 443
    protocol: str = "https"


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    duration_ms: float
    detail: str


def validate_target(host: str, port: int | str, protocol: str) -> Target:
    """Accept one host or IP, never a URL, wildcard or network range."""
    host = host.strip().rstrip('.')
    if not host or len(host) > 253:
        raise ValueError('Enter a valid hostname or IP address.')
    try:
        host = str(ipaddress.ip_address(host))
    except ValueError:
        try:
            host = host.encode('idna').decode('ascii').lower()
        except UnicodeError as exc:
            raise ValueError('Invalid hostname.') from exc
        if len(host) > 253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', p) for p in host.split('.')):
            raise ValueError('Enter a hostname only, e.g. example.com, or an IP address.')
    try:
        port = int(port)
    except (ValueError, TypeError) as exc:
        raise ValueError('Port must be a number between 1 and 65535.') from exc
    if not 1 <= port <= 65535:
        raise ValueError('Port must be between 1 and 65535.')
    if protocol not in ('https', 'http', 'tcp'):
        raise ValueError('Choose HTTPS, HTTP or TCP only.')
    return Target(host, port, protocol)


def timed(name: str, action: Callable[[], tuple[str, str]]) -> Check:
    start = time.perf_counter()
    try:
        status, detail = action()
    except (OSError, ValueError, http.client.HTTPException) as exc:
        status, detail = 'FAIL', f'{type(exc).__name__}: {exc}'
    return Check(name, status, round((time.perf_counter() - start) * 1000, 1), detail)


def dns_check(target: Target) -> tuple[str, str]:
    records = socket.getaddrinfo(target.host, target.port, type=socket.SOCK_STREAM)
    ips = sorted({item[4][0] for item in records})
    return ('PASS', ', '.join(ips)) if ips else ('FAIL', 'No addresses returned.')


def tcp_check(target: Target, timeout: float) -> tuple[str, str]:
    with socket.create_connection((target.host, target.port), timeout=timeout) as conn:
        return 'PASS', f'Connected to {conn.getpeername()[0]} on port {target.port}.'


def tls_check(target: Target, timeout: float) -> tuple[str, str]:
    # Use the operating system's trusted CA store; never disable certificate checks.
    context = ssl.create_default_context()
    with socket.create_connection((target.host, target.port), timeout=timeout) as raw:
        with context.wrap_socket(raw, server_hostname=target.host) as conn:
            certificate = conn.getpeercert()
            expires = certificate.get('notAfter', '')
            days = int((ssl.cert_time_to_seconds(expires) - time.time()) / 86400) if expires else None
            detail = f'{conn.version()}; certificate verified'
            if days is not None:
                detail += f'; expires in {days} days'
            return ('WARN' if days is not None and days < 30 else 'PASS', detail)


def http_check(target: Target, timeout: float) -> tuple[str, str]:
    # Request only the headers of the root page. Do not follow redirects.
    cls = http.client.HTTPSConnection if target.protocol == 'https' else http.client.HTTPConnection
    conn = cls(target.host, target.port, timeout=timeout)
    try:
        conn.request('HEAD', '/', headers={'User-Agent': 'NetCheck/1.0'})
        response = conn.getresponse()
        code = response.status
        status = 'PASS' if 200 <= code < 400 else ('WARN' if code < 500 else 'FAIL')
        return status, f'HTTP {code} {response.reason}. No redirects followed.'
    finally:
        conn.close()


def diagnose(target: Target, timeout: float = 4.0, on_result=None) -> dict:
    """Run a fixed set of checks, skipping dependent checks after a failure."""
    target = validate_target(target.host, target.port, target.protocol)
    if not 0.1 <= timeout <= 30:
        raise ValueError('Timeout must be between 0.1 and 30 seconds.')
    checks: list[Check] = []

    def add(check: Check):
        checks.append(check)
        if on_result:
            on_result(check)

    add(timed('DNS', lambda: dns_check(target)))
    if checks[-1].status == 'FAIL':
        add(Check('TCP', 'SKIP', 0, 'DNS lookup failed.'))
    else:
        add(timed('TCP', lambda: tcp_check(target, timeout)))
    tcp_ok = checks[-1].status == 'PASS'
    tls_ok = True
    if target.protocol == 'https':
        add(timed('TLS', lambda: tls_check(target, timeout)) if tcp_ok else Check('TLS', 'SKIP', 0, 'TCP connection failed.'))
        tls_ok = checks[-1].status in ('PASS', 'WARN')
    if target.protocol != 'tcp':
        add(timed('HTTP', lambda: http_check(target, timeout)) if tcp_ok and tls_ok else Check('HTTP', 'SKIP', 0, 'Connection prerequisite failed.'))
    return {'target': asdict(target), 'timestamp': datetime.now(timezone.utc).isoformat(), 'demo': False, 'checks': [asdict(c) for c in checks]}


def advice(report: dict) -> str:
    """A short next-step recommendation, not a definitive root-cause diagnosis."""
    checks = {c['name']: c for c in report['checks']}
    if checks.get('DNS', {}).get('status') == 'FAIL':
        return 'Check the hostname, DNS configuration and network connectivity.'
    if checks.get('TCP', {}).get('status') == 'FAIL':
        return 'Check whether the service is listening on this port and whether a firewall or routing issue is blocking access.'
    if checks.get('TLS', {}).get('status') == 'FAIL':
        return 'Check the certificate chain, hostname, system clock and server TLS configuration.'
    if checks.get('HTTP', {}).get('status') in ('WARN', 'FAIL'):
        return 'The host responded or was reachable, but the application check needs investigation. Review the HTTP result and service logs.'
    if checks.get('TLS', {}).get('status') == 'WARN':
        return 'The certificate expires soon. Arrange renewal before the expiry date.'
    return 'All executed checks passed. If the issue persists, reproduce the user’s exact request and review application logs.'


def demo_report() -> dict:
    """Clearly labelled fixture for demonstrations without a network connection."""
    return {'target': {'host': 'portal.example.test', 'port': 443, 'protocol': 'https'},
            'timestamp': datetime.now(timezone.utc).isoformat(), 'demo': True,
            'checks': [asdict(c) for c in [Check('DNS', 'PASS', 18.4, '192.0.2.10 (example address)'), Check('TCP', 'PASS', 24.8, 'Connected on port 443.'), Check('TLS', 'WARN', 53.1, 'TLSv1.3; certificate verified; expires in 12 days'), Check('HTTP', 'PASS', 61.7, 'HTTP 200 OK.')]]}
