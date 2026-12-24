package main

import (
	"context"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"testing"
	"time"
)

// TestMain keeps the tests away from a Claude Code that is installed on this machine:
// a routing test that ends in the cloud fallback would otherwise spend real usage.
func TestMain(m *testing.M) {
	_ = os.Setenv(claudeBinEnv, "/nonexistent/claude")
	os.Exit(m.Run())
}

// silentListener accepts connections and never answers, like a port that a firewall drops.
func silentListener(t *testing.T, addr string) {
	t.Helper()
	l, err := net.Listen("tcp", addr)
	if err != nil {
		t.Skipf("cannot listen on %s: %v", addr, err)
	}
	t.Cleanup(func() { _ = l.Close() })
}

func modelServer(t *testing.T, addr, model string) {
	t.Helper()
	l, err := net.Listen("tcp", addr)
	if err != nil {
		t.Skipf("cannot listen on %s: %v", addr, err)
	}
	srv := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte(`{"data": [{"id": "` + model + `"}]}`))
	}))
	_ = srv.Listener.Close()
	srv.Listener = l
	srv.Start()
	t.Cleanup(srv.Close)
}

func TestDiscoverLocalModels_SilentPortDoesNotHideOtherBackends(t *testing.T) {
	const gateway = "127.0.0.2" // stands for the Windows host as seen from WSL
	silentListener(t, gateway+":"+OllamaDefaultPortStr)
	silentListener(t, gateway+":"+janDefaultPort)
	modelServer(t, gateway+":"+lmStudioDefaultPort, "Qwen3.8-27B")

	srv := &BrokerServer{}
	env := EnvironmentInfo{IsWSL: true, WSLGateway: gateway}
	rules := &RouterRules{Timeouts: TimeoutsConfig{HealthMs: 300}}

	start := time.Now()
	pulled := srv.discoverLocalModels(context.Background(), env, rules)

	if got := pulled["Qwen3.8-27B"]; got != ProviderLMStudio {
		t.Errorf("model behind LM Studio's port: provider %q, want %q (all: %v)", got, ProviderLMStudio, pulled)
	}
	if elapsed := time.Since(start); elapsed > 900*time.Millisecond {
		t.Errorf("discovery took %v, want about one probe timeout", elapsed)
	}
}

func TestGetExecutionURL_LMStudioOnWSLGateway(t *testing.T) {
	const gateway = "127.0.0.2"
	modelServer(t, gateway+":"+lmStudioDefaultPort, "Qwen3.8-27B")

	srv := &BrokerServer{}
	env := EnvironmentInfo{IsWSL: true, WSLGateway: gateway}
	got := srv.getExecutionURL(context.Background(), ProviderLMStudio, env, &RouterRules{})
	if want := "http://" + gateway + ":" + lmStudioDefaultPort; got != want {
		t.Errorf("getExecutionURL = %q, want %q", got, want)
	}
}
