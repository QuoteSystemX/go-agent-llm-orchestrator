---
name: wsl-interop
description: Standards and tools for resolving WSL-specific networking, DNS, and service connectivity issues. Mandatory for cross-domain internal service access.
version: 1.0.0
files: scripts/check_wsl_config.py
---

# 🖥 WSL Interoperability & Performance

Expert guidelines for optimizing the Windows Subsystem for Linux (WSL) environment for high-performance development.

## 🏗 Core Configuration

To ensure seamless interoperability and maximum performance, your WSL environment should be properly configured.

### Key Files:
1. **`/etc/wsl.conf` (Inside WSL)**: Controls drive mounting and interop.
2. **`.wslconfig` (In Windows Home)**: Controls global WSL 2 settings (Memory, CPU, Networking).

## 🚀 Mirrored Networking (WSL 2.0+)

For modern web development, **Mirrored Networking** is highly recommended. It allows WSL to share the same IP addresses as Windows, making `localhost` binding much more reliable.

**`.wslconfig` example**:
```ini
[wsl2]
networkingMode=mirrored
```

## 🛠 Tools & Verification

### 1. WSL Config Auditor
Run the internal script to check your current WSL settings and networking mode:

```bash
python3 .agent/skills/wsl-interop/scripts/check_wsl_config.py
```

## 🌐 Network Access

### Mandatory Resilience Chain (Python)

All Python-based tools making network requests MUST use the shared Resilience Library:
`from lib.resilience import ResilientSession`

**Why?**
-   **Direct Call**: Standard attempts.
-   **Gateway DNS**: Automatically detects the WSL gateway and queries it for internal domains (`.lab`, `.me`, `.local`).
-   **Headless Bridge**: Uses Chromium to bridge requests if the local network stack blocks standard `requests`.

### Network Profiles (Auto-Detection)

The file **`.agent/config/network_profiles.json`** contains domain-specific connection presets. `ResilientSession` loads this config automatically on init and pre-applies the correct `verify_ssl`, `preferred_method`, and `fallback_chain` — **no trial-and-error required**.

**How it works:**
1.  On `ResilientSession(host="https://paperclip.lab.me")`, the constructor reads `network_profiles.json`.
2.  It matches the hostname against `domain_patterns` (glob-style: `*.lab.me`).
3.  If matched, it applies the profile settings (e.g., `verify_ssl: false`) immediately.
4.  If running in WSL (auto-detected via `/proc/version`), it logs the applied profile to stderr.

**Adding a new service:**
```json
{
  "id": "my-new-service",
  "domain_patterns": ["myservice.lab.me"],
  "verify_ssl": false,
  "preferred_method": "direct",
  "fallback_chain": ["direct", "gateway_dns"]
}
```

### Manual Network Hacks (Bash/Go)

-   **Gateway Discovery**: `GW=$(ip route | grep default | awk '{print $3}')`
-   **IP Pinning**: If DNS fails, use the direct IP (gateway or static) and force the `Host` header (e.g., `curl -H "Host: service.lab" http://<ip>`).
-   **Browser Debugging**: Use `playwright` or `puppeteer` as a "proxy" for tools that cannot bypass WSL firewall/DNS restrictions directly.

### Browser & Web Interface Resilience

- **Standard**: Any script or agent requiring access to a web interface (Dashboard, UI, E2E tests) uses the **`bin/browser-bridge`** utility where the repository has it (`prompt-library`); elsewhere use the host browser MCP tools.
- **Why**: Standardizes connection logic across WSL, Docker, and macOS. Handles CDP protocol errors and DNS leaks.
- **Implementation**:
    - **JS/TS**: Use `scripts/browser-resilience.js` (`prompt-library` only).
    - **Python**: Use `ResilientSession` from `lib.resilience`.
    - **CLI**: Run `bin/browser-bridge --json` to get connection parameters.
- **Error Handling**: If "Context management not supported" is encountered, fallback to using the existing browser context/page instead of creating a new one.

#### UI Interaction in WSL (Agent Protocol)
- **Direct MCP Tools (`mcp_browser_puppeteer_*`)**: ALWAYS prefer these tools. They execute on the host Windows machine, natively bypassing WSL's isolated network stack and DNS quirks.
- **Self-Signed Certs**: If navigating to an internal domain (e.g., `*.lab.me`), the MCP browser might show a red "Not secure" screen. The agent must anticipate this if `allowDangerous: true` and `launchOptions: { args: ['--ignore-certificate-errors'] }` are not used.
- **Forbidden Tool**: Do **NOT** use `browser_subagent` for UI tasks in this repository. The subagent attempts to spin up its own internal Chromium instance (via Playwright) *inside* the WSL/container sandbox, which fails to bind to CDP ports (e.g., `ECONNREFUSED 127.0.0.1:9222`).

## 📈 Interop Checklist
- [ ] Is the project located in the Linux filesystem?
- [ ] Is Mirrored Networking enabled?
- [ ] Is `interop` enabled in `/etc/wsl.conf`?
- [ ] Are memory limits set in `.wslconfig`?
- [ ] Can you run `explorer.exe .` from the terminal?

---
> **Note**: This skill ensures that development in WSL is as fast and stable as native Linux.

## When to Use

- **Working between WSL and Windows** — share files via
  `\wsl$\<distro>\home\...` from Windows or `/mnt/c/...` from
  WSL.
- **Networking between WSL and Windows** — WSL2 uses a virtual
  network; use `localhost` from Windows to access WSL services
  (with WSL's automatic port forwarding).
- **GUI apps from WSL** — use WSLg (Windows 11) for native GUI
  support.
- **PATH differences** — Windows and WSL PATHs are separate;
  use `wslview` for opening files in Windows apps.

Avoid using this skill for:
- Pure Linux development (use `@bash-linux`).
- Pure Windows development (use `@powershell-windows`).
- Container work (use `@docker-patterns`).

## Anti-Patterns

- **Don't use `/mnt/c/` paths in shell scripts** — they
  cause permission issues. Use `\wsl$\<distro>\...` from Windows
  or symlinks.
- **Don't bind to `0.0.0.0` in WSL** — bind to a specific
  interface or use `localhost` (with WSL's port forwarding).
- **Don't mix Windows and Unix line endings** — set your editor
  to LF, not CRLF.
- **Don't run heavy file I/O across the WSL boundary** — it's
  slow. Copy files into WSL for processing.
- **Don't ignore Windows Defender** — it scans `/mnt/c/` and slows
  WSL. Add exclusions for build directories.
- **Don't run systemd services manually in older WSL** — WSL2
  supports systemd but needs explicit config (`/etc/wsl.conf`).

## Changelog

- **1.0.0** (2026-05-13): Initial version
