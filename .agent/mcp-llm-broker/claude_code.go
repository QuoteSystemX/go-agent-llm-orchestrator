package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

// The Claude Code provider answers a prompt with the `claude` command line tool, so the
// cloud fallback uses the account that is signed in there and needs no API key here.

const (
	// claudeBinEnv names the executable when `claude` is not on PATH.
	claudeBinEnv = "MCP_BROKER_CLAUDE_BIN"

	claudeDefaultModel = "sonnet"
	claudeSystemFile   = "system.md"
	claudeSettingsFile = "settings.json"

	// The CLI expands "@path" in a prompt into the content of that file, even with all
	// tools off. The prompt is data here, so reading files is denied.
	claudeSettings = `{"permissions":{"deny":["Read"]}}`

	claudeDefaultSystemPrompt = "Answer the user's message directly. You have no tools."
	claudeJSONInstruction     = "Reply with one valid JSON value only: no code fence and no text around it."
)

// claudeResult is the part of `claude -p --output-format json` that the broker reads.
type claudeResult struct {
	IsError          bool            `json:"is_error"`
	NumTurns         int             `json:"num_turns"`
	Result           string          `json:"result"`
	StructuredOutput json.RawMessage `json:"structured_output"`
	TotalCostUSD     float64         `json:"total_cost_usd"`
	Usage            struct {
		InputTokens         int `json:"input_tokens"`
		CacheCreationTokens int `json:"cache_creation_input_tokens"`
		CacheReadTokens     int `json:"cache_read_input_tokens"`
		OutputTokens        int `json:"output_tokens"`
	} `json:"usage"`
}

// isClaudeModelName reports whether Claude Code can be asked for this model.
func isClaudeModelName(model string) bool {
	switch m := strings.ToLower(model); m {
	case "fable", "opus", "sonnet", "haiku":
		return true
	default:
		return strings.HasPrefix(m, "claude-")
	}
}

// findClaude returns the Claude Code executable. Inside WSL the Windows installation,
// with its own sign-in, is reachable as claude.exe.
func findClaude() (string, error) {
	if bin := os.Getenv(claudeBinEnv); bin != "" {
		path, err := exec.LookPath(bin)
		if err != nil {
			return "", fmt.Errorf("claude code not found at %s=%s: %w", claudeBinEnv, bin, err)
		}
		return path, nil
	}
	names := []string{"claude"}
	if home, err := os.UserHomeDir(); err == nil {
		// Where the native installer puts it: often on PATH only in a login shell.
		names = append(names, filepath.Join(home, ".local", "bin", "claude"))
	}
	for _, name := range append(names, "claude.exe") {
		if path, err := exec.LookPath(name); err == nil {
			return path, nil
		}
	}
	return "", fmt.Errorf("claude code is not installed or not found (set %s to its path)", claudeBinEnv)
}

// runClaudeCode gets one answer from Claude Code. The run is a plain completion: no tools,
// hooks, plugins, MCP servers or CLAUDE.md, so it cannot change files or call the broker.
func runClaudeCode(ctx context.Context, model, prompt, systemPrompt, jsonSchema string) (*claudeResult, error) {
	bin, err := findClaude()
	if err != nil {
		return nil, err
	}

	// The files are passed by names relative to the working directory: a Windows
	// executable started from WSL cannot open a Linux path.
	dir, err := os.MkdirTemp("", "mcp-broker-claude-")
	if err != nil {
		return nil, fmt.Errorf("claude code working directory: %w", err)
	}
	defer os.RemoveAll(dir)

	if systemPrompt == "" {
		systemPrompt = claudeDefaultSystemPrompt
	}
	args := []string{
		"-p",
		"--output-format", "json",
		"--model", model,
		"--system-prompt-file", claudeSystemFile,
		"--settings", claudeSettingsFile,
		"--tools", "",
		"--safe-mode",
		"--strict-mcp-config",
		"--disable-slash-commands",
		"--no-session-persistence",
	}
	switch strings.TrimSpace(jsonSchema) {
	case "":
	case "{}": // any JSON: there is no schema to enforce
		systemPrompt += "\n\n" + claudeJSONInstruction
	default:
		args = append(args, "--json-schema", jsonSchema)
	}
	for name, content := range map[string]string{claudeSystemFile: systemPrompt, claudeSettingsFile: claudeSettings} {
		if err := os.WriteFile(filepath.Join(dir, name), []byte(content), 0o600); err != nil {
			return nil, fmt.Errorf("claude code input file: %w", err)
		}
	}

	var stdout, stderr bytes.Buffer
	cmd := exec.CommandContext(ctx, bin, args...)
	cmd.Dir = dir
	// The leading newline keeps a prompt that starts with "/" from being run as a command.
	cmd.Stdin = strings.NewReader("\n" + prompt)
	cmd.Stdout, cmd.Stderr = &stdout, &stderr
	cmd.WaitDelay = 5 * time.Second
	runErr := cmd.Run()

	if ctx.Err() != nil {
		return nil, fmt.Errorf("claude code did not finish: %w", ctx.Err())
	}

	// A failed run, such as a missing sign-in, also reports its reason as JSON on stdout.
	var res claudeResult
	if err := json.Unmarshal(stdout.Bytes(), &res); err != nil {
		if runErr != nil {
			return nil, fmt.Errorf("claude code failed: %w: %s", runErr, firstChars(stderr.String()+stdout.String(), 500))
		}
		return nil, fmt.Errorf("claude code returned no JSON: %w: %s", err, firstChars(stdout.String(), 500))
	}
	if res.IsError || runErr != nil {
		return nil, fmt.Errorf("claude code failed: %s", firstChars(res.Result+" "+stderr.String(), 500))
	}
	if res.NumTurns == 0 {
		return nil, fmt.Errorf("claude code did not ask the model: %s", firstChars(res.Result, 500))
	}

	if s := string(res.StructuredOutput); s != "" && s != "null" {
		res.Result = s
	} else if jsonSchema != "" {
		res.Result = stripCodeFence(res.Result)
	}
	if strings.TrimSpace(res.Result) == "" {
		return nil, errors.New("claude code returned an empty answer")
	}
	return &res, nil
}

// executeClaudeCode runs the prompt and records its usage.
func (b *BrokerServer) executeClaudeCode(ctx context.Context, model, prompt, systemPrompt, jsonSchema string) (string, error) {
	res, err := runClaudeCode(ctx, model, prompt, systemPrompt, jsonSchema)
	if err != nil {
		return "", err
	}
	b.recordTelemetry(TelemetryEntry{
		Timestamp:    time.Now().UTC().Format(time.RFC3339),
		Provider:     ProviderClaudeCode,
		Model:        model,
		InputTokens:  res.Usage.InputTokens + res.Usage.CacheCreationTokens + res.Usage.CacheReadTokens,
		OutputTokens: res.Usage.OutputTokens,
		CostUSD:      res.TotalCostUSD, // list price; a subscription is not billed per call
	})
	return res.Result, nil
}

// stripCodeFence returns the body of an answer that is one fenced code block.
func stripCodeFence(s string) string {
	t := strings.TrimSpace(s)
	body, ok := strings.CutSuffix(t, "```")
	if !ok || !strings.HasPrefix(body, "```") {
		return t
	}
	_, body, ok = strings.Cut(body, "\n")
	if !ok {
		return t
	}
	return strings.TrimSpace(body)
}

func firstChars(s string, n int) string {
	r := []rune(strings.TrimSpace(s))
	if len(r) > n {
		return string(r[:n]) + "..."
	}
	return string(r)
}
