package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
	"testing"
)

const claudeAnswer = `{"is_error":false,"num_turns":1,"result":"cloud answer","total_cost_usd":0.01,"usage":{"input_tokens":7,"cache_read_input_tokens":3,"output_tokens":5}}`

// fakeClaude installs a stand-in for the claude executable that prints reply and stores
// what it was called with. It returns the directory with args, stdin, system.md and settings.json.
func fakeClaude(t *testing.T, reply string, exitCode string) string {
	t.Helper()
	if runtime.GOOS == "windows" {
		t.Skip("the stand-in is a shell script")
	}
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "reply"), []byte(reply), 0o600); err != nil {
		t.Fatal(err)
	}
	script := "#!/bin/sh\n" +
		"printf '%s\\n' \"$@\" > '" + dir + "/args'\n" +
		"cat > '" + dir + "/stdin'\n" +
		"cp system.md settings.json '" + dir + "/'\n" +
		"echo call >> '" + dir + "/calls'\n" +
		"cat '" + dir + "/reply'\n" +
		"exit " + exitCode + "\n"
	bin := filepath.Join(dir, "claude")
	if err := os.WriteFile(bin, []byte(script), 0o700); err != nil {
		t.Fatal(err)
	}
	t.Setenv(claudeBinEnv, bin)
	return dir
}

func readTestFile(t *testing.T, path string) string {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	return string(data)
}

// claudeWorkspace is a workspace with Claude Code as the cloud fallback.
func claudeWorkspace(t *testing.T) string {
	t.Helper()
	root := t.TempDir()
	config := filepath.Join(root, ".agent", "config")
	if err := os.MkdirAll(config, 0o755); err != nil {
		t.Fatal(err)
	}
	rules := `{
		"scoring": {"base_score": 5, "thresholds": {"L1": 5, "L2": 7, "L3": 10}},
		"models": {
			"jan": {"L1": "small", "L2": "medium", "L3": "large", "L4": "large"},
			"claude-code": {"L1": "haiku", "L2": "sonnet", "L3": "sonnet", "L4": "opus"}
		},
		"hybrid_routing": {"cloud_fallback_provider": "claude-code"},
		"semantic_cache": {"enabled": true},
		"timeouts": {"health_ms": 500}
	}`
	if err := os.WriteFile(filepath.Join(config, "router_rules.json"), []byte(rules), 0o600); err != nil {
		t.Fatal(err)
	}
	return root
}

// janServer serves the given model; its answers have the given status.
func janServer(t *testing.T, model string, status int) string {
	t.Helper()
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if strings.HasSuffix(r.URL.Path, "/models") {
			_, _ = w.Write([]byte(`{"data":[{"id":"` + model + `"}]}`))
			return
		}
		if !strings.HasSuffix(r.URL.Path, "/messages") {
			http.NotFound(w, r)
			return
		}
		w.WriteHeader(status)
		_, _ = w.Write([]byte(`{"type":"message","content":[{"type":"text","text":"local answer"}]}`))
	}))
	t.Cleanup(srv.Close)
	return srv.URL
}

// claudeTestBroker reaches only the given Jan address; every other backend is down.
func claudeTestBroker(t *testing.T, janURL string) *BrokerServer {
	t.Helper()
	const down = "http://127.0.0.1:1"
	if janURL == "" {
		janURL = down
	}
	return &BrokerServer{
		workspaceRoot: claudeWorkspace(t),
		urlOverrides: map[string]string{
			ProviderOllama: down, ProviderJan: janURL, ProviderLMStudio: down, ProviderLlamaCpp: down,
		},
	}
}

func TestClaudeFallback_NothingLocal(t *testing.T) {
	for _, tc := range []struct{ name, model, want string }{
		{"no model named", "", "haiku"},
		{"auto", "auto", "haiku"},
		{"auto with provider prefix", "mcp-llm-broker/auto", "haiku"},
		{"tier", "L4", "opus"},
		{"local model that is not running", "Qwen3.8-27B", "sonnet"},
		{"claude model by name", "claude-opus-5-6", "claude-opus-5-6"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := fakeClaude(t, claudeAnswer, "0")
			srv := claudeTestBroker(t, "")

			res, err := srv.executePromptLogic(context.Background(), "hello", "be brief", "", "", tc.model, false)
			if err != nil {
				t.Fatalf("executePromptLogic: %v", err)
			}
			if res.Response != "cloud answer" || res.Source != ProviderClaudeCode || res.Model != tc.want {
				t.Errorf("got %q from %s/%s, want the cloud answer from %s/%s",
					res.Response, res.Source, res.Model, ProviderClaudeCode, tc.want)
			}
			args := strings.Split(readTestFile(t, filepath.Join(dir, "args")), "\n")
			if i := slices.Index(args, "--model"); i < 0 || args[i+1] != tc.want {
				t.Errorf("--model not %q in %q", tc.want, args)
			}
		})
	}
}

func TestClaudeFallback_LocalModelFirst(t *testing.T) {
	for _, tc := range []struct{ name, running string }{
		{"model of the tier", "small"},
		{"model of a heavier tier only", "large"},
		{"model that is not in the rules", "Qwen3.8-27B"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := fakeClaude(t, claudeAnswer, "0")
			srv := claudeTestBroker(t, janServer(t, tc.running, http.StatusOK))

			res, err := srv.executePromptLogic(context.Background(), "hello", "", "", "", "auto", false)
			if err != nil {
				t.Fatalf("executePromptLogic: %v", err)
			}
			if res.Source != ProviderJan || res.Model != tc.running {
				t.Errorf("answered by %s/%s, want %s/%s", res.Source, res.Model, ProviderJan, tc.running)
			}
			if _, err := os.Stat(filepath.Join(dir, "calls")); err == nil {
				t.Error("claude was called although a local model runs")
			}
		})
	}
}

func TestClaudeFallback_LocalCallFails(t *testing.T) {
	fakeClaude(t, claudeAnswer, "0")
	srv := claudeTestBroker(t, janServer(t, "small", http.StatusInternalServerError))

	res, err := srv.executePromptLogic(context.Background(), "hello", "", "", "", "", false)
	if err != nil {
		t.Fatalf("executePromptLogic: %v", err)
	}
	if res.Source != ProviderClaudeCode || res.Stats["fallback_triggered"] != true {
		t.Errorf("got source %s, stats %v", res.Source, res.Stats)
	}
}

func TestClaudeFallback_NeverForLocalOnly(t *testing.T) {
	for _, tc := range []struct{ name, model, running string }{
		{"nothing local", "", ""},
		{"unknown model by name", "Qwen3.8-27B", ""},
		{"local call fails", "", "small"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := fakeClaude(t, claudeAnswer, "0")
			jan := ""
			if tc.running != "" {
				jan = janServer(t, tc.running, http.StatusInternalServerError)
			}
			srv := claudeTestBroker(t, jan)

			if _, err := srv.executePromptLogic(withLocalOnly(context.Background()), "hello", "", "", "", tc.model, false); err == nil {
				t.Error("a local-only request must fail when no local model can answer")
			}
			if _, err := os.Stat(filepath.Join(dir, "calls")); err == nil {
				t.Error("claude was called for a local-only request")
			}
		})
	}
}

func TestOrchestratorPrompt_AnsweredWithoutJan(t *testing.T) {
	systemPrompt := "You are the orchestrator of a multi-agent team. " + strings.Repeat("Delegate work. ", 20)
	if !isOrchestratorContext(systemPrompt) {
		t.Fatal("the test prompt is no longer recognized as an orchestrator's")
	}
	lmStudio := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if strings.HasSuffix(r.URL.Path, "/models") {
			_, _ = w.Write([]byte(`{"data":[{"id":"Qwen3.8-27B"}]}`))
			return
		}
		_, _ = w.Write([]byte(`{"choices":[{"message":{"content":"local answer"}}]}`))
	}))
	t.Cleanup(lmStudio.Close)
	srv := claudeTestBroker(t, "")
	srv.urlOverrides[ProviderLMStudio] = lmStudio.URL

	res, err := srv.executePromptLogic(context.Background(), "hello", systemPrompt, "", "", "", false)
	if err != nil || res.Source != ProviderLMStudio {
		t.Errorf("got %v, %v; want an answer from LM Studio", res, err)
	}
}

func TestLocalOnly_RefusesOllamaCloudModels(t *testing.T) {
	for _, model := range []string{
		`{"name":"gpt-oss:120b-cloud"}`, `{"name":"glm-5:cloud"}`, `{"name":"alias","remote_host":"https://ollama.com:443"}`,
	} {
		ollama := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/api/tags" {
				t.Errorf("local-only prompt sent to %s for %s", r.URL.Path, model)
			}
			_, _ = w.Write([]byte(`{"models":[` + model + `]}`))
		}))
		srv := claudeTestBroker(t, "")
		srv.urlOverrides[ProviderOllama] = ollama.URL
		if _, err := srv.executePromptLogic(withLocalOnly(context.Background()), "hello", "", "", "", "", false); err == nil {
			t.Errorf("%s answered a local-only request", model)
		}
		ollama.Close()
	}
}

func TestBudget_StopsOnlyPaidCloud(t *testing.T) {
	overBudget := func(srv *BrokerServer) {
		t.Helper()
		bus := filepath.Join(srv.workspaceRoot, ".agent", "bus")
		if err := os.MkdirAll(bus, 0o755); err != nil {
			t.Fatal(err)
		}
		for path, data := range map[string]string{
			filepath.Join(bus, "telemetry.json"):                                        `{"total_cost_usd": 10}`,
			filepath.Join(srv.workspaceRoot, ".agent", "config", "watchdog_rules.json"): `{"limits": {"cost_limit_per_task_usd": 2}}`,
		} {
			if err := os.WriteFile(path, []byte(data), 0o600); err != nil {
				t.Fatal(err)
			}
		}
	}
	ask := func(srv *BrokerServer) (*ExecutionResult, error) {
		return srv.executePromptLogic(context.Background(), "hello", "", "", "", "", false)
	}
	fakeClaude(t, claudeAnswer, "0")

	subscription := claudeTestBroker(t, "")
	overBudget(subscription)
	if res, err := ask(subscription); err != nil || res.Source != ProviderClaudeCode {
		t.Errorf("Claude Code has no budget limit: %v, %v", res, err)
	}

	local := claudeTestBroker(t, janServer(t, "small", http.StatusOK))
	overBudget(local)
	if res, err := ask(local); err != nil || res.Source != ProviderJan {
		t.Errorf("a local model is free and must answer over budget: %v, %v", res, err)
	}

	paid := claudeTestBroker(t, "")
	paid.urlOverrides[ProviderAntigravity] = "http://127.0.0.1:1"
	rulesPath := filepath.Join(paid.workspaceRoot, ".agent", "config", "router_rules.json")
	rules := strings.Replace(readTestFile(t, rulesPath), `"cloud_fallback_provider": "claude-code"`, `"cloud_fallback_provider": "antigravity"`, 1)
	if err := os.WriteFile(rulesPath, []byte(rules), 0o600); err != nil {
		t.Fatal(err)
	}
	overBudget(paid)
	if _, err := ask(paid); err == nil || !strings.Contains(err.Error(), "budget") {
		t.Errorf("paid cloud call over budget: error %v", err)
	}
}

func TestClaudeCode_Invocation(t *testing.T) {
	dir := fakeClaude(t, claudeAnswer, "0")
	srv := claudeTestBroker(t, "")
	long := strings.Repeat("x", 200_000) // over the length limit of one command line argument

	if _, err := srv.executeClaudeCode(context.Background(), "sonnet", "/help "+long, "system "+long, ""); err != nil {
		t.Fatalf("executeClaudeCode: %v", err)
	}

	if got := readTestFile(t, filepath.Join(dir, "stdin")); got != "\n/help "+long {
		t.Errorf("prompt on stdin has %d bytes and starts with %q", len(got), got[:10])
	}
	if got := readTestFile(t, filepath.Join(dir, "system.md")); got != "system "+long {
		t.Errorf("system prompt has %d bytes", len(got))
	}
	if got := readTestFile(t, filepath.Join(dir, "settings.json")); !strings.Contains(got, `"deny":["Read"]`) {
		t.Errorf("settings do not deny reading files: %s", got)
	}
	args := strings.Split(readTestFile(t, filepath.Join(dir, "args")), "\n")
	for _, flag := range []string{"-p", "--safe-mode", "--strict-mcp-config", "--no-session-persistence"} {
		if !slices.Contains(args, flag) {
			t.Errorf("flag %s is missing in %q", flag, args)
		}
	}
	if i := slices.Index(args, "--tools"); i < 0 || args[i+1] != "" {
		t.Errorf("tools are not switched off: %q", args)
	}

	var telemetry struct {
		TotalCostUSD float64          `json:"total_cost_usd"`
		Calls        []TelemetryEntry `json:"calls"`
	}
	raw := readTestFile(t, filepath.Join(srv.workspaceRoot, ".agent", "bus", "telemetry.json"))
	if err := json.Unmarshal([]byte(raw), &telemetry); err != nil {
		t.Fatal(err)
	}
	if telemetry.TotalCostUSD != 0 || len(telemetry.Calls) != 1 || telemetry.Calls[0].CostUSD != 0.01 || telemetry.Calls[0].InputTokens != 10 || telemetry.Calls[0].OutputTokens != 5 {
		t.Errorf("telemetry = %s", raw)
	}
}

func TestClaudeCode_JSONAnswers(t *testing.T) {
	const schema = `{"type":"object"}`
	for _, tc := range []struct{ name, schema, reply string }{
		{"schema", schema, `{"num_turns":2,"result":"","structured_output":{"verdict":"ok"}}`},
		{"any JSON, fenced", "{}", `{"num_turns":1,"result":"` + "```json\\n{\\\"verdict\\\":\\\"ok\\\"}\\n```" + `"}`},
	} {
		t.Run(tc.name, func(t *testing.T) {
			dir := fakeClaude(t, tc.reply, "0")
			res, err := runClaudeCode(context.Background(), "sonnet", "hello", "", tc.schema)
			if err != nil {
				t.Fatal(err)
			}
			if res.Result != `{"verdict":"ok"}` {
				t.Errorf("answer = %q", res.Result)
			}
			if got := strings.Contains(readTestFile(t, filepath.Join(dir, "args")), "--json-schema\n"+schema); got != (tc.schema == schema) {
				t.Errorf("--json-schema passed: %v", got)
			}
		})
	}
}

func TestFindClaude_NativeInstallNotOnPath(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("HOME is not used on Windows")
	}
	home := t.TempDir()
	want := filepath.Join(home, ".local", "bin", "claude")
	if err := os.MkdirAll(filepath.Dir(want), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(want, []byte("#!/bin/sh\n"), 0o700); err != nil {
		t.Fatal(err)
	}
	t.Setenv(claudeBinEnv, "")
	t.Setenv("PATH", t.TempDir())
	t.Setenv("HOME", home)

	if got, err := findClaude(); err != nil || got != want {
		t.Errorf("findClaude() = %q, %v; want %q", got, err, want)
	}
}

func TestClaudeCode_FailuresAreErrors(t *testing.T) {
	for _, tc := range []struct{ name, reply, exit, want string }{
		{"not signed in", `{"is_error":true,"num_turns":1,"result":"Not logged in"}`, "1", "Not logged in"},
		{"slash command", `{"is_error":false,"num_turns":0,"result":"/help isn't available"}`, "0", "did not ask the model"},
		{"empty answer", `{"is_error":false,"num_turns":1,"result":" "}`, "0", "empty answer"},
		{"no JSON", "unknown option", "1", "unknown option"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			fakeClaude(t, tc.reply, tc.exit)
			_, err := runClaudeCode(context.Background(), "sonnet", "hello", "", "")
			if err == nil || !strings.Contains(err.Error(), tc.want) {
				t.Errorf("error = %v, want it to contain %q", err, tc.want)
			}
		})
	}

	t.Run("not installed", func(t *testing.T) {
		t.Setenv(claudeBinEnv, "")
		t.Setenv("PATH", t.TempDir())
		t.Setenv("HOME", t.TempDir())
		_, err := claudeTestBroker(t, "").executePromptLogic(context.Background(), "hello", "", "", "", "", false)
		if err == nil || !strings.Contains(err.Error(), "not installed") {
			t.Errorf("error = %v", err)
		}
	})
}
