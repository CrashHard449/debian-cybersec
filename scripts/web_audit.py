#!/usr/bin/env python3
"""
WebRecon & Security Audit Tool (Debian CyberSec Edition)
Performs passive & non-destructive HTTP/TLS/DNS/Header checks on a local or remote web target
and generates a clean, human-readable .txt report.

Disclaimer: Run only against targets you own or have explicit authorization to test.
"""

import os
import re
import socket
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

EXPECTED_HEADERS = {
    "Strict-Transport-Security": {
        "severity": "MEDIUM",
        "desc": "HSTS is missing. Browsers are not forced to use HTTPS, increasing downgrade/MiTM risk."
    },
    "Content-Security-Policy": {
        "severity": "MEDIUM",
        "desc": "CSP is missing. Increases exposure to Cross-Site Scripting (XSS) and unauthorized script injection."
    },
    "X-Frame-Options": {
        "severity": "LOW",
        "desc": "X-Frame-Options is missing. The site may be embedded in an iframe (Clickjacking risk)."
    },
    "X-Content-Type-Options": {
        "severity": "LOW",
        "desc": "X-Content-Type-Options (nosniff) is missing. Browsers may MIME-sniff responses away from declared content-type."
    },
    "Referrer-Policy": {
        "severity": "INFO",
        "desc": "Referrer-Policy is not explicitly set. Full URLs might leak in Referer headers."
    },
    "Permissions-Policy": {
        "severity": "INFO",
        "desc": "Permissions-Policy is missing. Browser features (camera, mic, geolocation) are not explicitly restricted."
    }
}

SENSITIVE_PATHS = [
    ("/robots.txt", "INFO", "Robots exclusion file found (check for disallowed admin/private paths)."),
    ("/sitemap.xml", "INFO", "XML Sitemap exposed."),
    ("/.env", "HIGH", "Exposed .env file! May contain database passwords, API keys, or secrets."),
    ("/.git/HEAD", "HIGH", "Exposed .git repository! Attackers may download full source code."),
    ("/.htaccess", "MEDIUM", "Exposed .htaccess configuration file."),
    ("/phpinfo.php", "MEDIUM", "Exposed phpinfo() page revealing server internals and environment variables."),
    ("/server-status", "LOW", "Apache server-status page accessible."),
    ("/admin", "INFO", "Admin endpoint reachable (ensure strong authentication & rate-limiting)."),
    ("/login", "INFO", "Login endpoint reachable (ensure HTTPS and brute-force protection)."),
    ("/backup.zip", "HIGH", "Publicly accessible backup archive detected!"),
]

COMMON_WEB_PORTS = [80, 443, 8080, 8443, 3000, 5000, 8000]

def normalize_target(raw_input: str):
    target = raw_input.strip()
    if not target.startswith(("http://", "https://")):
        if target.startswith(("localhost", "127.", "192.168.", "10.", "172.")):
            target = "http://" + target
        else:
            target = "https://" + target
    parsed = urllib.parse.urlparse(target)
    scheme = parsed.scheme
    hostname = parsed.hostname
    port = parsed.port or (443 if scheme == "https" else 80)
    base_url = f"{scheme}://{hostname}" + (f":{parsed.port}" if parsed.port else "")
    return base_url, hostname, port, scheme

def resolve_dns(hostname: str):
    ips = []
    try:
        infos = socket.getaddrinfo(hostname, None)
        for info in infos:
            ip = info[4][0]
            if ip not in ips:
                ips.append(ip)
    except socket.gaierror as e:
        return [], str(e)
    return ips, None

def scan_web_ports(hostname: str):
    open_ports = []
    for port in COMMON_WEB_PORTS:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1.0)
        try:
            if sock.connect_ex((hostname, port)) == 0:
                open_ports.append(port)
        except Exception:
            pass
        finally:
            sock.close()
    return open_ports

def inspect_tls(hostname: str, port: int = 443):
    findings = []
    cert_info = {}
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((hostname, port), timeout=4.0) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                protocol = ssock.version()
                cipher = ssock.cipher()
                cert_info["protocol"] = protocol
                cert_info["cipher"] = cipher[0] if cipher else "Unknown"
                subject = dict(x[0] for x in cert.get("subject", ()))
                issuer = dict(x[0] for x in cert.get("issuer", ()))
                cert_info["common_name"] = subject.get("commonName", "N/A")
                cert_info["issuer"] = issuer.get("organizationName", issuer.get("commonName", "N/A"))
                not_after_str = cert.get("notAfter")
                if not_after_str:
                    exp_date = datetime.strptime(not_after_str, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                    days_left = (exp_date - datetime.now(timezone.utc)).days
                    cert_info["expires"] = f"{exp_date.strftime('%Y-%m-%d')} ({days_left} days left)"
                    if days_left < 0:
                        findings.append(("HIGH", f"TLS certificate EXPIRED {abs(days_left)} days ago!"))
                    elif days_left < 14:
                        findings.append(("MEDIUM", f"TLS certificate expires soon ({days_left} days left)."))
                if protocol in ("TLSv1", "TLSv1.1", "SSLv3"):
                    findings.append(("HIGH", f"Outdated/insecure TLS protocol in use: {protocol}"))
    except ssl.SSLCertVerificationError as e:
        findings.append(("HIGH", f"TLS certificate verification failed: {e.reason}"))
    except Exception as e:
        findings.append(("INFO", f"TLS inspection skipped or unavailable on port {port}: {e}"))
    return cert_info, findings

def fetch_url(url: str, method: str = "GET", timeout: float = 5.0):
    req = urllib.request.Request(
        url,
        method=method,
        headers={"User-Agent": "DebianCyberSec-Audit/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(32768).decode("utf-8", errors="ignore") if method == "GET" else ""
            return resp.status, dict(resp.headers), body, resp.geturl()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), "", url
    except Exception:
        return None, {}, "", url

def analyze_http(base_url: str):
    findings = []
    meta = {}
    status, headers, body, final_url = fetch_url(base_url, method="GET")
    if status is None:
        if base_url.startswith("https://"):
            http_fallback = "http://" + base_url[len("https://"):]
            status, headers, body, final_url = fetch_url(http_fallback, method="GET")
            if status is not None:
                base_url = http_fallback
                findings.append(("MEDIUM", "Target does not support HTTPS; fell back to unencrypted HTTP."))
    if status is None:
        return None, {}, [("HIGH", f"Could not establish HTTP/HTTPS connection to {base_url}.")]
    meta["final_url"] = final_url
    meta["status_code"] = status
    if final_url.startswith("http://"):
        findings.append(("MEDIUM", "Site is served over unencrypted HTTP (traffic can be sniffed/modified via MiTM)."))
    lower_headers = {k.lower(): v for k, v in headers.items()}
    server_hdr = lower_headers.get("server")
    powered_by = lower_headers.get("x-powered-by")
    meta["server"] = server_hdr or "Hidden"
    meta["x_powered_by"] = powered_by or "Hidden"
    if server_hdr and re.search(r"\d+\.\d+", server_hdr):
        findings.append(("LOW", f"Server header discloses exact version: '{server_hdr}' (helps attackers find known CVEs)."))
    if powered_by:
        findings.append(("LOW", f"X-Powered-By header exposes backend stack: '{powered_by}'."))
    for hdr_name, info in EXPECTED_HEADERS.items():
        if hdr_name.lower() not in lower_headers:
            if hdr_name == "Strict-Transport-Security" and not final_url.startswith("https://"):
                continue
            findings.append((info["severity"], f"Missing Header [{hdr_name}]: {info['desc']}"))
    set_cookie = lower_headers.get("set-cookie", "")
    if set_cookie:
        if "httponly" not in set_cookie.lower():
            findings.append(("MEDIUM", "Session/Cookie missing 'HttpOnly' flag (accessible via JavaScript if XSS exists)."))
        if final_url.startswith("https://") and "secure" not in set_cookie.lower():
            findings.append(("MEDIUM", "Cookie set over HTTPS without 'Secure' flag."))
    if "<title>Index of /" in body or "Directory listing for /" in body:
        findings.append(("MEDIUM", "Open Directory Listing enabled on web root!"))
    lower_body = body.lower()
    if final_url.startswith("http://") and ("type=\"password\"" in lower_body or "type='password'" in lower_body):
        findings.append(("HIGH", "Password input field detected on an unencrypted HTTP page!"))
    clean_base = final_url.rstrip("/")
    for path, sev, desc in SENSITIVE_PATHS:
        p_status, _, p_body, _ = fetch_url(clean_base + path, method="GET", timeout=3.0)
        if p_status == 200:
            if path == "/.env" and "=" not in p_body:
                continue
            if path == "/.git/HEAD" and "ref:" not in p_body:
                continue
            findings.append((sev, f"Accessible Path [{path}] (HTTP 200): {desc}"))
    return meta, headers, findings

def save_report(hostname: str, report_text: str) -> str:
    os.makedirs("reports", exist_ok=True)
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", hostname)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = os.path.join("reports", f"audit_{safe_name}_{timestamp}.txt")
    with open(filename, "w", encoding="utf-8") as f:
        f.write(report_text)
    return filename

def build_report(raw_target, base_url, hostname, ips, open_ports, cert_info, meta, all_findings):
    severity_order = {"HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
    sorted_findings = sorted(all_findings, key=lambda x: severity_order.get(x[0], 99))
    counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0, "INFO": 0}
    for sev, _ in sorted_findings:
        if sev in counts:
            counts[sev] += 1
    lines = []
    lines.append("=" * 72)
    lines.append("                WEB SECURITY & RECONNAISSANCE REPORT")
    lines.append("=" * 72)
    lines.append(f"Scan Date      : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"Target Input   : {raw_target}")
    lines.append(f"Resolved URL   : {meta.get('final_url', base_url)}")
    lines.append(f"Hostname       : {hostname}")
    lines.append(f"IP Address(es) : {', '.join(ips) if ips else 'Resolution failed'}")
    lines.append(f"Open Web Ports : {', '.join(map(str, open_ports)) if open_ports else 'None detected in common list'}")
    lines.append("-" * 72)
    lines.append("SUMMARY OF FINDINGS")
    lines.append(f"  [HIGH]   : {counts['HIGH']}")
    lines.append(f"  [MEDIUM] : {counts['MEDIUM']}")
    lines.append(f"  [LOW]    : {counts['LOW']}")
    lines.append(f"  [INFO]   : {counts['INFO']}")
    lines.append("=" * 72)
    lines.append("")
    lines.append("1. SERVER & HTTP OVERVIEW")
    lines.append("-" * 72)
    if meta:
        lines.append(f"  HTTP Status    : {meta.get('status_code', 'N/A')}")
        lines.append(f"  Server Banner  : {meta.get('server', 'Hidden')}")
        lines.append(f"  X-Powered-By   : {meta.get('x_powered_by', 'Hidden')}")
    else:
        lines.append("  No HTTP response received.")
    lines.append("")
    lines.append("2. TLS / SSL CERTIFICATE DETAILS")
    lines.append("-" * 72)
    if cert_info:
        lines.append(f"  Protocol       : {cert_info.get('protocol', 'N/A')}")
        lines.append(f"  Cipher Suite   : {cert_info.get('cipher', 'N/A')}")
        lines.append(f"  Common Name    : {cert_info.get('common_name', 'N/A')}")
        lines.append(f"  Issuer         : {cert_info.get('issuer', 'N/A')}")
        lines.append(f"  Expiration     : {cert_info.get('expires', 'N/A')}")
    else:
        lines.append("  No TLS certificate inspected (target may be HTTP-only).")
    lines.append("")
    lines.append("3. SECURITY FINDINGS & RECOMMENDATIONS")
    lines.append("-" * 72)
    if not sorted_findings:
        lines.append("  [+] No obvious misconfigurations or missing headers detected.")
    else:
        for idx, (sev, message) in enumerate(sorted_findings, 1):
            lines.append(f"  {idx:02d}. [{sev:<6}] {message}")
    lines.append("")
    lines.append("=" * 72)
    lines.append("End of Report - Generated by Debian CyberSec Web Audit Script")
    lines.append("=" * 72)
    return chr(10).join(lines)

def main():
    print("=" * 60)
    print("        WEB SECURITY & RECONNAISSANCE AUDIT TOOL")
    print("=" * 60)
    print("[!] Only scan websites/servers you own or have permission to test." + chr(10))
    if len(sys.argv) > 1:
        raw_target = sys.argv[1]
    else:
        raw_target = input("Enter target website or local IP (e.g., example.com or 192.168.1.50:8080): ").strip()
    if not raw_target:
        print("[-] No target provided. Exiting.")
        sys.exit(1)
    base_url, hostname, port, scheme = normalize_target(raw_target)
    print(chr(10) + f"[*] Target normalized to: {base_url}")
    print("[*] Resolving DNS / IP address...")
    ips, dns_err = resolve_dns(hostname)
    if dns_err:
        print(f"[-] DNS resolution failed: {dns_err}")
        sys.exit(1)
    print(f"[+] Resolved IP(s): {', '.join(ips)}")
    print("[*] Scanning common web ports...")
    open_ports = scan_web_ports(hostname)
    print(f"[+] Open web ports: {open_ports if open_ports else 'None'}")
    all_findings = []
    cert_info = {}
    if scheme == "https" or 443 in open_ports or 8443 in open_ports:
        tls_port = port if scheme == "https" else (443 if 443 in open_ports else 8443)
        print(f"[*] Inspecting TLS/SSL certificate on port {tls_port}...")
        cert_info, tls_findings = inspect_tls(hostname, tls_port)
        all_findings.extend(tls_findings)
    print("[*] Analyzing HTTP headers, cookies, and common sensitive paths...")
    meta, _, http_findings = analyze_http(base_url)
    all_findings.extend(http_findings)
    report_text = build_report(raw_target, base_url, hostname, ips, open_ports, cert_info, meta or {}, all_findings)
    report_path = save_report(hostname, report_text)
    print(chr(10) + report_text)
    print(chr(10) + f"[+] Report saved successfully to: {report_path}")

if __name__ == "__main__":
    main()
