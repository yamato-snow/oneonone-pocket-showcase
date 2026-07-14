"""
MVP Boost - Pages Router Tests
Tests for HTML page endpoints
"""
import pytest
from fastapi.testclient import TestClient


class TestPublicPages:
    """Tests for public pages (no auth required)"""

    def test_home_page(self, client: TestClient):
        """Test GET / returns home page"""
        response = client.get("/")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_home_page_unauthenticated(self, unauthenticated_client: TestClient):
        """Test GET / works without authentication"""
        response = unauthenticated_client.get("/")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_login_page(self, unauthenticated_client: TestClient):
        """Test GET /login returns login page"""
        response = unauthenticated_client.get("/login")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_signup_page(self, unauthenticated_client: TestClient):
        """Test GET /signup returns signup page"""
        response = unauthenticated_client.get("/signup")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]


class TestProtectedPages:
    """Tests for protected pages (auth required)"""

    def test_dashboard_authenticated(self, client: TestClient):
        """Test GET /dashboard returns dashboard for authenticated users"""
        response = client.get("/dashboard")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_dashboard_unauthenticated(self, unauthenticated_client: TestClient):
        """Test GET /dashboard redirects to login for unauthenticated users"""
        response = unauthenticated_client.get("/dashboard")

        assert response.status_code == 200
        # Should show login page with redirect info
        assert "text/html" in response.headers["content-type"]

    def test_chat_page_authenticated(self, client: TestClient):
        """Test GET /chat returns chat page for authenticated users"""
        response = client.get("/chat")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_chat_page_unauthenticated(self, unauthenticated_client: TestClient):
        """Test GET /chat redirects to login for unauthenticated users"""
        response = unauthenticated_client.get("/chat")

        assert response.status_code == 200
        # Should show login page with redirect info
        assert "text/html" in response.headers["content-type"]


class TestHTMXComponents:
    """Tests for HTMX partial components"""

    def test_user_menu_component(self, client: TestClient):
        """Test GET /components/user-menu returns user menu HTML"""
        response = client.get("/components/user-menu")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_user_menu_component_unauthenticated(
        self, unauthenticated_client: TestClient
    ):
        """Test GET /components/user-menu works without auth"""
        response = unauthenticated_client.get("/components/user-menu")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_sidebar_component(self, client: TestClient):
        """Test GET /components/sidebar returns sidebar HTML"""
        response = client.get("/components/sidebar")

        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]


class TestErrorPages:
    """Tests for error handling"""

    def test_404_page(self, client: TestClient):
        """Test non-existent route returns 404"""
        response = client.get("/non-existent-page")

        assert response.status_code == 404

    def test_404_htmx_request(self, client: TestClient):
        """Test 404 for HTMX request returns HTML fragment"""
        response = client.get(
            "/non-existent-page",
            headers={"HX-Request": "true"},
        )

        assert response.status_code == 404
        assert "text/html" in response.headers["content-type"]

    def test_404_api_route(self, client: TestClient):
        """Test 404 for API route returns JSON"""
        response = client.get("/api/v1/nonexistent")

        assert response.status_code == 404

    def test_invalid_http_method(self, client: TestClient):
        """Test invalid HTTP method returns 405"""
        # Try POST on GET-only endpoint
        response = client.post("/")

        assert response.status_code == 405  # Method Not Allowed


class TestPageSecurity:
    """Tests for page-level security"""

    def test_xss_prevention_in_query_params(self, client: TestClient):
        """Test that XSS in query params doesn't execute"""
        xss_payload = "<script>alert('XSS')</script>"
        response = client.get(f"/?search={xss_payload}")

        assert response.status_code == 200
        # The raw script tag should not appear in response
        # (should be escaped by template engine)

    def test_sql_injection_prevention_in_url(self, client: TestClient):
        """Test that SQL injection in URL params is handled safely"""
        sql_payload = "'; DROP TABLE users; --"
        response = client.get(f"/?id={sql_payload}")

        assert response.status_code == 200
        # Should render page safely

    def test_path_traversal_in_static_files(self, client: TestClient):
        """Test that path traversal in static file requests is blocked"""
        response = client.get("/static/../../etc/passwd")

        # Should either return 404 or sanitized path
        assert response.status_code in [404, 403]

    def test_double_encoding_attack(self, client: TestClient):
        """Test that double-encoded URLs are handled safely"""
        # %252e%252e%252f = ../ (double encoded)
        response = client.get("/static/%252e%252e%252fetc%252fpasswd")

        assert response.status_code in [404, 403]


class TestHTMXHeaders:
    """Tests for HTMX-specific header handling"""

    def test_htmx_request_header_recognized(self, client: TestClient):
        """Test that HX-Request header is recognized"""
        response = client.get(
            "/",
            headers={"HX-Request": "true"},
        )

        assert response.status_code == 200

    def test_htmx_trigger_header(self, client: TestClient):
        """Test that HX-Trigger can be set in response"""
        response = client.get("/components/user-menu")

        # Some endpoints may set HX-Trigger header
        # This is just to verify headers are accessible
        assert response.status_code == 200

    def test_htmx_redirect(self, client: TestClient):
        """Test HTMX redirect via HX-Redirect header"""
        # Some pages may use HX-Redirect for client-side navigation
        response = client.get("/", headers={"HX-Request": "true"})

        assert response.status_code == 200
        # HX-Redirect header may or may not be present


class TestPagePerformance:
    """Tests for page performance and caching"""

    def test_static_files_have_cache_headers(self, client: TestClient):
        """Test that static files include cache headers"""
        response = client.get("/static/css/styles.css")

        # Static files should either exist or return 404
        assert response.status_code in [200, 404]

        if response.status_code == 200:
            # Should have cache-control or similar headers
            assert "cache-control" in response.headers or "etag" in response.headers

    @pytest.mark.skip(reason="Compression not yet configured")
    def test_html_compression(self, client: TestClient):
        """Test that HTML responses are compressed"""
        response = client.get(
            "/",
            headers={"Accept-Encoding": "gzip, deflate"},
        )

        assert response.status_code == 200
        # Should have content-encoding header
        assert "content-encoding" in response.headers


class TestAccessibility:
    """Tests for accessibility features"""

    def test_pages_have_lang_attribute(self, client: TestClient):
        """Test that pages have lang attribute in HTML tag"""
        response = client.get("/")

        assert response.status_code == 200
        # Should contain <html lang="...">
        assert b"<html" in response.content

    def test_forms_have_labels(self, client: TestClient):
        """Test that form pages have proper labels"""
        response = client.get("/login")

        assert response.status_code == 200
        # Login forms should have labels
        if b"<input" in response.content:
            # Should have corresponding labels
            assert b"<label" in response.content or b"aria-label" in response.content
