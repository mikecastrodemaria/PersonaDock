"""Outbound URL validation for the public (cloud) deployment.

On a shared server, a visitor-supplied Ollama URL makes the SERVER issue HTTP
requests. Only public HTTPS hosts are accepted there, so the field cannot be
used to probe the hosting provider's internal network.
"""

import ipaddress
import socket
from typing import Tuple
from urllib.parse import urlparse


def validate_public_url(url: str) -> Tuple[bool, str]:
    """Return ``(ok, reason)``; ok only for an https URL resolving to public IPs."""
    try:
        parsed = urlparse((url or "").strip())
    except ValueError:
        return False, "URL invalide."
    if parsed.scheme != "https":
        return False, "Sur la démo en ligne, seule une URL **https** publique est acceptée (ex. tunnel Cloudflare)."
    if parsed.username or parsed.password:
        return False, "Les identifiants dans l'URL ne sont pas acceptés."
    host = parsed.hostname
    if not host:
        return False, "URL invalide : hôte manquant."
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        return False, f"Hôte introuvable : {host}"
    addresses = {info[4][0] for info in infos}
    if not addresses:
        return False, f"Hôte introuvable : {host}"
    for addr in addresses:
        try:
            ip = ipaddress.ip_address(addr.split("%")[0])
        except ValueError:
            return False, "Adresse non reconnue."
        if not ip.is_global:
            return False, "Cette adresse n'est pas publique : elle est refusée sur la démo en ligne."
    return True, ""
