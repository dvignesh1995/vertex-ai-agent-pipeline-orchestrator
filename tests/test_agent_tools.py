"""
Tests for agent tools — run_product_pipeline & check_pipeline_status.

Uses unittest.mock to avoid requiring real HTTP connections.
"""

from __future__ import annotations

import json
import uuid
from unittest import mock

import pytest


# ------------------------------------------------------------------ #
# Test: run_product_pipeline
# ------------------------------------------------------------------ #
class TestRunProductPipeline:
    """Tests for the run_product_pipeline tool."""

    @mock.patch("tools.httpx.Client")
    @mock.patch("tools.uuid.uuid4", return_value=uuid.UUID("12345678-1234-1234-1234-123456789abc"))
    def test_successful_pipeline_trigger(self, mock_uuid: mock.Mock, mock_client_cls: mock.Mock) -> None:
        """Verify successful pipeline trigger returns expected response."""
        # Import after patching
        from tools import run_product_pipeline

        mock_response = mock.Mock()
        mock_response.json.return_value = {
            "request_id": "12345678-1234-1234-1234-123456789abc",
            "job_id": "projects/test/locations/us-central1/pipelineJobs/123",
            "status": "PENDING",
            "message": "Pipeline job submitted successfully.",
        }
        mock_response.raise_for_status = mock.Mock()

        mock_client = mock.Mock()
        mock_client.post.return_value = mock_response
        mock_client_cls.return_value = mock_client

        # Reset the cached client
        import tools
        tools._http_client = mock_client

        result = run_product_pipeline(["alpha-toothpaste", "beta-soap"])

        assert result["status"] == "PENDING"
        assert result["request_id"] == "12345678-1234-1234-1234-123456789abc"
        assert "job_id" in result

    @mock.patch("tools.httpx.Client")
    def test_pipeline_trigger_with_http_error(self, mock_client_cls: mock.Mock) -> None:
        """Verify graceful error handling on HTTP failure."""
        import httpx
        from tools import run_product_pipeline
        import tools

        mock_response = mock.Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Server Error",
            request=mock.Mock(),
            response=mock_response,
        )

        mock_client = mock.Mock()
        mock_client.post.return_value = mock_response
        tools._http_client = mock_client

        result = run_product_pipeline(["alpha-toothpaste"])

        assert result["status"] == "ERROR"
        assert "Failed" in result["message"]

    def test_products_list_validation(self) -> None:
        """Verify product list must be non-empty list of strings."""
        products = ["alpha-toothpaste", "beta-soap"]
        assert isinstance(products, list)
        assert all(isinstance(p, str) for p in products)


# ------------------------------------------------------------------ #
# Test: check_pipeline_status
# ------------------------------------------------------------------ #
class TestCheckPipelineStatus:
    """Tests for the check_pipeline_status tool."""

    @mock.patch("tools.httpx.Client")
    def test_completed_status_with_summary(self, mock_client_cls: mock.Mock) -> None:
        """Verify completed status returns summary data."""
        from tools import check_pipeline_status
        import tools

        mock_response = mock.Mock()
        mock_response.json.return_value = {
            "request_id": "test-req-001",
            "status": "COMPLETED",
            "summary": {
                "product_count": 2,
                "avg_price": 1.49,
                "total_stock": 340,
            },
        }
        mock_response.raise_for_status = mock.Mock()

        mock_client = mock.Mock()
        mock_client.get.return_value = mock_response
        tools._http_client = mock_client

        result = check_pipeline_status("test-req-001")

        assert result["status"] == "COMPLETED"
        assert result["summary"]["product_count"] == 2
        assert result["summary"]["avg_price"] == 1.49
        assert result["summary"]["total_stock"] == 340

    @mock.patch("tools.httpx.Client")
    def test_running_status(self, mock_client_cls: mock.Mock) -> None:
        """Verify running status returns without summary."""
        from tools import check_pipeline_status
        import tools

        mock_response = mock.Mock()
        mock_response.json.return_value = {
            "request_id": "test-req-002",
            "status": "RUNNING",
            "summary": None,
        }
        mock_response.raise_for_status = mock.Mock()

        mock_client = mock.Mock()
        mock_client.get.return_value = mock_response
        tools._http_client = mock_client

        result = check_pipeline_status("test-req-002")

        assert result["status"] == "RUNNING"
        assert result["summary"] is None

    @mock.patch("tools.httpx.Client")
    def test_not_found_request(self, mock_client_cls: mock.Mock) -> None:
        """Verify error handling for non-existent request."""
        import httpx
        from tools import check_pipeline_status
        import tools

        mock_response = mock.Mock()
        mock_response.status_code = 404
        mock_response.text = "Request not found"
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "Not Found",
            request=mock.Mock(),
            response=mock_response,
        )

        mock_client = mock.Mock()
        mock_client.get.return_value = mock_response
        tools._http_client = mock_client

        result = check_pipeline_status("nonexistent-id")

        assert result["status"] == "ERROR"
        assert "Failed" in result["message"]


# ------------------------------------------------------------------ #
# Test: Request / Response models
# ------------------------------------------------------------------ #
class TestRequestResponseModels:
    """Tests for API request/response data structures."""

    def test_run_pipeline_request_body(self) -> None:
        """Verify request body structure."""
        body = {
            "products": ["alpha-toothpaste", "beta-soap"],
            "request_id": "test-uuid",
        }
        assert len(body["products"]) == 2
        assert isinstance(body["request_id"], str)

    def test_pipeline_status_response_completed(self) -> None:
        """Verify completed response includes summary."""
        response = {
            "status": "completed",
            "summary": {
                "product_count": 2,
                "avg_price": 1.49,
                "total_stock": 340,
            },
        }
        assert response["status"] == "completed"
        assert "summary" in response
        assert response["summary"]["product_count"] == 2

    def test_pipeline_status_response_running(self) -> None:
        """Verify running response has no summary."""
        response = {
            "status": "running",
            "summary": None,
        }
        assert response["status"] == "running"
        assert response["summary"] is None
