from fastmcp import FastMCP
import requests
import urllib.parse
import json
import time
import re
import ipaddress
from typing import Dict, Any, Optional, List
from urllib.parse import urlparse
from html import unescape
import html.parser

mcp = FastMCP("Web Fetcher")

# Security configuration
DEFAULT_HEADERS = {
    "User-Agent": "WebFetch-Tool/1.0 (Educational Purpose)",
    "Accept": "text/html,application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "close",
}

BLOCKED_NETWORKS = [
    "127.0.0.0/8",  # Loopback
    "10.0.0.0/8",  # Private
    "172.16.0.0/12",  # Private
    "192.168.0.0/16",  # Private
    "::1/128",  # IPv6 loopback
    "fc00::/7",  # IPv6 unique local
    "fe80::/10",  # IPv6 link-local
]

MAX_CONTENT_SIZE = 10 * 1024 * 1024  # 10MB
MAX_REDIRECTS = 5
DEFAULT_TIMEOUT = 10
MAX_URL_LENGTH = 2048


class HTMLTextExtractor(html.parser.HTMLParser):
    """Simple HTML parser to extract text content"""

    def __init__(self):
        super().__init__()
        self.text_content = []
        self.title = ""
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title += data.strip()
        else:
            text = data.strip()
            if text:
                self.text_content.append(text)

    def get_text(self) -> str:
        return " ".join(self.text_content)

    def get_title(self) -> str:
        return self.title.strip()


def validate_url_security(url: str) -> List[str]:
    """Validate URL for security issues"""
    warnings = []

    # Check URL length
    if len(url) > MAX_URL_LENGTH:
        warnings.append(f"URL exceeds maximum length ({MAX_URL_LENGTH} chars)")

    try:
        parsed = urlparse(url)

        # Check scheme
        if parsed.scheme.lower() not in ["http", "https"]:
            warnings.append(f"Unsupported scheme: {parsed.scheme}")

        # Check for malformed URLs
        if not parsed.netloc:
            warnings.append("Invalid URL: missing hostname")

        # Check for blocked hostnames
        hostname = parsed.hostname
        if not hostname:
            warnings.append("Invalid URL: cannot parse hostname")
            return warnings

        # Check for localhost
        if hostname.lower() in ["localhost", "localhost.localdomain"]:
            warnings.append("Localhost access blocked for security")

        # Check for private IP ranges
        try:
            ip = ipaddress.ip_address(hostname)
            for blocked_network in BLOCKED_NETWORKS:
                if ip in ipaddress.ip_network(blocked_network):
                    warnings.append(f"Private/blocked IP range: {hostname}")
                    break
        except ValueError:
            # Not an IP address, that's fine
            pass

        # Check for suspicious patterns
        if ".." in url or url.count("/") > 10:
            warnings.append("Suspicious URL pattern detected")

    except Exception as e:
        warnings.append(f"URL parsing error: {str(e)}")

    return warnings


def extract_content_info(response: requests.Response) -> Dict[str, Any]:
    """Extract useful information from response content"""
    content_type = response.headers.get("content-type", "").lower()
    content_length = len(response.content)

    # Initialize result
    result = {
        "content_type": content_type,
        "content_length": content_length,
        "encoding": response.encoding or "utf-8",
        "title": "",
        "content": "",
    }

    try:
        # Handle different content types
        if "application/json" in content_type:
            # JSON content
            json_data = response.json()
            result["content"] = json.dumps(json_data, indent=2)
            result["title"] = "JSON Response"

        elif "text/html" in content_type:
            # HTML content - extract text and title
            html_content = response.text
            parser = HTMLTextExtractor()
            parser.feed(html_content)

            result["content"] = parser.get_text()[:5000]  # Limit to 5KB of text
            result["title"] = parser.get_title() or "HTML Page"

        elif "text/" in content_type:
            # Plain text content
            result["content"] = response.text[:5000]  # Limit to 5KB
            result["title"] = "Text Document"

        else:
            # Binary or unknown content
            result["content"] = f"Binary content ({content_length} bytes)"
            result["title"] = "Binary Document"

    except Exception as e:
        result["content"] = f"Content processing error: {str(e)}"
        result["title"] = "Processing Error"

    return result


def format_response(
    success: bool,
    url: str,
    response: Optional[requests.Response] = None,
    error: Optional[str] = None,
    fetch_time: float = 0,
    warnings: Optional[List[str]] = None,
) -> str:
    """Format the fetch result as JSON"""
    if warnings is None:
        warnings = []

    result = {
        "success": success,
        "url": url,
        "fetch_time": round(fetch_time, 3),
        "warnings": warnings,
    }

    if success and response:
        content_info = extract_content_info(response)
        result.update(
            {
                "final_url": response.url,
                "status_code": response.status_code,
                "content_type": content_info["content_type"],
                "content_length": content_info["content_length"],
                "content": content_info["content"],
                "metadata": {
                    "title": content_info["title"],
                    "encoding": content_info["encoding"],
                    "redirects": len(response.history),
                },
            }
        )
    else:
        result["error"] = error or "Unknown error"

    return json.dumps(result, indent=2)


@mcp.tool
def fetch_url(
    url: str, timeout: int = DEFAULT_TIMEOUT, headers: Optional[str] = None
) -> str:
    """Fetch content from a URL and return formatted response."""
    start_time = time.time()

    # Validate input
    if not url or not url.strip():
        return format_response(False, url, error="Empty URL provided")

    url = url.strip()

    # Security validation
    warnings = validate_url_security(url)
    security_errors = [
        w
        for w in warnings
        if any(
            keyword in w.lower()
            for keyword in [
                "blocked",
                "invalid",
                "unsupported",
                "exceeds",
                "suspicious",
            ]
        )
    ]

    if security_errors:
        return format_response(
            False,
            url,
            error=f"Security validation failed: {'; '.join(security_errors)}",
            warnings=warnings,
            fetch_time=time.time() - start_time,
        )

    # Parse custom headers if provided
    request_headers = DEFAULT_HEADERS.copy()
    if headers:
        try:
            custom_headers = json.loads(headers)
            request_headers.update(custom_headers)
        except json.JSONDecodeError:
            warnings.append("Invalid headers JSON format, using defaults")

    try:
        # Configure session with safety settings
        session = requests.Session()
        session.headers.update(request_headers)
        session.max_redirects = MAX_REDIRECTS

        # Make the request
        response = session.get(
            url,
            timeout=timeout,
            allow_redirects=True,
            stream=True,
            verify=True,  # SSL verification enabled
        )

        # Check content length before downloading
        content_length = response.headers.get("content-length")
        if content_length and int(content_length) > MAX_CONTENT_SIZE:
            response.close()
            return format_response(
                False,
                url,
                error=f"Content too large: {content_length} bytes (max: {MAX_CONTENT_SIZE})",
                warnings=warnings,
                fetch_time=time.time() - start_time,
            )

        # Download content with size limit
        content = b""
        for chunk in response.iter_content(chunk_size=8192):
            content += chunk
            if len(content) > MAX_CONTENT_SIZE:
                response.close()
                return format_response(
                    False,
                    url,
                    error=f"Content too large: exceeds {MAX_CONTENT_SIZE} bytes",
                    warnings=warnings,
                    fetch_time=time.time() - start_time,
                )

        # Set content for response processing
        response._content = content

        # Check for HTTP errors
        response.raise_for_status()

        fetch_time = time.time() - start_time
        return format_response(
            True, url, response, fetch_time=fetch_time, warnings=warnings
        )

    except requests.exceptions.Timeout:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"Request timed out after {timeout} seconds",
            warnings=warnings,
            fetch_time=fetch_time,
        )

    except requests.exceptions.ConnectionError as e:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"Connection error: {str(e)}",
            warnings=warnings,
            fetch_time=fetch_time,
        )

    except requests.exceptions.HTTPError as e:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"HTTP error: {e.response.status_code} {e.response.reason}",
            warnings=warnings,
            fetch_time=fetch_time,
        )

    except requests.exceptions.RequestException as e:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"Request error: {str(e)}",
            warnings=warnings,
            fetch_time=fetch_time,
        )

    except Exception as e:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"Unexpected error: {str(e)}",
            warnings=warnings,
            fetch_time=fetch_time,
        )


@mcp.tool
def get_page_info(url: str, timeout: int = DEFAULT_TIMEOUT) -> str:
    """Get page metadata without downloading full content (HEAD request)."""
    start_time = time.time()

    # Validate input
    if not url or not url.strip():
        return format_response(False, url, error="Empty URL provided")

    url = url.strip()

    # Security validation
    warnings = validate_url_security(url)
    security_errors = [
        w
        for w in warnings
        if any(
            keyword in w.lower()
            for keyword in [
                "blocked",
                "invalid",
                "unsupported",
                "exceeds",
                "suspicious",
            ]
        )
    ]

    if security_errors:
        return format_response(
            False,
            url,
            error=f"Security validation failed: {'; '.join(security_errors)}",
            warnings=warnings,
            fetch_time=time.time() - start_time,
        )

    try:
        # Make HEAD request for metadata only
        response = requests.head(
            url,
            headers=DEFAULT_HEADERS,
            timeout=timeout,
            allow_redirects=True,
            verify=True,
        )

        response.raise_for_status()

        # Create minimal response for info display
        info_result = {
            "success": True,
            "url": url,
            "final_url": response.url,
            "status_code": response.status_code,
            "content_type": response.headers.get("content-type", "unknown"),
            "content_length": response.headers.get("content-length", "unknown"),
            "headers": dict(response.headers),
            "metadata": {
                "redirects": len(response.history),
                "server": response.headers.get("server", "unknown"),
            },
            "fetch_time": round(time.time() - start_time, 3),
            "warnings": warnings,
        }

        return json.dumps(info_result, indent=2)

    except requests.exceptions.Timeout:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"Request timed out after {timeout} seconds",
            warnings=warnings,
            fetch_time=fetch_time,
        )

    except requests.exceptions.ConnectionError as e:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"Connection error: {str(e)}",
            warnings=warnings,
            fetch_time=fetch_time,
        )

    except requests.exceptions.HTTPError as e:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"HTTP error: {e.response.status_code} {e.response.reason}",
            warnings=warnings,
            fetch_time=fetch_time,
        )

    except Exception as e:
        fetch_time = time.time() - start_time
        return format_response(
            False,
            url,
            error=f"Unexpected error: {str(e)}",
            warnings=warnings,
            fetch_time=fetch_time,
        )


@mcp.tool
def validate_url(url: str) -> str:
    """Validate URL format and security without making any requests."""
    if not url or not url.strip():
        return json.dumps({"valid": False, "error": "Empty URL provided"}, indent=2)

    url = url.strip()
    warnings = validate_url_security(url)

    # Parse URL for detailed analysis
    try:
        parsed = urlparse(url)

        validation_result = {
            "valid": len(warnings) == 0,
            "url": url,
            "parsed": {
                "scheme": parsed.scheme,
                "hostname": parsed.hostname,
                "port": parsed.port,
                "path": parsed.path,
                "query": parsed.query,
                "fragment": parsed.fragment,
            },
            "warnings": warnings,
            "security_status": "safe" if len(warnings) == 0 else "blocked",
        }

        return json.dumps(validation_result, indent=2)

    except Exception as e:
        return json.dumps(
            {
                "valid": False,
                "url": url,
                "error": f"URL parsing failed: {str(e)}",
                "warnings": warnings,
            },
            indent=2,
        )


if __name__ == "__main__":
    mcp.run(show_banner=False)
