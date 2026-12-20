// SPDX-License-Identifier: Apache-2.0

// Package httpserver builds the HTTP side of the server: the router, the middleware, the health
// endpoints, the metrics and the life cycle of the listeners.
package httpserver

import (
	"log/slog"
	"net/http"
	"time"

	"github.com/ostendorf-cloud/scaffold/internal/api/gen"
)

const (
	readHeaderTimeout = 10 * time.Second
	idleTimeout       = 2 * time.Minute
	readTimeout       = 30 * time.Second
	writeTimeout      = 30 * time.Second
	// maxBodyBytes is the largest request body the server reads.
	maxBodyBytes = 1 << 20
)

// Options are the inputs of the router.
type Options struct {
	// Logger writes the request log. The default is slog.Default().
	Logger *slog.Logger
	// Metrics counts the requests. The default is a new set.
	Metrics *Metrics
	// Lifecycle tells /readyz about the shutdown. The default never ends.
	Lifecycle *Lifecycle
	// API answers the operations of the contract. Required.
	API gen.StrictServerInterface
	// NewID makes a request ID. The default is 16 random bytes in hex.
	NewID func() string
}

// New builds the handler of the API with its middleware: request ID, request log and metrics,
// recovery from a panic, and a limit on the body.
func New(opts Options) http.Handler {
	if opts.Logger == nil {
		opts.Logger = slog.Default()
	}
	if opts.Metrics == nil {
		opts.Metrics = NewMetrics()
	}
	if opts.Lifecycle == nil {
		opts.Lifecycle = NewLifecycle()
	}
	if opts.NewID == nil {
		opts.NewID = newRequestID
	}

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", healthz)
	mux.HandleFunc("GET /readyz", readyz(opts.Lifecycle))

	strict := gen.NewStrictHandlerWithOptions(opts.API, nil, gen.StrictHTTPServerOptions{
		RequestErrorHandlerFunc:  requestError,
		ResponseErrorHandlerFunc: responseError,
	})
	gen.HandlerWithOptions(strict, gen.StdHTTPServerOptions{BaseRouter: mux, ErrorHandlerFunc: requestError})

	router := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if _, pattern := mux.Handler(r); pattern == "" {
			notMatched(mux, w, r)
			return
		}
		mux.ServeHTTP(w, r)
	})
	route := func(r *http.Request) string {
		if _, pattern := mux.Handler(r); pattern != "" {
			return pattern
		}
		return "unmatched"
	}

	return chain(router,
		requestIDMiddleware(opts.Logger, opts.NewID),
		observeMiddleware(opts.Metrics, route),
		recoverMiddleware(),
		bodyLimitMiddleware(),
	)
}

// NewServer wraps a handler in an http.Server with the timeouts every server of the process uses.
func NewServer(addr string, h http.Handler) *http.Server {
	return &http.Server{
		Addr:              addr,
		Handler:           h,
		ReadHeaderTimeout: readHeaderTimeout,
		ReadTimeout:       readTimeout,
		WriteTimeout:      writeTimeout,
		IdleTimeout:       idleTimeout,
	}
}
