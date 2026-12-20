// SPDX-License-Identifier: Apache-2.0

package httpserver_test

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/ostendorf-cloud/scaffold/internal/httpserver"
)

func scrape(t *testing.T, f *fixture) string {
	t.Helper()
	srv := httpserver.NewMetricsServer("127.0.0.1:0", f.metrics)
	rec := httptest.NewRecorder()
	srv.Handler.ServeHTTP(rec, httptest.NewRequestWithContext(t.Context(), http.MethodGet, "/metrics", nil))
	if rec.Code != http.StatusOK {
		t.Fatalf("GET /metrics = %d, want 200", rec.Code)
	}
	if got := rec.Header().Get("Content-Type"); !strings.HasPrefix(got, "text/plain") {
		t.Errorf("Content-Type = %q, want the Prometheus text format", got)
	}
	return rec.Body.String()
}

func TestMetrics(t *testing.T) {
	t.Parallel()

	f := newFixture(t, nil)
	f.do(t, http.MethodGet, "/api/v1/hello?name=Ada", nil)
	f.do(t, http.MethodGet, "/api/v1/hello?name=Grace", nil)
	f.do(t, http.MethodGet, "/api/v1/hello?name=", nil)
	f.do(t, http.MethodGet, "/some/unknown/path/1", nil)
	f.do(t, http.MethodGet, "/some/unknown/path/2", nil)

	body := scrape(t, f)
	for _, want := range []string{
		`http_requests_total{method="GET",route="GET /api/v1/hello",status="200"} 2`,
		`http_requests_total{method="GET",route="GET /api/v1/hello",status="400"} 1`,
		`http_requests_total{method="GET",route="unmatched",status="404"} 2`,
		`http_request_duration_seconds_bucket{method="GET",route="GET /api/v1/hello",le="+Inf"} 3`,
		`# TYPE http_request_duration_seconds histogram`,
		`go_goroutines`,
	} {
		if !strings.Contains(body, want) {
			t.Errorf("the metrics lack %q", want)
		}
	}
	// The label holds the route template, never the raw path.
	if strings.Contains(body, "/some/unknown") || strings.Contains(body, "Ada") {
		t.Error("a label holds a raw path or a query value")
	}
}

func TestMetricsServerServesOnlyMetrics(t *testing.T) {
	t.Parallel()
	f := newFixture(t, nil)
	srv := httpserver.NewMetricsServer("127.0.0.1:0", f.metrics)
	for _, target := range []string{"/healthz", "/api/v1/hello"} {
		rec := httptest.NewRecorder()
		srv.Handler.ServeHTTP(rec, httptest.NewRequestWithContext(t.Context(), http.MethodGet, target, nil))
		if rec.Code != http.StatusNotFound {
			t.Errorf("GET %s on the metrics port = %d, want 404", target, rec.Code)
		}
	}
}
