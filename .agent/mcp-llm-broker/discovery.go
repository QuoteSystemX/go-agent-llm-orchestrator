package main

import (
	"context"
	"fmt"
	"os"
	"sync"
	"time"
)

const (
	janDefaultPort      = "1337"
	lmStudioDefaultPort = "1234"
	defaultProbeTimeout = 1500 * time.Millisecond
)

// discoveredBackend is what one local provider answered to a model-list request.
type discoveredBackend struct {
	Provider string
	URL      string
	Models   []string
	Remote   map[string]bool // models that the provider forwards to its own cloud
	Err      error
}

// probeTimeout is the time one address may take to list its models.
func probeTimeout(rules *RouterRules) time.Duration {
	if rules != nil {
		if ms := rules.Timeouts.HealthMs; ms > 0 {
			return time.Duration(ms) * time.Millisecond
		}
		if ms := rules.HybridRouting.OllamaHealthTimeoutMs; ms > 0 {
			return time.Duration(ms) * time.Millisecond
		}
	}
	return defaultProbeTimeout
}

// discoverLocalBackends asks every local provider for its models at the same time.
// Each address has a timeout of its own: from WSL, a closed port on the Windows host
// is usually dropped silently, and with a shared budget one such port used up the
// time of the providers after it.
func (b *BrokerServer) discoverLocalBackends(ctx context.Context, env EnvironmentInfo, rules *RouterRules) []discoveredBackend {
	timeout := probeTimeout(rules)

	ollamaURL, ollamaPort := DefaultOllamaURL, OllamaDefaultPortStr
	if os.Getenv("OLLAMA_HOST") != "" {
		ollamaURL, ollamaPort = b.getOllamaURL(env), ""
	}
	llamaCppURL := DefaultLlamaCppURL
	if rules != nil && rules.LlamaCppBaseURL != "" {
		llamaCppURL = rules.LlamaCppBaseURL
	}

	remote := make(map[string]bool)
	fetchOllama := func(ctx context.Context, url string) ([]string, error) {
		tags, err := b.fetchOllamaTags(ctx, url)
		var models []string
		for _, m := range tags {
			models = append(models, m.Name)
			if m.isRemote() {
				remote[m.Name] = true
			}
		}
		return models, err
	}

	probes := []struct {
		provider string
		url      string
		wslPort  string // empty: the address is final, do not guess one on the WSL gateway
		fetch    func(context.Context, string) ([]string, error)
	}{
		{ProviderOllama, ollamaURL, ollamaPort, fetchOllama},
		{ProviderJan, DefaultJanURL, janDefaultPort, b.fetchOpenAICompatibleModels},
		{ProviderLMStudio, DefaultLMStudioURL, lmStudioDefaultPort, b.fetchOpenAICompatibleModels},
		{ProviderLlamaCpp, llamaCppURL, "", b.fetchOpenAICompatibleModels},
	}

	found := make([]discoveredBackend, len(probes))
	var wg sync.WaitGroup
	for i, p := range probes {
		if override, ok := b.urlOverrides[p.provider]; ok {
			p.url, p.wslPort = override, ""
		}
		wg.Go(func() {
			models, url, err := fetchWithWSLFallback(ctx, p.fetch, p.url, p.wslPort, env, timeout)
			found[i] = discoveredBackend{Provider: p.provider, URL: url, Models: models, Err: err}
		})
	}
	wg.Wait()
	found[0].Remote = remote // written only by the Ollama probe

	for _, f := range found {
		if f.Err != nil {
			fmt.Fprintf(os.Stderr, "[DEBUG] discovery: %s not available: %v\n", f.Provider, f.Err)
			continue
		}
		fmt.Fprintf(os.Stderr, "[DEBUG] discovery: %s at %s: %v\n", f.Provider, f.URL, f.Models)
	}
	return found
}

// discoverLocalModels returns the provider of every model that a local backend serves.
// For local-only work it leaves out the models that a backend forwards to its cloud.
func (b *BrokerServer) discoverLocalModels(ctx context.Context, env EnvironmentInfo, rules *RouterRules) map[string]string {
	pulled := make(map[string]string)
	for _, f := range b.discoverLocalBackends(ctx, env, rules) {
		for _, m := range f.Models {
			if f.Remote[m] && isLocalOnly(ctx) {
				continue
			}
			pulled[m] = f.Provider
		}
	}
	return pulled
}

// fetchWithWSLFallback lists the models at url and, inside WSL, at the same port of the
// Windows host when url does not answer. It returns the address that answered.
func fetchWithWSLFallback(
	ctx context.Context,
	fetch func(context.Context, string) ([]string, error),
	url, wslPort string,
	env EnvironmentInfo,
	timeout time.Duration,
) ([]string, string, error) {
	try := func(address string) ([]string, error) {
		probeCtx, cancel := context.WithTimeout(ctx, timeout)
		defer cancel()
		return fetch(probeCtx, address)
	}

	models, err := try(url)
	if err == nil || wslPort == "" || !env.IsWSL || env.WSLGateway == "" {
		return models, url, err
	}
	wslURL := fmt.Sprintf("http://%s:%s", env.WSLGateway, wslPort)
	models, wslErr := try(wslURL)
	if wslErr != nil {
		return nil, url, fmt.Errorf("%s: %w; %s: %w", url, err, wslURL, wslErr)
	}
	return models, wslURL, nil
}
